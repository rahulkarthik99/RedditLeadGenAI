"""
Scripts module for RedditLeadGen.
Contains utility scripts for database management, lead generation, and maintenance.
"""

import os
import sys
import logging
import json
import shutil
import time
import zipfile
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

# Add parent directory to path so we can import from app
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import factory modules
try:
    from scripts.produce import B2BLeadFactory
except ImportError as e:
    logger.warning(f"⚠️ produce.py not available: {e}")
    B2BLeadFactory = None


class ScriptManager:
    """Manages all script operations"""
    
    def __init__(self):
        self.scripts_dir = Path(__file__).parent
        self.project_root = self.scripts_dir.parent
        self.products_dir = self.project_root / 'products'
        self.instance_dir = self.project_root / 'instance'
        self.logs_dir = self.project_root / 'logs'
        
        # Create directories if they don't exist
        self.products_dir.mkdir(exist_ok=True)
        self.instance_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)
        
        logger.info(f"✅ ScriptManager initialized")
        logger.info(f"📁 Scripts dir: {self.scripts_dir}")
        logger.info(f"📁 Products dir: {self.products_dir}")
    
    def run_factory(self, user_data: Dict[str, Any], user_id: int = None) -> Optional[str]:
        """
        Run the B2B lead factory for a user
        
        Args:
            user_data: User business information
            user_id: Optional user ID for tracking
            
        Returns:
            Path to generated output directory or None if failed
        """
        if B2BLeadFactory is None:
            logger.error("❌ B2BLeadFactory not available")
            return None
        
        try:
            # Initialize factory
            config_path = self.scripts_dir.parent / 'config' / 'b2b_lead_factory.yaml'
            factory = B2BLeadFactory(config_path=str(config_path))
            
            # Set user data
            factory.user_data = user_data
            
            # Create output directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            business_name = user_data.get('business_name', 'unknown').lower().replace(' ', '_')
            
            if user_id:
                base_dir = self.products_dir / 'b2b_leads' / f"user_{user_id}_{business_name}_{timestamp}"
            else:
                base_dir = self.products_dir / 'b2b_leads' / f"{business_name}_{timestamp}"
            
            factory.base_dir = str(base_dir)
            os.makedirs(factory.base_dir, exist_ok=True)
            
            logger.info(f"🚀 Running factory for {business_name}")
            logger.info(f"📁 Output: {factory.base_dir}")
            
            # Generate modules
            module_results = []
            for module in factory.modules:
                logger.info(f"  📝 Generating {module['display_name']}...")
                prompt = factory.build_prompt(module, factory.user_data)
                result = factory.generate_content(prompt, module['name'])
                
                folder = f"{factory.base_dir}/analysis_engine"
                os.makedirs(folder, exist_ok=True)
                
                file_path = f"{folder}/{module['name']}.md"
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(result)
                
                module_results.append(module['name'])
            
            # Generate HTML report
            logger.info("📊 Generating HTML report...")
            html_content = factory.generate_html_report()
            with open(f"{factory.base_dir}/report.html", "w", encoding="utf-8") as f:
                f.write(html_content)
            
            # Save user data
            with open(f"{factory.base_dir}/user_profile.json", "w", encoding="utf-8") as f:
                json.dump(user_data, f, indent=2)
            
            logger.info(f"✅ Factory completed successfully!")
            logger.info(f"📁 Output directory: {factory.base_dir}")
            
            return factory.base_dir
            
        except Exception as e:
            logger.error(f"❌ Factory failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def list_generated_leads(self, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        List all generated lead reports
        
        Args:
            user_id: Optional user ID to filter by
            
        Returns:
            List of report information
        """
        reports = []
        leads_dir = self.products_dir / 'b2b_leads'
        
        if not leads_dir.exists():
            return reports
        
        for item in leads_dir.iterdir():
            if item.is_dir():
                # Check if this is a user-specific folder
                if user_id and not item.name.startswith(f"user_{user_id}_"):
                    continue
                
                report_file = item / 'report.html'
                if report_file.exists():
                    reports.append({
                        'path': str(item),
                        'name': item.name,
                        'report_url': str(report_file),
                        'created': datetime.fromtimestamp(item.stat().st_ctime),
                        'modified': datetime.fromtimestamp(item.stat().st_mtime)
                    })
        
        return sorted(reports, key=lambda x: x['created'], reverse=True)
    
    def cleanup_old_reports(self, days: int = 30) -> int:
        """
        Delete reports older than specified days
        
        Args:
            days: Age threshold in days
            
        Returns:
            Number of deleted directories
        """
        cutoff = time.time() - (days * 24 * 60 * 60)
        deleted = 0
        
        leads_dir = self.products_dir / 'b2b_leads'
        if not leads_dir.exists():
            return 0
        
        for item in leads_dir.iterdir():
            if item.is_dir() and item.stat().st_ctime < cutoff:
                shutil.rmtree(item)
                deleted += 1
                logger.info(f"🗑️ Deleted old report: {item.name}")
        
        return deleted


# Create global script manager instance
script_manager = ScriptManager()


# Convenience functions
def run_factory_for_user(user_data: Dict[str, Any], user_id: int = None) -> Optional[str]:
    """Quick function to run factory for a user"""
    return script_manager.run_factory(user_data, user_id)


def init_database():
    """Initialize the database"""
    try:
        from app import create_app, db
        from app.models import User, Keyword, Lead, Conversation, UserSubreddit, SearchHistory, Analytics, Invoice
        
        app = create_app()
        with app.app_context():
            db.create_all()
            logger.info("✅ Database initialized")
            return True
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        return False


def backup_database() -> Optional[str]:
    """Backup the database"""
    db_path = script_manager.instance_dir / 'leads.db'
    if not db_path.exists():
        logger.error("❌ Database not found")
        return None
    
    backup_dir = script_manager.scripts_dir / 'backups'
    backup_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = backup_dir / f'leads_backup_{timestamp}.db'
    
    shutil.copy2(db_path, backup_path)
    logger.info(f"✅ Database backed up to {backup_path}")
    
    return str(backup_path)


def seed_test_data() -> Optional[int]:
    """Seed the database with test data"""
    try:
        from app import create_app
        from app.models import db, User, Keyword, UserSubreddit
        import random
        
        app = create_app()
        with app.app_context():
            # Create test user
            test_user = User(
                email='test@example.com',
                username='testuser',
                business_name='Test SaaS Company',
                business_description='AI-powered marketing tool for B2B companies',
                niche='B2B Marketing Automation',
                target_audience='Marketing Agencies',
                subscription_status='active',
                subscription_plan='pro',
                credits=200,
                email_verified=True
            )
            test_user.set_password('password123')
            db.session.add(test_user)
            db.session.commit()
            
            # Add keywords
            keywords = [
                'looking for marketing automation',
                'need crm software',
                'best email marketing tool',
                'recommend analytics platform',
                'help with lead generation',
                'struggling with sales',
                'affordable marketing solution'
            ]
            
            for kw in keywords:
                keyword = Keyword(
                    user_id=test_user.id,
                    keyword=kw,
                    category=random.choice(['pain_point', 'solution', 'comparison'])
                )
                db.session.add(keyword)
            
            # Add subreddits
            subreddits = [
                ('r/SaaS', 'professional_hub', 1),
                ('r/startups', 'professional_hub', 1),
                ('r/marketing', 'niche_community', 2),
                ('r/entrepreneur', 'professional_hub', 1),
                ('r/smallbusiness', 'niche_community', 2)
            ]
            
            for name, category, priority in subreddits:
                sub = UserSubreddit(
                    user_id=test_user.id,
                    subreddit_name=name,
                    category=category,
                    priority=priority
                )
                db.session.add(sub)
            
            db.session.commit()
            logger.info(f"✅ Test data seeded! User ID: {test_user.id}")
            logger.info(f"📧 Email: test@example.com")
            logger.info(f"🔑 Password: password123")
            
            return test_user.id
    except Exception as e:
        logger.error(f"❌ Failed to seed test data: {e}")
        return None


def backup_everything() -> Optional[str]:
    """Backup database and all generated content"""
    try:
        # Create backup directory
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_dir = Path('backups') / f'full_backup_{timestamp}'
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Backup database
        db_backup = backup_database()
        if db_backup:
            shutil.copy(db_backup, backup_dir)
        
        # Backup products
        products_backup = backup_dir / 'products'
        if script_manager.products_dir.exists():
            shutil.copytree(script_manager.products_dir, products_backup)
        
        # Create zip
        zip_path = f"backups/full_backup_{timestamp}.zip"
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(backup_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, backup_dir.parent)
                    zipf.write(file_path, arcname)
        
        logger.info(f"✅ Full backup created: {zip_path}")
        return zip_path
    except Exception as e:
        logger.error(f"❌ Backup failed: {e}")
        return None


# Explicitly define what gets exported
__all__ = [
    'ScriptManager',
    'script_manager',
    'B2BLeadFactory',
    'run_factory_for_user',
    'init_database',
    'backup_database',
    'seed_test_data',
    'backup_everything',
]

# If script is run directly, show help
if __name__ == '__main__':
    print("""
    🚀 RedditLeadGen Scripts Module
    ================================
    
    Available functions:
    
    📦 Factory Operations:
        run_factory_for_user(user_data, user_id) - Generate leads for a user
        script_manager.list_generated_leads(user_id) - List all generated reports
        
    💾 Database Operations:
        init_database() - Create database tables
        backup_database() - Backup the database
        seed_test_data() - Add test data
        
    🧹 Maintenance:
        script_manager.cleanup_old_reports(days=30) - Delete old reports
        backup_everything() - Full backup of database and products
    
    Example usage:
        from scripts import run_factory_for_user, init_database
        
        # Initialize database
        init_database()
        
        # Generate leads
        user_data = {
            'business_name': 'My SaaS',
            'niche': 'AI marketing tool',
            'target_audience': 'Marketing agencies',
            'customer_job_titles': 'Marketing Manager, CMO',
            'pain_points': 'Low conversion rates',
            'business_stage': 'Growing',
            'weekly_lead_goal': '20'
        }
        output_dir = run_factory_for_user(user_data, user_id=1)
    """)