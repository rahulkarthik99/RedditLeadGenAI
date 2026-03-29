"""
Main routes for the RedditLeadGen application.
"""

from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import User, Lead, Keyword, UserSubreddit, SearchHistory
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Create blueprint
from flask import Blueprint
main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Homepage"""
    return render_template('index.html')


@main_bp.route('/dashboard')
@login_required
def dashboard():
    """User dashboard"""
    # Get user stats
    total_leads = Lead.query.filter_by(user_id=current_user.id).count()
    new_leads = Lead.query.filter_by(user_id=current_user.id, status='new').count()
    contacted = Lead.query.filter_by(user_id=current_user.id, status='contacted').count()

    # Get recent leads
    page = request.args.get('page', 1, type=int)
    recent_leads = Lead.query.filter_by(user_id=current_user.id)\
        .order_by(Lead.created_at.desc())\
        .paginate(page=page, per_page=10, error_out=False)
    leads_items = recent_leads.items

    # Get keywords
    keywords = Keyword.query.filter_by(user_id=current_user.id, is_active=True).all()

    # Get subreddits
    subreddits = UserSubreddit.query.filter_by(user_id=current_user.id, is_active=True).all()

    total_searches = SearchHistory.query.filter_by(user_id=current_user.id).count()

    stats = {
        'leads_found': total_leads,
        'total_searches': total_searches,
        'new_leads': new_leads,
        'contacted': contacted,
        'engagement_rate': round((contacted / total_leads * 100) if total_leads > 0 else 0, 1),
        'conversion_rate': 0,  # Calculate based on your conversion tracking
        'leads_growth': 12  # Placeholder
    }

    return render_template(
        'dashboard.html',
        stats=stats,
        leads=leads_items, pagination=recent_leads,
        keywords=keywords,
        subreddits=subreddits
    )


@main_bp.route('/pricing')
def pricing():
    """Pricing page"""
    from config import AppConfig
    return render_template('pricing.html', plans=AppConfig.PLANS)


@main_bp.route('/lead/<int:lead_id>')
@login_required
def view_lead(lead_id):
    """View a specific lead"""
    lead = Lead.query.filter_by(id=lead_id, user_id=current_user.id).first_or_404()
    return render_template('lead_detail.html', lead=lead)


@main_bp.route('/settings')
@login_required
def settings():
    """User settings page"""
    return render_template('settings.html')


@main_bp.route('/profile')
@login_required
def profile():
    """User profile page"""
    return render_template('profile.html', user=current_user)