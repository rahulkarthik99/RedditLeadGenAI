"""
Lead generator utility for finding and analyzing Reddit leads.
Uses RedditScraper for data collection and adds AI-powered analysis.
"""

import logging
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import json

from app.utils.reddit_scraper import RedditScraper, create_scraper
from app.utils import data_processor, cache_manager

logger = logging.getLogger(__name__)


class LeadGenerator:
    """Handles lead generation and analysis using Reddit data"""
    
    def __init__(self, user_id: int, user_data: Dict[str, Any]):
        """
        Initialize the lead generator.
        
        Args:
            user_id: User ID
            user_data: User business information
        """
        self.user_id = user_id
        self.user_data = user_data
        
        # Initialize Reddit scraper
        self.scraper = create_scraper()
        if not self.scraper:
            logger.warning("⚠️ Reddit scraper not available. Using mock data mode.")
        
        # Cache for leads
        self.leads_cache = {}
        
        logger.info(f"✅ LeadGenerator initialized for user {user_id}")
    
    def find_leads(self, keywords: List[str], subreddits: List[str], 
                   limit: int = 100, use_cache: bool = True) -> List[Dict[str, Any]]:
        """
        Find leads based on keywords and subreddits.
        
        Args:
            keywords: List of keywords to search for
            subreddits: List of subreddits to search in
            limit: Maximum number of posts to analyze
            use_cache: Whether to use cached results
            
        Returns:
            List of lead dictionaries
        """
        # Check cache first
        cache_key = f"leads_{self.user_id}_{','.join(keywords)}_{','.join(subreddits)}"
        if use_cache:
            cached = cache_manager.get(cache_key)
            if cached:
                logger.info(f"📦 Returning {len(cached)} cached leads")
                return cached
        
        all_leads = []
        
        if self.scraper:
            # Use real Reddit data
            for subreddit in subreddits[:5]:  # Limit to 5 subreddits per search
                try:
                    posts = self.scraper.search_posts(
                        subreddit_name=subreddit,
                        keywords=keywords,
                        limit=limit // len(subreddits)
                    )
                    
                    # Analyze and enrich posts
                    for post in posts:
                        # Add B2B analysis
                        b2b_analysis = self.scraper.analyze_post_for_b2b(post)
                        post['b2b_analysis'] = b2b_analysis
                        
                        # Calculate lead score
                        post['lead_score'] = data_processor.calculate_lead_score(post)
                        
                        # Generate suggested response
                        post['suggested_response'] = self.generate_response(post)
                        
                        # Track matched keywords
                        post['keywords_matched'] = [
                            kw for kw in keywords 
                            if kw.lower() in (post['title'] + ' ' + post['text']).lower()
                        ]
                    
                    all_leads.extend(posts)
                    
                except Exception as e:
                    logger.error(f"❌ Error searching r/{subreddit}: {e}")
        else:
            # Use mock data for testing
            all_leads = self._generate_mock_leads(keywords, subreddits, limit)
        
        # Sort by lead score
        all_leads.sort(key=lambda x: x.get('lead_score', 0), reverse=True)
        
        # Cache results
        cache_manager.set(cache_key, all_leads, ttl=1800)  # 30 minutes
        
        logger.info(f"✅ Found {len(all_leads)} leads")
        return all_leads
    
    def generate_response(self, lead_data: Dict[str, Any], 
                         custom_instructions: str = "") -> str:
        """
        Generate an AI response for a lead.
        
        Args:
            lead_data: Lead information
            custom_instructions: Additional instructions for response
            
        Returns:
            Generated response text
        """
        # Extract key information
        title = lead_data.get('title', '')
        text = lead_data.get('text', '')[:300]
        author = lead_data.get('author', 'there')
        matched_keywords = lead_data.get('keywords_matched', [])
        b2b_score = lead_data.get('b2b_analysis', {}).get('b2b_score', 50)
        
        # Build response based on lead quality
        if b2b_score >= 70:
            # High-quality lead - more detailed response
            response = f"""Hi u/{author},

I came across your post about "{title[:50]}..." and wanted to share some thoughts.

At {self.user_data.get('business_name', 'our company')}, we specialize in {self.user_data.get('niche', 'this area')} and have helped similar businesses with exactly these challenges.

I noticed you mentioned {' and '.join(matched_keywords[:2])}. Would you be open to a quick chat about how we've solved this for others? Happy to share some specific examples.

What's the biggest pain point you're dealing with right now?

Best regards"""
        
        elif b2b_score >= 40:
            # Medium-quality lead - helpful but shorter
            response = f"""Hi u/{author},

Interesting post about {title[:40]}...!

I work with {self.user_data.get('business_name', 'companies in this space')} and we've seen some great solutions for {' and '.join(matched_keywords[:1])} if you're still looking.

Would you like me to share some resources that might help?

Cheers"""
        
        else:
            # Lower-quality lead - just be helpful
            response = f"""Hi u/{author},

Just saw your post and wanted to offer some thoughts. 

We work with {self.user_data.get('target_audience', 'businesses like yours')} and might have some insights that could help with your situation.

Feel free to DM me if you'd like to discuss further!

Best"""
        
        # Add custom instructions if provided
        if custom_instructions:
            response += f"\n\nP.S. {custom_instructions}"
        
        return response
    
    def score_lead(self, lead_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Provide detailed scoring for a lead.
        
        Args:
            lead_data: Lead information
            
        Returns:
            Dictionary with detailed scoring
        """
        score = data_processor.calculate_lead_score(lead_data)
        b2b_analysis = lead_data.get('b2b_analysis', {})
        
        return {
            'overall_score': score,
            'b2b_score': b2b_analysis.get('b2b_score', 0),
            'signals_detected': b2b_analysis.get('total_signals', 0),
            'engagement_potential': min(100, lead_data.get('num_comments', 0) * 5),
            'recency_score': self._calculate_recency_score(lead_data.get('created_utc')),
            'recommendation': self._get_recommendation(score)
        }
    
    def _calculate_recency_score(self, created_date) -> int:
        """Calculate score based on post recency"""
        if not created_date:
            return 50
        
        if isinstance(created_date, str):
            try:
                created_date = datetime.fromisoformat(created_date)
            except:
                return 50
        
        days_old = (datetime.utcnow() - created_date).days
        
        if days_old < 1:
            return 100
        elif days_old < 3:
            return 80
        elif days_old < 7:
            return 60
        elif days_old < 14:
            return 40
        else:
            return 20
    
    def _get_recommendation(self, score: float) -> str:
        """Get action recommendation based on score"""
        if score >= 80:
            return "🔥 Hot lead - Respond immediately"
        elif score >= 60:
            return "⭐ Good lead - Respond within 24 hours"
        elif score >= 40:
            return "📌 Warm lead - Monitor and respond"
        else:
            return "👀 Cold lead - Track but low priority"
    
    def _generate_mock_leads(self, keywords: List[str], subreddits: List[str], 
                            limit: int) -> List[Dict[str, Any]]:
        """Generate mock leads for testing"""
        mock_leads = []
        
        templates = [
            {
                'title': 'Looking for {keyword} solution for my growing business',
                'text': 'We are a small startup looking for a {keyword} tool that can help us scale. Any recommendations? We have about 50 employees and need something that integrates with our existing stack.',
                'score': 25,
                'comments': 12
            },
            {
                'title': 'Has anyone tried {keyword} for B2B?',
                'text': 'Considering implementing {keyword} for our sales team. Looking for real experiences and recommendations. Budget is around $5k/month.',
                'score': 45,
                'comments': 23
            },
            {
                'title': 'Need help with {keyword} implementation',
                'text': 'We are struggling with {keyword} and need expert advice. Currently using spreadsheets but it\'s not working anymore.',
                'score': 15,
                'comments': 8
            },
            {
                'title': 'Best {keyword} tools for startups?',
                'text': 'Just raised our seed round and need to set up proper {keyword}. What do you recommend for early-stage startups?',
                'score': 35,
                'comments': 18
            },
            {
                'title': '{keyword} vs competitors - which one to choose?',
                'text': 'Evaluating different {keyword} solutions. Has anyone made the switch recently? Would love to hear about your experience.',
                'score': 55,
                'comments': 31
            }
        ]
        
        import random
        from datetime import datetime, timedelta
        
        for i in range(min(limit, 20)):
            template = random.choice(templates)
            keyword = random.choice(keywords) if