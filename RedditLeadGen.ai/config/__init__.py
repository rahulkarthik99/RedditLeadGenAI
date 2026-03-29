"""
Configuration module for RedditLeadGen SaaS.
Handles loading of YAML configurations, environment variables,
and provides factory configurations for different user types.
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConfigManager:
    """Manages all configuration files and provides access to factory configs"""
    
    def __init__(self, config_dir: str = None):
        """
        Initialize the ConfigManager.
        
        Args:
            config_dir: Path to config directory (defaults to current file's directory)
        """
        if config_dir is None:
            self.config_dir = Path(__file__).parent
        else:
            self.config_dir = Path(config_dir)
        
        self.factories = {}
        self._load_all_configs()
    
    def _load_all_configs(self):
        """Load all YAML configuration files in the config directory"""
        yaml_files = self.config_dir.glob("*.yaml")
        yaml_files = list(yaml_files) + list(self.config_dir.glob("*.yml"))
        
        for yaml_file in yaml_files:
            try:
                with open(yaml_file, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    if config and 'factory' in config:
                        factory_name = config['factory'].get('name', yaml_file.stem)
                        self.factories[factory_name] = {
                            'path': yaml_file,
                            'config': config,
                            'loaded_at': datetime.now()
                        }
                        logger.info(f"✅ Loaded factory config: {factory_name}")
            except Exception as e:
                logger.error(f"❌ Error loading {yaml_file}: {e}")
    
    def get_factory_config(self, factory_name: str = "B2B Lead Factory") -> Optional[Dict]:
        """
        Get a factory configuration by name.
        
        Args:
            factory_name: Name of the factory to retrieve
            
        Returns:
            Factory configuration dictionary or None if not found
        """
        if factory_name in self.factories:
            return self.factories[factory_name]['config']
        
        # Try to find by partial match
        for name, data in self.factories.items():
            if factory_name.lower() in name.lower():
                return data['config']
        
        logger.warning(f"⚠️ Factory '{factory_name}' not found")
        return None
    
    def get_all_factories(self) -> Dict:
        """Get all loaded factory configurations"""
        return {name: data['config'] for name, data in self.factories.items()}
    
    def create_user_factory_config(self, user_data: Dict, base_factory: str = "B2B Lead Factory") -> Dict:
        """
        Create a personalized factory configuration for a user.
        
        Args:
            user_data: Dictionary with user's business information
            base_factory: Name of the base factory to use
            
        Returns:
            Personalized factory configuration
        """
        base_config = self.get_factory_config(base_factory)
        if not base_config:
            logger.error(f"❌ Base factory '{base_factory}' not found")
            return None
        
        # Create a deep copy of the config
        import copy
        user_config = copy.deepcopy(base_config)
        
        # Personalize the factory name
        if 'factory' in user_config:
            business_name = user_data.get('business_name', 'Custom')
            user_config['factory']['name'] = f"{business_name} - {user_config['factory']['name']}"
        
        # Add user data to config for reference
        user_config['user_data'] = user_data
        user_config['created_at'] = datetime.now().isoformat()
        
        return user_config
    
    def save_user_config(self, user_config: Dict, user_id: int) -> str:
        """
        Save a user's personalized configuration to disk.
        
        Args:
            user_config: User's factory configuration
            user_id: User ID for filename
            
        Returns:
            Path to saved configuration file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"user_{user_id}_{timestamp}.yaml"
        filepath = self.config_dir / "user_configs" / filename
        
        # Create user_configs directory if it doesn't exist
        filepath.parent.mkdir(exist_ok=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            yaml.dump(user_config, f, allow_unicode=True, sort_keys=False)
        
        logger.info(f"✅ Saved user config for user {user_id}: {filepath}")
        return str(filepath)

class AppConfig:
    """Main application configuration from environment variables"""
    
    # Flask
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-key-change-in-production')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    TESTING = os.getenv('FLASK_TESTING', 'False').lower() == 'true'
    
    # Database
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///instance/leads.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Stripe
    STRIPE_PUBLIC_KEY = os.getenv('STRIPE_PUBLIC_KEY', '')
    STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY', '')
    STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET', '')
    
    # Stripe Price IDs (update these with your actual Stripe price IDs)
    STRIPE_PRICES = {
        'starter_monthly': os.getenv('STRIPE_PRICE_STARTER_MONTHLY', 'price_starter_monthly'),
        'starter_yearly': os.getenv('STRIPE_PRICE_STARTER_YEARLY', 'price_starter_yearly'),
        'pro_monthly': os.getenv('STRIPE_PRICE_PRO_MONTHLY', 'price_pro_monthly'),
        'pro_yearly': os.getenv('STRIPE_PRICE_PRO_YEARLY', 'price_pro_yearly'),
        'business_monthly': os.getenv('STRIPE_PRICE_BUSINESS_MONTHLY', 'price_business_monthly'),
        'business_yearly': os.getenv('STRIPE_PRICE_BUSINESS_YEARLY', 'price_business_yearly'),
    }
    
    # Redis
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
    
    # Groq AI
    GROQ_KEY = os.getenv('GROQ_KEY', '')
    GROQ_MODEL = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
    
    # Reddit API
    REDDIT_CLIENT_ID = os.getenv('REDDIT_CLIENT_ID', '')
    REDDIT_CLIENT_SECRET = os.getenv('REDDIT_CLIENT_SECRET', '')
    REDDIT_USER_AGENT = os.getenv('REDDIT_USER_AGENT', 'RedditLeadGen/1.0')
    
    # Email
    SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USERNAME = os.getenv('SMTP_USERNAME', '')
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'noreply@redditleadgen.com')
    
    # Application paths
    BASE_DIR = Path(__file__).parent.parent
    PRODUCTS_DIR = BASE_DIR / 'products'
    LOGS_DIR = BASE_DIR / 'logs'
    INSTANCE_DIR = BASE_DIR / 'instance'
    
    # Lead generation defaults
    DEFAULT_LEAD_LIMIT = 100
    MAX_LEAD_LIMIT = 1000
    CREDITS_PER_SEARCH = 5
    
    # Pricing plans (in cents for Stripe)
    PLANS = {
        'starter': {
            'name': 'Starter',
            'monthly_price': 4900,  # $49.00
            'yearly_price': 39900,  # $399.00 ($33.25/month)
            'leads_per_month': 50,
            'keywords': 5,
            'features': [
                '50 leads/month',
                '5 keywords tracked',
                'Basic analytics',
                'Email support'
            ]
        },
        'pro': {
            'name': 'Pro',
            'monthly_price': 9900,  # $99.00
            'yearly_price': 79900,  # $799.00 ($66.58/month)
            'leads_per_month': 200,
            'keywords': 20,
            'features': [
                '200 leads/month',
                '20 keywords tracked',
                'Advanced analytics',
                'Priority support',
                'API access'
            ]
        },
        'business': {
            'name': 'Business',
            'monthly_price': 24900,  # $249.00
            'yearly_price': 199900,  # $1999.00 ($166.58/month)
            'leads_per_month': 'Unlimited',
            'keywords': 50,
            'features': [
                'Unlimited leads',
                '50+ keywords',
                'Custom analytics',
                'Dedicated account manager',
                'White-label reports',
                'Team collaboration'
            ]
        }
    }
    
    @classmethod
    def get_plan_by_price_id(cls, price_id: str) -> Optional[str]:
        """Get plan name from Stripe price ID"""
        for plan, prices in cls.STRIPE_PRICES.items():
            if prices == price_id:
                # Extract plan name (starter, pro, business)
                return plan.split('_')[0]
        return None
    
    @classmethod
    def get_credits_for_plan(cls, plan: str) -> int:
        """Get number of credits for a plan"""
        credit_map = {
            'starter': 50,
            'pro': 200,
            'business': 500
        }
        return credit_map.get(plan, 0)

# Initialize the config manager
config_manager = ConfigManager()

# Create necessary directories
AppConfig.PRODUCTS_DIR.mkdir(exist_ok=True)
AppConfig.LOGS_DIR.mkdir(exist_ok=True)
AppConfig.INSTANCE_DIR.mkdir(exist_ok=True)

# Export commonly used configs
__all__ = [
    'AppConfig',
    'config_manager',
    'ConfigManager',
]

# Convenience function to get factory config
def get_factory(factory_name: str = "B2B Lead Factory") -> Optional[Dict]:
    """Quick access to factory configurations"""
    return config_manager.get_factory_config(factory_name)

# Log available factories on import
if config_manager.factories:
    logger.info(f"📊 Available factories: {', '.join(config_manager.factories.keys())}")
else:
    logger.warning("⚠️ No factory configurations found in config directory")