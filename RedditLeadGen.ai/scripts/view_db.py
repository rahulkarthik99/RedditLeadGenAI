#!/usr/bin/env python3
"""View database contents"""

import os
import sys
from pathlib import Path
from prettytable import PrettyTable

sys.path.append(str(Path(__file__).parent.parent))

from app import create_app
from app.models import *

app = create_app()

def view_table(model, limit=10):
    """View contents of a table"""
    with app.app_context():
        records = model.query.limit(limit).all()
        
        if not records:
            print(f"No records in {model.__tablename__}")
            return
        
        # Get column names
        columns = model.__table__.columns.keys()
        
        # Create table
        table = PrettyTable()
        table.field_names = columns
        
        # Add rows
        for record in records:
            row = []
            for col in columns:
                value = getattr(record, col)
                # Truncate long text
                if isinstance(value, str) and len(value) > 50:
                    value = value[:50] + "..."
                row.append(value)
            table.add_row(row)
        
        print(f"\n📊 {model.__tablename__} ({len(records)} records):")
        print(table)

if __name__ == '__main__':
    with app.app_context():
        view_table(User)
        view_table(Lead)
        view_table(Keyword)