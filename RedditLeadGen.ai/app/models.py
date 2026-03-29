# app/models.py
from app import db
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import json

class User(UserMixin, db.Model):
    """Main user accounts table"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(200))
    
    # Business info
    business_name = db.Column(db.String(100))
    business_website = db.Column(db.String(200))
    business_description = db.Column(db.Text)
    niche = db.Column(db.String(200))
    target_audience = db.Column(db.String(200))
    
    # Subscription
    stripe_customer_id = db.Column(db.String(100), unique=True)
    stripe_subscription_id = db.Column(db.String(100))
    subscription_status = db.Column(db.String(20), default='inactive')  # active, inactive, past_due, canceled
    subscription_plan = db.Column(db.String(20), default='free')  # free, starter, pro, business
    subscription_end = db.Column(db.DateTime)
    
    # Credits & Usage
    credits = db.Column(db.Integer, default=10)  # Free trial starts with 10
    total_leads_found = db.Column(db.Integer, default=0)
    total_responses = db.Column(db.Integer, default=0)
    total_conversions = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    email_verified = db.Column(db.Boolean, default=False)
    
    # Settings (stored as JSON)
    _settings = db.Column(db.Text, default='{}')  # JSON string
    
    # Relationships
    leads = db.relationship('Lead', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    keywords = db.relationship('Keyword', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    subreddits = db.relationship('UserSubreddit', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    conversations = db.relationship('Conversation', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def settings(self):
        return json.loads(self._settings)
    
    @settings.setter
    def settings(self, value):
        self._settings = json.dumps(value)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_factory_data(self):
        """Return data formatted for the lead factory"""
        return {
            'business_name': self.business_name,
            'niche': self.niche,
            'target_audience': self.target_audience,
            'customer_job_titles': self.settings.get('customer_job_titles', 'Founder, CEO, CTO, Marketing Manager'),
            'pain_points': self.settings.get('pain_points', 'Customer acquisition, lead generation'),
            'business_stage': self.settings.get('business_stage', 'Growing'),
            'weekly_lead_goal': self.settings.get('weekly_lead_goal', '20'),
            'competitors': self.settings.get('competitors', '')
        }
    
    def can_search(self):
        """Check if user can perform a lead search"""
        if self.subscription_status == 'active' or self.credits > 0:
            return True
        return False
    
    def use_credits(self, amount=1):
        """Use credits for a search"""
        if self.credits >= amount:
            self.credits -= amount
            return True
        return False
    
    def __repr__(self):
        return f'<User {self.email}>'


class Keyword(db.Model):
    """Keywords that users want to track"""
    __tablename__ = 'keywords'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    keyword = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), default='general')  # pain_point, solution, competitor, etc.
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used = db.Column(db.DateTime)
    match_count = db.Column(db.Integer, default=0)  # How many leads matched this
    
    __table_args__ = (db.UniqueConstraint('user_id', 'keyword', name='unique_user_keyword'),)
    
    def __repr__(self):
        return f'<Keyword {self.keyword}>'


class UserSubreddit(db.Model):
    """Subreddits that users want to monitor"""
    __tablename__ = 'user_subreddits'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    subreddit_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))  # professional_hub, niche_community, etc.
    priority = db.Column(db.Integer, default=1)  # 1-5 priority
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_scraped = db.Column(db.DateTime)
    total_leads_found = db.Column(db.Integer, default=0)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'subreddit_name', name='unique_user_subreddit'),)
    
    def __repr__(self):
        return f'<UserSubreddit {self.subreddit_name}>'


class Lead(db.Model):
    """Leads found from Reddit"""
    __tablename__ = 'leads'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    # Reddit post data
    reddit_post_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    reddit_title = db.Column(db.String(300))
    reddit_text = db.Column(db.Text)
    reddit_author = db.Column(db.String(100))
    reddit_subreddit = db.Column(db.String(100))
    reddit_url = db.Column(db.String(500))
    reddit_score = db.Column(db.Integer, default=0)
    reddit_comments = db.Column(db.Integer, default=0)
    reddit_created = db.Column(db.DateTime)
    
    # Lead scoring
    lead_score = db.Column(db.Float, default=0.0)  # 0-100
    bant_score = db.Column(db.Float, default=0.0)  # Budget, Authority, Need, Timeline
    sentiment_polarity = db.Column(db.Float)
    sentiment_subjectivity = db.Column(db.Float)
    urgency = db.Column(db.Boolean, default=False)
    
    # Matched data
    matched_keywords = db.Column(db.Text)  # JSON list
    matched_keywords_list = db.Column(db.JSON)  # For SQLAlchemy JSON support
    
    # Status tracking
    status = db.Column(db.String(20), default='new')  # new, contacted, responded, converted, lost, ignored
    priority = db.Column(db.String(10), default='medium')  # high, medium, low
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    contacted_at = db.Column(db.DateTime)
    converted_at = db.Column(db.DateTime)
    
    # Relationships
    conversations = db.relationship('Conversation', backref='lead', lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def matched_keywords_list_property(self):
        if isinstance(self.matched_keywords, str):
            return json.loads(self.matched_keywords)
        return self.matched_keywords or []
    
    @matched_keywords_list_property.setter
    def matched_keywords_list_property(self, value):
        self.matched_keywords = json.dumps(value)
    
    def __repr__(self):
        return f'<Lead {self.reddit_post_id} - Score: {self.lead_score}>'


class Conversation(db.Model):
    """Conversations with leads"""
    __tablename__ = 'conversations'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    lead_id = db.Column(db.Integer, db.ForeignKey('leads.id'), nullable=False, index=True)
    
    # Message tracking
    message_type = db.Column(db.String(20))  # initial, follow_up, dm
    message_content = db.Column(db.Text)
    ai_suggested = db.Column(db.Text)  # AI-generated suggestion
    actual_sent = db.Column(db.Text)  # What user actually sent
    
    # Status
    status = db.Column(db.String(20), default='draft')  # draft, sent, received, replied
    direction = db.Column(db.String(10))  # outbound, inbound
    
    # Engagement metrics
    opened = db.Column(db.Boolean, default=False)
    clicked = db.Column(db.Boolean, default=False)
    replied = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_at = db.Column(db.DateTime)
    replied_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Conversation {self.id} - Lead {self.lead_id}>'


class SearchHistory(db.Model):
    """Track user search history"""
    __tablename__ = 'search_history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    # Search parameters
    keywords_used = db.Column(db.Text)  # JSON list
    subreddits_used = db.Column(db.Text)  # JSON list
    search_depth = db.Column(db.Integer)
    
    # Results
    leads_found = db.Column(db.Integer, default=0)
    new_leads = db.Column(db.Integer, default=0)
    credits_used = db.Column(db.Integer, default=1)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')  # pending, completed, failed
    
    def __repr__(self):
        return f'<Search {self.id} - {self.leads_found} leads>'


class Analytics(db.Model):
    """Daily analytics for users"""
    __tablename__ = 'analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)
    
    # Daily stats
    leads_found = db.Column(db.Integer, default=0)
    leads_contacted = db.Column(db.Integer, default=0)
    responses_received = db.Column(db.Integer, default=0)
    conversations_started = db.Column(db.Integer, default=0)
    demos_booked = db.Column(db.Integer, default=0)
    deals_closed = db.Column(db.Integer, default=0)
    
    # Performance
    response_rate = db.Column(db.Float, default=0.0)
    conversion_rate = db.Column(db.Float, default=0.0)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'date', name='unique_user_date'),)
    
    def __repr__(self):
        return f'<Analytics {self.date} - {self.leads_found} leads>'


class Invoice(db.Model):
    """Track user invoices"""
    __tablename__ = 'invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    stripe_invoice_id = db.Column(db.String(100), unique=True)
    amount = db.Column(db.Integer)  # in cents
    status = db.Column(db.String(20))
    invoice_pdf = db.Column(db.String(500))
    period_start = db.Column(db.DateTime)
    period_end = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Invoice {self.stripe_invoice_id} - ${self.amount/100}>'


# For SQLite full-text search (optional but powerful)
class LeadFTS(db.Model):
    """Virtual table for full-text search on leads"""
    __tablename__ = 'leads_fts'
    
    rowid = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300))
    text = db.Column(db.Text)
    author = db.Column(db.String(100))
    
    __table_args__ = {'info': {'sqlite_autoincrement': True}}