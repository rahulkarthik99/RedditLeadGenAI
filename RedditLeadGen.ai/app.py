# app.py - Main Flask Application
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import stripe
import os
from datetime import datetime, timedelta
import redis
from celery import Celery
import logging

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///leads.db')
app.config['STRIPE_PUBLIC_KEY'] = os.environ.get('STRIPE_PUBLIC_KEY')
app.config['STRIPE_SECRET_KEY'] = os.environ.get('STRIPE_SECRET_KEY')
app.config['REDIS_URL'] = os.environ.get('REDIS_URL', 'redis://localhost:6379')

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
stripe.api_key = app.config['STRIPE_SECRET_KEY']

# Redis for caching and queues
redis_client = redis.from_url(app.config['REDIS_URL'])

# Celery for background tasks
celery = Celery(app.name, broker=app.config['REDIS_URL'])
celery.conf.update(app.config)

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    business_name = db.Column(db.String(100))
    niche = db.Column(db.Text)
    stripe_customer_id = db.Column(db.String(100))
    subscription_status = db.Column(db.String(20), default='inactive')
    subscription_end = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    credits = db.Column(db.Integer, default=0)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class LeadGeneration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    business_name = db.Column(db.String(100))
    keywords = db.Column(db.Text)
    leads_found = db.Column(db.Integer)
    leads_contacted = db.Column(db.Integer)
    responses = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    data = db.Column(db.JSON)  # Store generated leads
    
class Subreddit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True)
    category = db.Column(db.String(50))
    subscribers = db.Column(db.Integer)
    activity_score = db.Column(db.Float)
    b2b_score = db.Column(db.Float)  # How B2B-friendly
    last_scraped = db.Column(db.DateTime)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))