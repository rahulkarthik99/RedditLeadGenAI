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

        if self.scraper and self.scraper.reddit:
            # Use real Reddit data
            for subreddit in subreddits[:5]:
                sub_name = subreddit.replace('r/', '') if subreddit.startswith('r/') else subreddit  # Limit to 5 subreddits per search
                try:
                    posts = self.scraper.search_posts(
                        subreddit_name=sub_name,
                        keywords=keywords,
                        limit=limit // len(subreddits)
                    )

                    # Analyze and enrich posts
                    for post in posts:
                        post['post_id'] = post.get('id', '')
                        # Add B2B analysis
                        b2b_analysis = self.scraper.analyze_post_for_b2b(post)
                        post['b2b_analysis'] = b2b_analysis

                        # Calculate lead score
                        base_score = data_processor.calculate_lead_score(post)
                        b2b_score_normalized = b2b_analysis.get('b2b_score', 0) / 100.0
                        post['lead_score'] = (base_score / 100.0 * 0.4) + (b2b_score_normalized * 0.6)
                        post['sentiment'] = {'polarity': 0.5, 'subjectivity': 0.5, 'urgency': False}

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
            # Fallback to mock data if no search results or scraper unavailable
            logger.info("ℹ️ Using mock data generator for leads.")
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
        import uuid
        from datetime import datetime, timedelta

        if not keywords:
            keywords = ['software', 'SaaS', 'tool', 'solution']

        if not subreddits:
            subreddits = ['r/SaaS', 'r/startups', 'r/entrepreneur', 'r/smallbusiness']

        mock_authors = [
            'tech_founder_99', 'marketing_pro', 'growth_hacker', 'ceo_in_making',
            'startup_guy', 'dev_ops_ninja', 'sales_leader', 'b2b_expert',
            'scaling_business', 'need_advice_now', 'bootstrap_hero'
        ]

        num_leads = min(limit, random.randint(5, 15))

        for i in range(num_leads):
            template = random.choice(templates)
            keyword = random.choice(keywords)
            subreddit = random.choice(subreddits)

            subreddit_name = subreddit.replace('r/', '') if subreddit.startswith('r/') else subreddit

            days_ago = random.randint(0, 7)
            hours_ago = random.randint(0, 23)
            minutes_ago = random.randint(0, 59)
            created_time = datetime.utcnow() - timedelta(days=days_ago, hours=hours_ago, minutes=minutes_ago)

            base_score = template['score']
            score = max(1, base_score + random.randint(-10, 20))
            comments = max(0, template['comments'] + random.randint(-5, 15))

            post_id = f"mock_{uuid.uuid4().hex[:8]}"
            author = random.choice(mock_authors)

            polarity = random.uniform(0.1, 0.9)
            subjectivity = random.uniform(0.3, 0.9)
            urgency = random.choice([True, False, False, False])

            base_lead_score = random.uniform(0.3, 0.7)
            if urgency:
                base_lead_score += 0.2
            lead_score = min(0.99, base_lead_score)

            mock_leads.append({
                'post_id': post_id,
                'title': template['title'].format(keyword=keyword),
                'text': template['text'].format(keyword=keyword),
                'author': author,
                'subreddit': subreddit_name,
                'url': f"https://reddit.com/r/{subreddit_name}/comments/{post_id}/",
                'score': score,
                'comments': comments,
                'num_comments': comments,
                'created': created_time,
                'created_utc': created_time,
                'lead_score': lead_score,
                'sentiment': {
                    'polarity': polarity,
                    'subjectivity': subjectivity,
                    'urgency': urgency
                },
                'keywords_matched': [keyword],
                'b2b_analysis': {
                    'b2b_score': int(lead_score * 100),
                    'is_b2b_opportunity': lead_score > 0.5,
                    'total_signals': random.randint(1, 5)
                }
            })

        return mock_leads