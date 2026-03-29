"""
Reddit scraper module for finding and analyzing Reddit posts and comments.
Handles all Reddit API interactions with proper rate limiting and error handling.
"""

import os
import time
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from pathlib import Path
import json

import praw
from praw.models import Submission, Comment
from prawcore.exceptions import Forbidden, NotFound, Redirect, ServerError
import requests

# Setup logging
logger = logging.getLogger(__name__)


class RedditScraper:
    """
    Main class for scraping Reddit content.
    Handles authentication, rate limiting, and data extraction.
    """
    
    def __init__(self, client_id: str = None, client_secret: str = None, user_agent: str = None):
        """
        Initialize the Reddit scraper with API credentials.
        
        Args:
            client_id: Reddit API client ID
            client_secret: Reddit API client secret
            user_agent: User agent string for Reddit API
        """
        self.client_id = client_id or os.getenv('REDDIT_CLIENT_ID')
        self.client_secret = client_secret or os.getenv('REDDIT_CLIENT_SECRET')
        self.user_agent = user_agent or os.getenv('REDDIT_USER_AGENT', 'RedditLeadGen/1.0')
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 2  # seconds between requests
        self.requests_made = 0
        self.requests_reset_time = datetime.utcnow()
        
        # Initialize Reddit instance
        self.reddit = None
        self._authenticate()
        
        # Cache for subreddit info
        self.subreddit_cache = {}
        self.cache_expiry = 3600  # 1 hour
        
        logger.info("✅ RedditScraper initialized")
    
    def _authenticate(self):
        """Authenticate with Reddit API"""
        try:
            if not all([self.client_id, self.client_secret]):
                logger.warning("⚠️ Reddit API credentials not found. Using read-only mode with limited access.")
                self.reddit = praw.Reddit(
                    client_id=self.client_id,
                    client_secret=self.client_secret,
                    user_agent=self.user_agent,
                    read_only=True
                )
            else:
                self.reddit = praw.Reddit(
                    client_id=self.client_id,
                    client_secret=self.client_secret,
                    user_agent=self.user_agent
                )
            
            # Test authentication
            self.reddit.user.me()
            logger.info("✅ Successfully authenticated with Reddit API")
            
        except Exception as e:
            logger.error(f"❌ Failed to authenticate with Reddit: {e}")
            self.reddit = None
    
    def _rate_limit(self):
        """Apply rate limiting to avoid hitting Reddit API limits"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
        self.requests_made += 1
        
        # Reset counter every minute
        if datetime.utcnow() - self.requests_reset_time > timedelta(minutes=1):
            self.requests_made = 0
            self.requests_reset_time = datetime.utcnow()
    
    def search_subreddits(self, query: str, limit: int = 25) -> List[Dict[str, Any]]:
        """
        Search for subreddits by name or topic.
        
        Args:
            query: Search query
            limit: Maximum number of results
            
        Returns:
            List of subreddit information
        """
        self._rate_limit()
        
        if not self.reddit:
            logger.error("❌ Reddit client not initialized")
            return []
        
        try:
            subreddits = []
            for subreddit in self.reddit.subreddits.search(query, limit=limit):
                subreddits.append({
                    'name': subreddit.display_name,
                    'title': subreddit.title,
                    'subscribers': subreddit.subscribers,
                    'description': subreddit.public_description[:200] if subreddit.public_description else '',
                    'url': f"https://reddit.com{subreddit.url}",
                    'over18': subreddit.over18,
                    'created_utc': datetime.fromtimestamp(subreddit.created_utc)
                })
            
            logger.info(f"✅ Found {len(subreddits)} subreddits matching '{query}'")
            return subreddits
            
        except Exception as e:
            logger.error(f"❌ Error searching subreddits: {e}")
            return []
    
    def get_subreddit_info(self, subreddit_name: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a subreddit.
        
        Args:
            subreddit_name: Name of the subreddit
            
        Returns:
            Subreddit information or None if not found
        """
        # Check cache
        if subreddit_name in self.subreddit_cache:
            cached = self.subreddit_cache[subreddit_name]
            if datetime.utcnow().timestamp() - cached['timestamp'] < self.cache_expiry:
                return cached['data']
        
        self._rate_limit()
        
        if not self.reddit:
            logger.error("❌ Reddit client not initialized")
            return None
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            
            # Load attributes
            _ = subreddit.display_name  # Force load
            
            info = {
                'name': subreddit.display_name,
                'title': subreddit.title,
                'description': subreddit.public_description,
                'full_description': subreddit.description[:500] if subreddit.description else '',
                'subscribers': subreddit.subscribers,
                'active_users': subreddit.active_user_count,
                'created_utc': datetime.fromtimestamp(subreddit.created_utc),
                'url': f"https://reddit.com{subreddit.url}",
                'over18': subreddit.over18,
                'language': subreddit.lang,
                'type': subreddit.subreddit_type,
                'submission_type': subreddit.submission_type
            }
            
            # Cache it
            self.subreddit_cache[subreddit_name] = {
                'data': info,
                'timestamp': datetime.utcnow().timestamp()
            }
            
            logger.info(f"✅ Retrieved info for r/{subreddit_name}")
            return info
            
        except NotFound:
            logger.warning(f"⚠️ Subreddit r/{subreddit_name} not found")
            return None
        except Forbidden:
            logger.warning(f"⚠️ Access forbidden to r/{subreddit_name}")
            return None
        except Exception as e:
            logger.error(f"❌ Error getting subreddit info: {e}")
            return None
    
    def search_posts(self, subreddit_name: str, keywords: List[str], 
                     limit: int = 100, time_filter: str = 'week',
                     sort: str = 'new') -> List[Dict[str, Any]]:
        """
        Search for posts in a subreddit matching keywords.
        
        Args:
            subreddit_name: Name of the subreddit to search
            keywords: List of keywords to search for
            limit: Maximum number of posts to return
            time_filter: 'hour', 'day', 'week', 'month', 'year', 'all'
            sort: 'relevance', 'hot', 'top', 'new', 'comments'
            
        Returns:
            List of posts with metadata
        """
        self._rate_limit()
        
        if not self.reddit:
            logger.error("❌ Reddit client not initialized")
            return []
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []
            
            # Build search query
            query = ' OR '.join([f'"{kw}"' for kw in keywords])
            
            for submission in subreddit.search(
                query, 
                sort=sort, 
                time_filter=time_filter, 
                limit=limit
            ):
                post_data = self._extract_post_data(submission)
                posts.append(post_data)
                
                # Get top comments if available
                if submission.num_comments > 0:
                    post_data['top_comments'] = self._get_top_comments(submission, limit=3)
            
            logger.info(f"✅ Found {len(posts)} posts in r/{subreddit_name}")
            return posts
            
        except Exception as e:
            logger.error(f"❌ Error searching posts in r/{subreddit_name}: {e}")
            return []
    
    def get_hot_posts(self, subreddit_name: str, limit: int = 25) -> List[Dict[str, Any]]:
        """Get hot posts from a subreddit"""
        return self._get_posts_by_method(subreddit_name, 'hot', limit)
    
    def get_new_posts(self, subreddit_name: str, limit: int = 25) -> List[Dict[str, Any]]:
        """Get new posts from a subreddit"""
        return self._get_posts_by_method(subreddit_name, 'new', limit)
    
    def get_top_posts(self, subreddit_name: str, time_filter: str = 'day', 
                      limit: int = 25) -> List[Dict[str, Any]]:
        """Get top posts from a subreddit"""
        self._rate_limit()
        
        if not self.reddit:
            return []
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []
            
            for submission in subreddit.top(time_filter=time_filter, limit=limit):
                posts.append(self._extract_post_data(submission))
            
            logger.info(f"✅ Got {len(posts)} top posts from r/{subreddit_name}")
            return posts
            
        except Exception as e:
            logger.error(f"❌ Error getting top posts: {e}")
            return []
    
    def _get_posts_by_method(self, subreddit_name: str, method: str, 
                             limit: int) -> List[Dict[str, Any]]:
        """Generic method to get posts by different listing types"""
        self._rate_limit()
        
        if not self.reddit:
            return []
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            posts = []
            
            method_func = getattr(subreddit, method)
            for submission in method_func(limit=limit):
                posts.append(self._extract_post_data(submission))
            
            logger.info(f"✅ Got {len(posts)} {method} posts from r/{subreddit_name}")
            return posts
            
        except Exception as e:
            logger.error(f"❌ Error getting {method} posts: {e}")
            return []
    
    def _extract_post_data(self, submission: Submission) -> Dict[str, Any]:
        """
        Extract relevant data from a Reddit submission.
        
        Args:
            submission: PRAW Submission object
            
        Returns:
            Dictionary with post data
        """
        return {
            'id': submission.id,
            'post_id': f"t3_{submission.id}",
            'title': submission.title,
            'text': submission.selftext[:1000] if submission.selftext else '',
            'author': str(submission.author) if submission.author else '[deleted]',
            'author_id': submission.author.id if submission.author else None,
            'created_utc': datetime.fromtimestamp(submission.created_utc),
            'score': submission.score,
            'upvote_ratio': submission.upvote_ratio,
            'num_comments': submission.num_comments,
            'url': f"https://reddit.com{submission.permalink}",
            'subreddit': submission.subreddit.display_name,
            'is_self': submission.is_self,
            'is_video': submission.is_video,
            'over_18': submission.over_18,
            'spoiler': submission.spoiler,
            'stickied': submission.stickied,
            'distinguished': submission.distinguished,
            'link_flair_text': submission.link_flair_text,
            'gilded': submission.gilded,
            'total_awards_received': submission.total_awards_received
        }
    
    def _get_top_comments(self, submission: Submission, limit: int = 5) -> List[Dict[str, Any]]:
        """Get top comments from a submission"""
        comments = []
        
        try:
            submission.comments.replace_more(limit=0)
            for comment in submission.comments[:limit]:
                if isinstance(comment, Comment):
                    comments.append({
                        'id': comment.id,
                        'author': str(comment.author) if comment.author else '[deleted]',
                        'body': comment.body[:500] if comment.body else '',
                        'score': comment.score,
                        'created_utc': datetime.fromtimestamp(comment.created_utc),
                        'is_submitter': comment.is_submitter,
                        'stickied': comment.stickied
                    })
        except Exception as e:
            logger.warning(f"⚠️ Error getting comments: {e}")
        
        return comments
    
    def get_user_info(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a Reddit user.
        
        Args:
            username: Reddit username
            
        Returns:
            User information or None if not found
        """
        self._rate_limit()
        
        if not self.reddit:
            return None
        
        try:
            redditor = self.reddit.redditor(username)
            
            # Force load
            _ = redditor.name
            
            info = {
                'name': redditor.name,
                'created_utc': datetime.fromtimestamp(redditor.created_utc),
                'comment_karma': redditor.comment_karma,
                'link_karma': redditor.link_karma,
                'is_employee': redditor.is_employee,
                'is_mod': redditor.is_mod,
                'is_gold': redditor.is_gold,
                'has_verified_email': redditor.has_verified_email
            }
            
            logger.info(f"✅ Retrieved info for u/{username}")
            return info
            
        except NotFound:
            logger.warning(f"⚠️ User u/{username} not found")
            return None
        except Exception as e:
            logger.error(f"❌ Error getting user info: {e}")
            return None
    
    def analyze_post_for_b2b(self, post_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze a post for B2B potential.
        
        Args:
            post_data: Post data dictionary
            
        Returns:
            Analysis results with scores and signals
        """
        text = (post_data.get('title', '') + ' ' + post_data.get('text', '')).lower()
        
        # B2B signals to look for
        signals = {
            'business_terms': ['business', 'company', 'startup', 'saas', 'b2b', 'enterprise'],
            'decision_maker': ['founder', 'ceo', 'cto', 'manager', 'director', 'owner'],
            'pain_points': ['problem', 'issue', 'struggling', 'difficult', 'challenge', 'hard'],
            'solution_seeking': ['looking for', 'need', 'recommend', 'suggestion', 'help', 'advice'],
            'budget_signals': ['budget', 'cost', 'price', 'affordable', 'expensive', 'cheap'],
            'timeline': ['asap', 'urgent', 'soon', 'deadline', 'immediately']
        }
        
        results = {}
        total_signals = 0
        
        for category, keywords in signals.items():
            matches = [kw for kw in keywords if kw in text]
            results[category] = {
                'detected': len(matches) > 0,
                'matches': matches,
                'count': len(matches)
            }
            total_signals += len(matches)
        
        # Calculate B2B score (0-100)
        b2b_score = min(100, total_signals * 10)
        
        return {
            'b2b_score': b2b_score,
            'signals': results,
            'total_signals': total_signals,
            'is_b2b_opportunity': b2b_score >= 30,
            'analysis_timestamp': datetime.utcnow().isoformat()
        }
    
    def save_posts_to_file(self, posts: List[Dict[str, Any]], filename: str):
        """Save posts to a JSON file"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(posts, f, indent=2, default=str)
            logger.info(f"✅ Saved {len(posts)} posts to {filename}")
        except Exception as e:
            logger.error(f"❌ Error saving posts: {e}")
    
    def load_posts_from_file(self, filename: str) -> List[Dict[str, Any]]:
        """Load posts from a JSON file"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                posts = json.load(f)
            logger.info(f"✅ Loaded {len(posts)} posts from {filename}")
            return posts
        except Exception as e:
            logger.error(f"❌ Error loading posts: {e}")
            return []


class RedditStreamScraper(RedditScraper):
    """
    Extended scraper that can stream live posts from subreddits.
    Useful for real-time lead monitoring.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.active_streams = {}
    
    def stream_subreddit(self, subreddit_name: str, callback=None, 
                         stream_type: str = 'submissions'):
        """
        Stream live posts from a subreddit.
        
        Args:
            subreddit_name: Subreddit to stream
            callback: Function to call for each new post
            stream_type: 'submissions' or 'comments'
        """
        if not self.reddit:
            logger.error("❌ Reddit client not initialized")
            return
        
        try:
            subreddit = self.reddit.subreddit(subreddit_name)
            
            if stream_type == 'submissions':
                stream = subreddit.stream.submissions()
            else:
                stream = subreddit.stream.comments()
            
            self.active_streams[subreddit_name] = stream
            
            logger.info(f"📡 Started streaming {stream_type} from r/{subreddit_name}")
            
            for item in stream:
                if not self.active_streams.get(subreddit_name):
                    break
                
                if stream_type == 'submissions':
                    data = self._extract_post_data(item)
                else:
                    data = {
                        'id': item.id,
                        'body': item.body[:500],
                        'author': str(item.author) if item.author else '[deleted]',
                        'subreddit': item.subreddit.display_name,
                        'post_id': item.submission.id,
                        'created_utc': datetime.fromtimestamp(item.created_utc),
                        'score': item.score
                    }
                
                if callback:
                    callback(data)
                
                self._rate_limit()
                
        except Exception as e:
            logger.error(f"❌ Stream error: {e}")
    
    def stop_stream(self, subreddit_name: str):
        """Stop streaming from a subreddit"""
        if subreddit_name in self.active_streams:
            del self.active_streams[subreddit_name]
            logger.info(f"🛑 Stopped streaming from r/{subreddit_name}")


# Convenience function to create a scraper instance
def create_scraper() -> Optional[RedditScraper]:
    """Create and return a configured Reddit scraper"""
    try:
        return RedditScraper()
    except Exception as e:
        logger.error(f"❌ Failed to create scraper: {e}")
        return None