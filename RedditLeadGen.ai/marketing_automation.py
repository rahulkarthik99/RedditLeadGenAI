# marketing_automation.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import schedule
import time
from datetime import datetime

class MarketingAutomation:
    def __init__(self):
        self.email_config = {
            'smtp_server': os.environ.get('SMTP_SERVER'),
            'smtp_port': int(os.environ.get('SMTP_PORT', 587)),
            'username': os.environ.get('SMTP_USERNAME'),
            'password': os.environ.get('SMTP_PASSWORD')
        }
        
    def send_welcome_email(self, user_email, user_name):
        """Send welcome email with getting started guide"""
        
        html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 40px; text-align: center; color: white;">
                    <h1 style="margin: 0; font-size: 32px;">Welcome to RedditLeadGen! 🚀</h1>
                </div>
                
                <div style="padding: 40px 20px;">
                    <h2>Hi {user_name},</h2>
                    <p>Thanks for joining RedditLeadGen! Here's how to get your first B2B leads in the next 15 minutes:</p>
                    
                    <div style="background: #f5f5f5; padding: 20px; border-radius: 10px; margin: 20px 0;">
                        <h3 style="margin-top: 0;">Quick Start Guide:</h3>
                        <ol style="padding-left: 20px;">
                            <li style="margin-bottom: 10px;">Complete your business profile</li>
                            <li style="margin-bottom: 10px;">Set up your target keywords</li>
                            <li style="margin-bottom: 10px;">Choose relevant subreddits</li>
                            <li style="margin-bottom: 10px;">Run your first lead search</li>
                            <li style="margin-bottom: 10px;">Engage with high-value leads</li>
                        </ol>
                    </div>
                    
                    <a href="https://redditleadgen.com/dashboard" 
                       style="background: #667eea; color: white; padding: 12px 30px; 
                              text-decoration: none; border-radius: 5px; display: inline-block; margin: 20px 0;">
                        Go to Dashboard →
                    </a>
                    
                    <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee;">
                        <p style="color: #666;">Need help? Reply to this email or book a demo at 
                           <a href="https://calendly.com/redditleadgen/demo">calendly.com/redditleadgen/demo</a>
                        </p>
                    </div>
                </div>
                
                <div style="background: #f9f9f9; padding: 20px; text-align: center; color: #666; font-size: 12px;">
                    <p>© 2024 RedditLeadGen. All rights reserved.</p>
                    <p>123 Business Ave, Suite 100, San Francisco, CA 94105</p>
                </div>
            </body>
        </html>
        """
        
        self.send_email(user_email, "Welcome to RedditLeadGen! 🚀", html)
    
    def send_abandoned_cart_email(self, user_email, user_name):
        """Send abandoned cart reminder"""
        
        html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="padding: 40px 20px;">
                    <h2>Don't miss out on B2B leads, {user_name}!</h2>
                    
                    <p>We noticed you started signing up but didn't complete your subscription.</p>
                    
                    <div style="background: #f5f5f5; padding: 20px; border-radius: 10px; margin: 20px 0;">
                        <h3 style="margin-top: 0;">Here's what you're missing:</h3>
                        <ul style="list-style: none; padding: 0;">
                            <li style="margin-bottom: 10px;">✅ Access to 50,000+ potential B2B leads</li>
                            <li style="margin-bottom: 10px;">✅ AI-powered response suggestions</li>
                            <li style="margin-bottom: 10px;">✅ 7-day free trial - no credit card needed</li>
                        </ul>
                    </div>
                    
                    <a href="https://redditleadgen.com/complete-signup" 
                       style="background: #667eea; color: white; padding: 12px 30px; 
                              text-decoration: none; border-radius: 5px; display: inline-block; margin: 20px 0;">
                        Complete Your Signup →
                    </a>
                </div>
            </body>
        </html>
        """
        
        self.send_email(user_email, "Don't miss out on B2B leads!", html)
    
    def send_email(self, to_email, subject, html_content):
        """Send email via SMTP"""
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"RedditLeadGen <{self.email_config['username']}>"
        msg['To'] = to_email
        
        msg.attach(MIMEText(html_content, 'html'))
        
        try:
            server = smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port'])
            server.starttls()
            server.login(self.email_config['username'], self.email_config['password'])
            server.send_message(msg)
            server.quit()
            return True
        except Exception as e:
            print(f"Email error: {e}")
            return False

# Content marketing blog posts
blog_posts = [
    {
        'title': 'How to Generate B2B Leads on Reddit in 2024: A Complete Guide',
        'content': '...',
        'keywords': ['b2b leads', 'reddit marketing', 'lead generation']
    },
    {
        'title': '10 Reddit Subreddits Where Your B2B Customers Are Hiding',
        'content': '...',
        'keywords': ['reddit subreddits', 'b2b marketing', 'customer discovery']
    },
    {
        'title': 'The Psychology of Reddit: How to Engage Without Being Spammy',
        'content': '...',
        'keywords': ['reddit engagement', 'community marketing', 'social selling']
    }
]