# scripts/backup_db.py
import shutil
from datetime import datetime

backup_name = f"backups/leads_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
shutil.copy2('instance/leads.db', backup_name)
print(f"✅ Backed up to {backup_name}")