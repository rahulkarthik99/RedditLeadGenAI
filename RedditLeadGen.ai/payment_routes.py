"""
Payment routes for Stripe integration.
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
import stripe
from datetime import datetime, timedelta
from app import db
from app.models import User, Invoice
import logging

logger = logging.getLogger(__name__)

payment_bp = Blueprint('payment', __name__)

@payment_bp.route('/create-checkout-session', methods=['POST'])
@login_required
def create_checkout_session():
    """Create a Stripe checkout session for subscription"""
    try:
        data = request.get_json()
        price_id = data.get('price_id')
        plan_type = data.get('plan')  # starter, pro, business
        billing = data.get('billing', 'monthly')  # monthly or yearly
        
        # Map plan to price IDs (you'll get these from Stripe dashboard)
        price_ids = {
            'starter_monthly': current_app.config['STRIPE_PRICES'].get('starter_monthly', 'price_starter_monthly'),
            'starter_yearly': current_app.config['STRIPE_PRICES'].get('starter_yearly', 'price_starter_yearly'),
            'pro_monthly': current_app.config['STRIPE_PRICES'].get('pro_monthly', 'price_pro_monthly'),
            'pro_yearly': current_app.config['STRIPE_PRICES'].get('pro_yearly', 'price_pro_yearly'),
            'business_monthly': current_app.config['STRIPE_PRICES'].get('business_monthly', 'price_business_monthly'),
            'business_yearly': current_app.config['STRIPE_PRICES'].get('business_yearly', 'price_business_yearly'),
        }
        
        # Get the correct price ID
        key = f"{plan_type}_{billing}"
        stripe_price_id = price_ids.get(key)
        
        if not stripe_price_id:
            return jsonify({'error': 'Invalid plan selected'}), 400
        
        # Create Stripe checkout session
        checkout_session = stripe.checkout.Session.create(
            customer_email=current_user.email,
            payment_method_types=['card'],
            line_items=[{
                'price': stripe_price_id,
                'quantity': 1,
            }],
            mode='subscription',
            success_url=url_for('payment.payment_success', _external=True) + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=url_for('payment.pricing', _external=True),
            metadata={
                'user_id': current_user.id,
                'plan': plan_type,
                'billing': billing
            }
        )
        
        return jsonify({'sessionId': checkout_session.id})
        
    except Exception as e:
        logger.error(f"❌ Checkout session error: {e}")
        return jsonify({'error': str(e)}), 403

@payment_bp.route('/create-portal-session', methods=['POST'])
@login_required
def create_portal_session():
    """Create a Stripe customer portal session for managing subscription"""
    try:
        if not current_user.stripe_customer_id:
            return jsonify({'error': 'No customer ID found'}), 400
        
        portal_session = stripe.billing_portal.Session.create(
            customer=current_user.stripe_customer_id,
            return_url=url_for('payment.account', _external=True),
        )
        
        return jsonify({'url': portal_session.url})
        
    except Exception as e:
        logger.error(f"❌ Portal session error: {e}")
        return jsonify({'error': str(e)}), 403

@payment_bp.route('/payment-success')
@login_required
def payment_success():
    """Handle successful payment"""
    session_id = request.args.get('session_id')
    
    try:
        # Retrieve the checkout session
        checkout_session = stripe.checkout.Session.retrieve(session_id)
        
        # Get subscription details
        subscription = stripe.Subscription.retrieve(checkout_session.subscription)
        
        # Update user record
        current_user.stripe_customer_id = checkout_session.customer
        current_user.stripe_subscription_id = checkout_session.subscription
        current_user.subscription_status = 'active'
        current_user.subscription_end = datetime.fromtimestamp(subscription.current_period_end)
        
        # Set plan based on price
        price_id = subscription['items']['data'][0]['price']['id']
        
        # Map price ID to plan
        if 'starter' in price_id:
            current_user.subscription_plan = 'starter'
            current_user.credits = 50
        elif 'pro' in price_id:
            current_user.subscription_plan = 'pro'
            current_user.credits = 200
        elif 'business' in price_id:
            current_user.subscription_plan = 'business'
            current_user.credits = 500
        
        # Create invoice record
        invoice = Invoice(
            user_id=current_user.id,
            stripe_invoice_id=checkout_session.get('invoice', ''),
            amount=subscription['items']['data'][0]['price']['unit_amount'],
            status='paid',
            period_start=datetime.fromtimestamp(subscription.current_period_start),
            period_end=datetime.fromtimestamp(subscription.current_period_end),
            paid_at=datetime.utcnow()
        )
        db.session.add(invoice)
        db.session.commit()
        
        flash('Welcome! Your subscription is now active.', 'success')
        return redirect(url_for('main.dashboard'))
        
    except Exception as e:
        logger.error(f"❌ Payment success error: {e}")
        flash(f'Error processing payment: {str(e)}', 'danger')
        return redirect(url_for('payment.pricing'))

@payment_bp.route('/webhook', methods=['POST'])
def stripe_webhook():
    """Handle Stripe webhook events"""
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get('Stripe-Signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, current_app.config['STRIPE_WEBHOOK_SECRET']
        )
    except ValueError as e:
        logger.error(f"❌ Invalid payload: {e}")
        return jsonify({'error': 'Invalid payload'}), 400
    except stripe.error.SignatureVerificationError as e:
        logger.error(f"❌ Invalid signature: {e}")
        return jsonify({'error': 'Invalid signature'}), 400
    
    # Handle the event
    if event['type'] == 'invoice.payment_succeeded':
        handle_payment_succeeded(event['data']['object'])
    elif event['type'] == 'invoice.payment_failed':
        handle_payment_failed(event['data']['object'])
    elif event['type'] == 'customer.subscription.deleted':
        handle_subscription_cancelled(event['data']['object'])
    elif event['type'] == 'customer.subscription.updated':
        handle_subscription_updated(event['data']['object'])
    
    return jsonify({'status': 'success'}), 200

def handle_payment_succeeded(invoice):
    """Handle successful payment"""
    try:
        customer_id = invoice['customer']
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        
        if user:
            # Update subscription end date
            subscription = stripe.Subscription.retrieve(invoice['subscription'])
            user.subscription_end = datetime.fromtimestamp(subscription['current_period_end'])
            user.subscription_status = 'active'
            
            # Add credits if applicable
            if invoice['billing_reason'] == 'subscription_create':
                # New subscription, credits already added
                pass
            elif invoice['billing_reason'] == 'subscription_cycle':
                # Renewal, add monthly credits
                if user.subscription_plan == 'starter':
                    user.credits += 50
                elif user.subscription_plan == 'pro':
                    user.credits += 200
                elif user.subscription_plan == 'business':
                    user.credits += 500
            
            db.session.commit()
            logger.info(f"✅ Payment succeeded for user {user.id}")
            
    except Exception as e:
        logger.error(f"❌ Error handling payment success: {e}")

def handle_payment_failed(invoice):
    """Handle failed payment"""
    try:
        customer_id = invoice['customer']
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        
        if user:
            user.subscription_status = 'past_due'
            db.session.commit()
            
            # Send email to user
            from app.tasks import send_payment_failed_email
            send_payment_failed_email.delay(user.id)
            
            logger.warning(f"⚠️ Payment failed for user {user.id}")
            
    except Exception as e:
        logger.error(f"❌ Error handling payment failure: {e}")

def handle_subscription_cancelled(subscription):
    """Handle subscription cancellation"""
    try:
        customer_id = subscription['customer']
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        
        if user:
            user.subscription_status = 'canceled'
            user.subscription_end = datetime.fromtimestamp(subscription['current_period_end'])
            db.session.commit()
            
            logger.info(f"✅ Subscription cancelled for user {user.id}")
            
    except Exception as e:
        logger.error(f"❌ Error handling cancellation: {e}")

def handle_subscription_updated(subscription):
    """Handle subscription update"""
    try:
        customer_id = subscription['customer']
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        
        if user:
            user.subscription_end = datetime.fromtimestamp(subscription['current_period_end'])
            
            # Check if plan changed
            price_id = subscription['items']['data'][0]['price']['id']
            if 'starter' in price_id:
                user.subscription_plan = 'starter'
            elif 'pro' in price_id:
                user.subscription_plan = 'pro'
            elif 'business' in price_id:
                user.subscription_plan = 'business'
            
            db.session.commit()
            logger.info(f"✅ Subscription updated for user {user.id}")
            
    except Exception as e:
        logger.error(f"❌ Error handling subscription update: {e}")

@payment_bp.route('/pricing')
def pricing():
    """Pricing page"""
    from config import AppConfig
    plans = AppConfig.PLANS
    return render_template('pricing.html', plans=plans, stripe_public_key=current_app.config['STRIPE_PUBLIC_KEY'])

@payment_bp.route('/account')
@login_required
def account():
    """Account management page"""
    # Get invoices
    invoices = Invoice.query.filter_by(user_id=current_user.id).order_by(Invoice.created_at.desc()).all()
    
    return render_template('account.html', invoices=invoices)

@payment_bp.route('/cancel-subscription', methods=['POST'])
@login_required
def cancel_subscription():
    """Cancel user's subscription"""
    try:
        if not current_user.stripe_subscription_id:
            return jsonify({'error': 'No active subscription'}), 400
        
        # Cancel at period end
        stripe.Subscription.modify(
            current_user.stripe_subscription_id,
            cancel_at_period_end=True
        )
        
        current_user.subscription_status = 'canceled'
        db.session.commit()
        
        flash('Your subscription has been canceled and will end at the current period.', 'success')
        return redirect(url_for('payment.account'))
        
    except Exception as e:
        logger.error(f"❌ Cancellation error: {e}")
        flash('Error canceling subscription', 'danger')
        return redirect(url_for('payment.account'))