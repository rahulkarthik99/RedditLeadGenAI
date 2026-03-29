"""
Utilities module for RedditLeadGen.
Contains helper functions and classes for lead generation, Reddit scraping, and data processing.
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

# Setup logging
logger = logging.getLogger(__name__)

# Import utility classes (will be defined in separate files)
try:
    from app.utils.lead_generator import LeadGenerator
except ImportError as e:
    logger.warning(f"⚠️ lead_generator.py not available: {e}")
    LeadGenerator = None

try:
    from app.utils.reddit_scraper import RedditScraper
except ImportError as e:
    logger.warning(f"⚠️ reddit_scraper.py not available: {e}")
    RedditScraper = None


class DataProcessor:
    """Helper class for processing and formatting data"""
    
    @staticmethod
    def format_lead_for_display(lead: Dict[str, Any]) -> Dict[str, Any]:
        """Format lead data for display in templates"""
        return {
            'id': lead.get('id'),
            'title': lead.get('title', 'Untitled'),
            'text': lead.get('text', '')[:200] + '...' if len(lead.get('text', '')) > 200 else lead.get('text', ''),
            'author': lead.get('author', 'unknown'),
            'subreddit': lead.get('subreddit', 'unknown'),
            'score': lead.get('score', 0),
            'comments': lead.get('comments', 0),
            'url': lead.get('url', '#'),
            'created': lead.get('created'),
            'lead_score': lead.get('lead_score', 0),
            'status': lead.get('status', 'new'),
            'sentiment': lead.get('sentiment', {}),
            'keywords_matched': lead.get('keywords_matched', [])
        }
    
    @staticmethod
    def calculate_lead_score(lead_data: Dict[str, Any]) -> float:
        """Calculate a quality score for a lead"""
        score = 50.0  # Base score
        
        # Factor 1: Post length (more context = better)
        text_length = len(lead_data.get('text', ''))
        if text_length > 500:
            score += 20
        elif text_length > 200:
            score += 10
        
        # Factor 2: Engagement
        upvotes = lead_data.get('score', 0)
        comments = lead_data.get('comments', 0)
        if upvotes > 50 or comments > 20:
            score += 20
        elif upvotes > 20 or comments > 10:
            score += 10
        
        # Factor 3: Recency
        created = lead_data.get('created')
        if created:
            days_old = (datetime.utcnow() - created).days
            if days_old < 1:
                score += 15
            elif days_old < 3:
                score += 10
            elif days_old < 7:
                score += 5
        
        # Factor 4: Contains buying signals
        buying_signals = ['looking for', 'need', 'recommend', 'help', 'suggestion', 'advice']
        text = (lead_data.get('title', '') + ' ' + lead_data.get('text', '')).lower()
        signal_count = sum(1 for signal in buying_signals if signal in text)
        score += signal_count * 5
        
        return min(100, max(0, score))
    
    @staticmethod
    def extract_keywords_from_text(text: str, min_length: int = 3) -> List[str]:
        """Extract potential keywords from text"""
        import re
        from collections import Counter
        
        # Remove special characters and split
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        
        # Filter out common words
        stop_words = {'the', 'and', 'for', 'with', 'that', 'this', 'from', 'have', 'were', 'was'}
        keywords = [w for w in words if w not in stop_words]
        
        # Count frequencies and return top ones
        keyword_counts = Counter(keywords)
        return [word for word, count in keyword_counts.most_common(10)]
    
    @staticmethod
    def generate_lead_summary(lead: Dict[str, Any]) -> str:
        """Generate a one-line summary of a lead"""
        title = lead.get('title', 'No title')
        subreddit = lead.get('subreddit', 'unknown')
        score = lead.get('lead_score', 0)
        
        if score >= 80:
            emoji = "🔥"
        elif score >= 60:
            emoji = "⭐"
        else:
            emoji = "📌"
        
        return f"{emoji} {title[:50]}... ({subreddit})"


class CacheManager:
    """Simple cache manager for storing temporary data"""
    
    def __init__(self):
        self._cache = {}
        self._timestamps = {}
    
    def set(self, key: str, value: Any, ttl: int = 300):
        """Store value in cache with TTL in seconds"""
        self._cache[key] = value
        self._timestamps[key] = datetime.utcnow().timestamp() + ttl
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired"""
        if key in self._cache:
            if datetime.utcnow().timestamp() <= self._timestamps.get(key, 0):
                return self._cache[key]
            else:
                # Expired
                self.delete(key)
        return None
    
    def delete(self, key: str):
        """Delete value from cache"""
        self._cache.pop(key, None)
        self._timestamps.pop(key, None)
    
    def clear(self):
        """Clear all cache"""
        self._cache.clear()
        self._timestamps.clear()


# Create global instances
cache_manager = CacheManager()
data_processor = DataProcessor()

# Explicit exports
__all__ = [
    'LeadGenerator',
    'RedditScraper',
    'DataProcessor',
    'CacheManager',
    'cache_manager',
    'data_processor',
]

# Log available utilities
logger.info("✅ Utils module initialized")
if LeadGenerator:
    logger.info("  - LeadGenerator available")
if RedditScraper:
    logger.info("  - RedditScraper available")