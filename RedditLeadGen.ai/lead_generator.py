# lead_generator.py - Core AI Lead Generation
from groq import Groq
import praw
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import nltk
from textblob import TextBlob
import asyncio
import aiohttp
from cachetools import TTLCache

class LeadGenerator:
    def __init__(self, user_id, business_data):
        self.user_id = user_id
        self.business_data = business_data
        self.groq_client = Groq(api_key=os.environ.get('GROQ_KEY'))
        
        # Reddit API setup
        self.reddit = praw.Reddit(
            client_id=os.environ.get('REDDIT_CLIENT_ID'),
            client_secret=os.environ.get('REDDIT_CLIENT_SECRET'),
            user_agent="LeadGenBot/1.0"
        )
        
        # Cache results
        self.cache = TTLCache(maxsize=100, ttl=3600)
        
    async def find_leads(self, keywords, subreddits, limit=100):
        """Find potential leads based on keywords and subreddits"""
        
        leads = []
        
        for subreddit_name in subreddits:
            try:
                subreddit = self.reddit.subreddit(subreddit_name)
                
                # Search for posts in the last 7 days
                for post in subreddit.search(
                    ' OR '.join(keywords),
                    sort='new',
                    time_filter='week',
                    limit=limit
                ):
                    # Analyze lead quality
                    score = self.analyze_lead_quality(post)
                    
                    if score > 0.5:  # Only keep quality leads
                        lead = {
                            'post_id': post.id,
                            'title': post.title,
                            'text': post.selftext[:500] + '...' if len(post.selftext) > 500 else post.selftext,
                            'author': str(post.author),
                            'subreddit': subreddit_name,
                            'score': post.score,
                            'comments': post.num_comments,
                            'created': datetime.fromtimestamp(post.created_utc),
                            'url': f"https://reddit.com{post.permalink}",
                            'lead_score': score,
                            'sentiment': self.analyze_sentiment(post),
                            'keywords_matched': self.find_matched_keywords(post, keywords)
                        }
                        
                        # Generate AI response suggestion
                        lead['suggested_response'] = await self.generate_response(lead)
                        
                        leads.append(lead)
                        
            except Exception as e:
                print(f"Error in {subreddit_name}: {e}")
                
        return leads
    
    def analyze_lead_quality(self, post):
        """Score lead quality based on multiple factors"""
        score = 0.5  # Base score
        
        # Factor 1: Post length (more text = more context)
        text_length = len(post.title) + len(post.selftext)
        score += min(0.2, text_length / 5000)
        
        # Factor 2: Engagement (upvotes + comments)
        engagement = post.score + post.num_comments
        score += min(0.15, engagement / 100)
        
        # Factor 3: Contains buying signals
        buying_signals = [
            'looking for', 'need a', 'recommend', 'suggest', 
            'best', 'affordable', 'cost-effective', 'solution',
            'help with', 'struggling', 'problem'
        ]
        
        text = (post.title + ' ' + post.selftext).lower()
        signal_count = sum(1 for signal in buying_signals if signal in text)
        score += min(0.2, signal_count * 0.05)
        
        return min(1.0, score)
    
    def analyze_sentiment(self, post):
        """Analyze sentiment of the post"""
        text = post.title + ' ' + post.selftext
        blob = TextBlob(text)
        
        return {
            'polarity': blob.sentiment.polarity,
            'subjectivity': blob.sentiment.subjectivity,
            'urgency': 'urgent' in text.lower() or 'asap' in text.lower()
        }
    
    def find_matched_keywords(self, post, keywords):
        """Find which keywords matched in the post"""
        text = (post.title + ' ' + post.selftext).lower()
        return [kw for kw in keywords if kw.lower() in text]
    
    async def generate_response(self, lead):
        """Generate AI-powered response suggestion"""
        
        prompt = f"""
        You're a B2B sales expert. Generate a helpful, non-spammy response to this Reddit post.
        
        Post Title: {lead['title']}
        Post Content: {lead['text']}
        
        Business Context: {self.business_data}
        
        Generate a response that:
        1. Provides immediate value/insight
        2. Acknowledges their specific problem
        3. Asks a thoughtful follow-up question
        4. Naturally positions your solution
        
        Keep it under 300 words and make it sound human, not like a bot.
        """
        
        try:
            response = self.groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You're a helpful B2B consultant who provides value first."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=300
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            return f"Error generating response: {e}"
    
    async def track_conversation(self, lead_id, response):
        """Track conversation in database"""
        # Store in database for analytics
        conversation = Conversation(
            user_id=self.user_id,
            lead_id=lead_id,
            response=response,
            status='pending',
            created_at=datetime.utcnow()
        )
        db.session.add(conversation)
        db.session.commit()
        
        return conversation.id