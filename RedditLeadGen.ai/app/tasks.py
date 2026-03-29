"""
Background tasks for RedditLeadGen using Celery.
Handles async operations like lead searching, AI processing, and email sending.
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import json
import time

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

# Celery imports
from celery import Celery, Task
from celery.schedules import crontab
from celery.utils.log import get_task_logger

# Flask app import
from app import create_app
from app.models import db, User, Lead, SearchHistory, Conversation, Keyword, UserSubreddit
from app.models import Analytics

# Create Flask app for context
flask_app = create_app()

# Initialize Celery
celery = Celery(
    'reddit_lead_gen',
    broker=os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
    backend=os.getenv('REDIS_URL', 'redis://localhost:6379/1'),
    include=['app.tasks']
)

# Configure Celery
celery.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_max_tasks_per_child=200,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    result_expires=3600,  # 1 hour
    beat_schedule={
        'daily-analytics': {
            'task': 'app.tasks.generate_daily_analytics',
            'schedule': crontab(hour=0, minute=5),  # Run daily at 12:05 AM
        },
        'cleanup-old-searches': {
            'task': 'app.tasks.cleanup_old_searches',
            'schedule': crontab(hour=3, minute=0),  # Run daily at 3 AM
        },
        'send-weekly-report': {
            'task': 'app.tasks.send_weekly_reports',
            'schedule': crontab(day_of_week='monday', hour=9, minute=0),  # Monday 9 AM
        },
    }
)

# Setup logging
logger = get_task_logger(__name__)


class DatabaseTask(Task):
    """Abstract task class that provides database session management"""
    
    _db = None
    
    def after_return(self, status, retval, task_id, args, kwargs, einfo):
        """Clean up database session after task completes"""
        if self._db is not None:
            self._db.session.remove()
    
    @property
    def db(self):
        """Get database session within Flask app context"""
        if self._db is None:
            with flask_app.app_context():
                self._db = db
        return self._db


@celery.task(bind=True, base=DatabaseTask)
def process_lead_search(self, search_id: int, keywords: List[str], 
                        subreddits: List[str], depth: int = 100):
    """
    Background task to process a lead search.
    
    Args:
        search_id: ID of the search history record
        keywords: List of keywords to search for
        subreddits: List of subreddits to search in
        depth: Number of posts to analyze per subreddit
    """
    logger.info(f"🚀 Starting lead search {search_id}")
    
    try:
        # Update search status
        with flask_app.app_context():
            search = self.db.session.get(SearchHistory, search_id)
            if not search:
                logger.error(f"❌ Search {search_id} not found")
                return
            
            search.status = 'processing'
            self.db.session.commit()
            
            # Get user
            user = self.db.session.get(User, search.user_id)
            if not user:
                logger.error(f"❌ User {search.user_id} not found")
                return
        
        # Import lead generator here to avoid circular imports
        from app.utils.lead_generator import LeadGenerator
        
        # Get user data
        with flask_app.app_context():
            user_data = {
                'business_name': user.business_name,
                'niche': user.niche,
                'target_audience': user.target_audience,
                'customer_job_titles': user.settings.get('customer_job_titles', ''),
                'pain_points': user.settings.get('pain_points', ''),
            }
        
        # Initialize lead generator
        generator = LeadGenerator(user.id, user_data)
        
        # Find leads
        leads_found = generator.find_leads(keywords, subreddits, limit=depth)
        
        # Save leads to database
        new_leads_count = 0
        with flask_app.app_context():
            for lead_data in leads_found:
                # Check if lead already exists
                existing = self.db.session.query(Lead).filter_by(
                    reddit_post_id=lead_data['post_id'],
                    user_id=user.id
                ).first()
                
                if not existing:
                    lead = Lead(
                        user_id=user.id,
                        reddit_post_id=lead_data['post_id'],
                        reddit_title=lead_data['title'],
                        reddit_text=lead_data['text'],
                        reddit_author=lead_data['author'],
                        reddit_subreddit=lead_data['subreddit'],
                        reddit_url=lead_data['url'],
                        reddit_score=lead_data['score'],
                        reddit_comments=lead_data['comments'],
                        reddit_created=lead_data['created'],
                        lead_score=lead_data['lead_score'] * 100,  # Convert to 0-100
                        sentiment_polarity=lead_data['sentiment']['polarity'],
                        sentiment_subjectivity=lead_data['sentiment']['subjectivity'],
                        urgency=lead_data['sentiment'].get('urgency', False),
                        matched_keywords=json.dumps(lead_data['keywords_matched']),
                        suggested_response=lead_data.get('suggested_response', ''),
                        status='new'
                    )
                    self.db.session.add(lead)
                    new_leads_count += 1
            
            # Update search record
            search.leads_found = len(leads_found)
            search.new_leads = new_leads_count
            search.completed_at = datetime.utcnow()
            search.status = 'completed'
            
            # Update user total
            user.total_leads_found += new_leads_count
            
            self.db.session.commit()
            
            logger.info(f"✅ Search {search_id} completed. Found {len(leads_found)} leads, {new_leads_count} new.")
            
            # Update task progress
            self.update_state(
                state='SUCCESS',
                meta={
                    'leads_found': len(leads_found),
                    'new_leads': new_leads_count
                }
            )
            
    except Exception as e:
        logger.error(f"❌ Search {search_id} failed: {e}")
        
        # Update search status to failed
        with flask_app.app_context():
            search = self.db.session.get(SearchHistory, search_id)
            if search:
                search.status = 'failed'
                self.db.session.commit()
        
        # Re-raise to mark task as failed
        raise self.retry(exc=e, countdown=60, max_retries=3)


@celery.task(bind=True, base=DatabaseTask)
def generate_ai_response(self, lead_id: int, custom_instructions: str = ""):
    """
    Generate an AI response for a specific lead.
    
    Args:
        lead_id: ID of the lead
        custom_instructions: Additional instructions for the AI
    """
    logger.info(f"🤖 Generating response for lead {lead_id}")
    
    try:
        with flask_app.app_context():
            lead = self.db.session.get(Lead, lead_id)
            if not lead:
                logger.error(f"❌ Lead {lead_id} not found")
                return
            
            user = self.db.session.get(User, lead.user_id)
            
            # Import here to avoid circular imports
            from app.utils.lead_generator import LeadGenerator
            
            # Create generator instance
            generator = LeadGenerator(user.id, user.get_factory_data())
            
            # Prepare lead data for generator
            lead_data = {
                'post_id': lead.reddit_post_id,
                'title': lead.reddit_title,
                'text': lead.reddit_text,
                'author': lead.reddit_author,
                'subreddit': lead.reddit_subreddit,
                'score': lead.reddit_score,
                'comments': lead.reddit_comments,
                'created': lead.reddit_created,
                'lead_score': lead.lead_score / 100,
                'keywords_matched': json.loads(lead.matched_keywords) if lead.matched_keywords else []
            }
            
            # Generate response
            response = generator.generate_response(lead_data)
            
            # Create conversation record
            conversation = Conversation(
                user_id=user.id,
                lead_id=lead.id,
                message_type='initial',
                ai_suggested=response,
                status='draft',
                direction='outbound'
            )
            self.db.session.add(conversation)
            self.db.session.commit()
            
            logger.info(f"✅ Response generated for lead {lead_id}")
            
            return {
                'lead_id': lead_id,
                'conversation_id': conversation.id,
                'response': response
            }
            
    except Exception as e:
        logger.error(f"❌ Response generation failed: {e}")
        raise self.retry(exc=e, countdown=30, max_retries=2)


@celery.task(bind=True, base=DatabaseTask)
def score_leads_batch(self, user_id: int, lead_ids: List[int]):
    """
    Batch score leads using AI.
    
    Args:
        user_id: User ID
        lead_ids: List of lead IDs to score
    """
    logger.info(f"📊 Batch scoring {len(lead_ids)} leads for user {user_id}")
    
    try:
        with flask_app.app_context():
            user = self.db.session.get(User, user_id)
            leads = self.db.session.query(Lead).filter(Lead.id.in_(lead_ids)).all()
            
            from app.utils.lead_generator import LeadGenerator
            generator = LeadGenerator(user.id, user.get_factory_data())
            
            scored = 0
            for lead in leads:
                # Score lead based on content
                lead_data = {
                    'title': lead.reddit_title,
                    'text': lead.reddit_text,
                    'score': lead.reddit_score,
                    'comments': lead.reddit_comments
                }
                
                # Update lead score (simplified - you can make this more sophisticated)
                new_score = generator.analyze_lead_quality(lead_data)
                lead.lead_score = new_score * 100
                scored += 1
                
                # Commit every 10 leads to avoid long transactions
                if scored % 10 == 0:
                    self.db.session.commit()
            
            self.db.session.commit()
            logger.info(f"✅ Scored {scored} leads for user {user_id}")
            
    except Exception as e:
        logger.error(f"❌ Batch scoring failed: {e}")
        raise


@celery.task(bind=True, base=DatabaseTask)
def generate_daily_analytics(self):
    """Generate daily analytics for all active users"""
    logger.info("📈 Generating daily analytics")
    
    try:
        with flask_app.app_context():
            # Get all active users
            users = self.db.session.query(User).filter(
                User.subscription_status.in_(['active', 'trial'])
            ).all()
            
            today = datetime.utcnow().date()
            yesterday = today - timedelta(days=1)
            
            for user in users:
                # Check if analytics already exist for today
                existing = self.db.session.query(Analytics).filter_by(
                    user_id=user.id,
                    date=today
                ).first()
                
                if existing:
                    continue
                
                # Get yesterday's stats
                yesterday_leads = self.db.session.query(Lead).filter(
                    Lead.user_id == user.id,
                    Lead.created_at >= yesterday,
                    Lead.created_at < today
                ).count()
                
                yesterday_contacted = self.db.session.query(Lead).filter(
                    Lead.user_id == user.id,
                    Lead.contacted_at >= yesterday,
                    Lead.contacted_at < today
                ).count()
                
                yesterday_converted = self.db.session.query(Lead).filter(
                    Lead.user_id == user.id,
                    Lead.converted_at >= yesterday,
                    Lead.converted_at < today
                ).count()
                
                # Create analytics record
                analytics = Analytics(
                    user_id=user.id,
                    date=today,
                    leads_found=yesterday_leads,
                    leads_contacted=yesterday_contacted,
                    deals_closed=yesterday_converted,
                    response_rate=(yesterday_contacted / yesterday_leads * 100) if yesterday_leads > 0 else 0,
                    conversion_rate=(yesterday_converted / yesterday_leads * 100) if yesterday_leads > 0 else 0
                )
                
                self.db.session.add(analytics)
            
            self.db.session.commit()
            logger.info(f"✅ Generated analytics for {len(users)} users")
            
    except Exception as e:
        logger.error(f"❌ Analytics generation failed: {e}")
        raise


@celery.task(bind=True, base=DatabaseTask)
def cleanup_old_searches(self, days: int = 30):
    """Clean up old search history records"""
    logger.info(f"🧹 Cleaning up searches older than {days} days")
    
    try:
        with flask_app.app_context():
            cutoff = datetime.utcnow() - timedelta(days=days)
            
            # Delete old searches (but keep the leads they found)
            deleted = self.db.session.query(SearchHistory).filter(
                SearchHistory.created_at < cutoff
            ).delete()
            
            self.db.session.commit()
            logger.info(f"✅ Deleted {deleted} old search records")
            
    except Exception as e:
        logger.error(f"❌ Cleanup failed: {e}")
        raise


@celery.task(bind=True, base=DatabaseTask)
def send_weekly_reports(self):
    """Send weekly report emails to all users"""
    logger.info("📧 Sending weekly reports")
    
    try:
        with flask_app.app_context():
            users = self.db.session.query(User).filter(
                User.subscription_status.in_(['active', 'trial'])
            ).all()
            
            from flask_mail import Message
            from app import mail
            
            for user in users:
                # Get last week's stats
                week_ago = datetime.utcnow() - timedelta(days=7)
                
                weekly_leads = self.db.session.query(Lead).filter(
                    Lead.user_id == user.id,
                    Lead.created_at >= week_ago
                ).count()
                
                weekly_contacted = self.db.session.query(Lead).filter(
                    Lead.user_id == user.id,
                    Lead.contacted_at >= week_ago
                ).count()
                
                # Create email
                msg = Message(
                    subject=f"Your Weekly Lead Report - {user.business_name}",
                    recipients=[user.email]
                )
                
                msg.html = f"""
                <html>
                    <body style="font-family: Arial, sans-serif;">
                        <h2>Hi {user.business_name}! 👋</h2>
                        
                        <h3>Your Weekly Stats:</h3>
                        <ul>
                            <li>🔍 New leads found: {weekly_leads}</li>
                            <li>💬 Leads contacted: {weekly_contacted}</li>
                            <li>📊 Response rate: {(weekly_contacted/weekly_leads*100) if weekly_leads > 0 else 0:.1f}%</li>
                        </ul>
                        
                        <h3>Top Performing Keywords:</h3>
                        <p>Your top keywords this week...</p>
                        
                        <a href="https://your-app.com/dashboard" 
                           style="background: #2563eb; color: white; padding: 10px 20px; 
                                  text-decoration: none; border-radius: 5px;">
                            View Full Dashboard
                        </a>
                    </body>
                </html>
                """
                
                mail.send(msg)
                logger.info(f"✅ Sent report to {user.email}")
            
    except Exception as e:
        logger.error(f"❌ Weekly reports failed: {e}")
        raise


@celery.task(bind=True, base=DatabaseTask)
def sync_user_keywords(self, user_id: int):
    """
    Sync user keywords with the lead generator.
    Updates keyword statistics based on recent leads.
    """
    logger.info(f"🔄 Syncing keywords for user {user_id}")
    
    try:
        with flask_app.app_context():
            # Get user's keywords
            keywords = self.db.session.query(Keyword).filter_by(
                user_id=user_id,
                is_active=True
            ).all()
            
            # Get recent leads
            recent_leads = self.db.session.query(Lead).filter_by(
                user_id=user_id
            ).order_by(Lead.created_at.desc()).limit(100).all()
            
            # Update keyword match counts
            for keyword in keywords:
                match_count = 0
                for lead in recent_leads:
                    if lead.matched_keywords and keyword.keyword.lower() in lead.matched_keywords.lower():
                        match_count += 1
                
                keyword.match_count = match_count
                keyword.last_used = datetime.utcnow()
            
            self.db.session.commit()
            logger.info(f"✅ Synced {len(keywords)} keywords for user {user_id}")
            
    except Exception as e:
        logger.error(f"❌ Keyword sync failed: {e}")
        raise


@celery.task(bind=True, base=DatabaseTask)
def export_user_data(self, user_id: int, format: str = 'csv'):
    """
    Export user data (leads, conversations) for backup or migration.
    
    Args:
        user_id: User ID
        format: Export format (csv or json)
    """
    logger.info(f"📦 Exporting data for user {user_id} in {format} format")
    
    try:
        with flask_app.app_context():
            user = self.db.session.get(User, user_id)
            
            # Get all user data
            leads = self.db.session.query(Lead).filter_by(user_id=user_id).all()
            conversations = self.db.session.query(Conversation).filter_by(user_id=user_id).all()
            keywords = self.db.session.query(Keyword).filter_by(user_id=user_id).all()
            
            data = {
                'user': {
                    'email': user.email,
                    'business_name': user.business_name,
                    'niche': user.niche,
                    'created_at': user.created_at.isoformat() if user.created_at else None
                },
                'leads': [{
                    'id': l.id,
                    'title': l.reddit_title,
                    'subreddit': l.reddit_subreddit,
                    'score': l.lead_score,
                    'status': l.status,
                    'created_at': l.created_at.isoformat() if l.created_at else None
                } for l in leads],
                'conversations': [{
                    'id': c.id,
                    'lead_id': c.lead_id,
                    'message_type': c.message_type,
                    'status': c.status,
                    'created_at': c.created_at.isoformat() if c.created_at else None
                } for c in conversations],
                'keywords': [{
                    'keyword': k.keyword,
                    'category': k.category,
                    'match_count': k.match_count
                } for k in keywords]
            }
            
            if format == 'json':
                # Save to file
                export_path = Path(f'exports/user_{user_id}_{datetime.now().strftime("%Y%m%d")}.json')
                export_path.parent.mkdir(exist_ok=True)
                
                with open(export_path, 'w') as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"✅ Exported data to {export_path}")
                return str(export_path)
            
            elif format == 'csv':
                # CSV export would go here
                pass
            
    except Exception as e:
        logger.error(f"❌ Export failed: {e}")
        raise


@celery.task(bind=True)
def test_task(self, message: str = "Hello World"):
    """Simple test task to verify Celery is working"""
    logger.info(f"🧪 Test task received: {message}")
    time.sleep(2)
    logger.info(f"✅ Test task completed")
    return f"Processed: {message}"


# Periodic task to check subscription status
@celery.task(bind=True, base=DatabaseTask)
def check_subscription_status(self):
    """Check and update subscription status for all users"""
    logger.info("💳 Checking subscription status")
    
    try:
        with flask_app.app_context():
            # Find expired subscriptions
            expired = self.db.session.query(User).filter(
                User.subscription_end < datetime.utcnow(),
                User.subscription_status == 'active'
            ).all()
            
            for user in expired:
                user.subscription_status = 'expired'
                logger.info(f"⚠️ Subscription expired for user {user.id}")
            
            self.db.session.commit()
            logger.info(f"✅ Updated {len(expired)} expired subscriptions")
            
    except Exception as e:
        logger.error(f"❌ Subscription check failed: {e}")
        raise