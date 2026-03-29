#!/usr/bin/env python3
"""Initialize the database"""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app import create_app, db
from app.models import *

def init_database():
    """Create all database tables"""
    app = create_app()
    
    with app.app_context():
        # This creates all tables
        db.create_all()
        
        # Verify it worked
        db_path = Path(app.instance_path) / 'leads.db'
        if db_path.exists():
            print(f"✅ Database created at: {db_path}")
            print(f"📊 Size: {db_path.stat().st_size / 1024:.2f} KB")
            
            # Show tables
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"📋 Tables created: {', '.join(tables)}")
        else:
            print("❌ Database creation failed!")

if __name__ == '__main__':
    init_database()