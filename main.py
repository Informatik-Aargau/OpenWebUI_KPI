"""
KPI Data Extraction Script
Entry point for the ETL process.
"""

import sys
from datetime import datetime

from create_db import create_tables
from etl import run_etl


if __name__ == "__main__":
    # Ensure database tables exist
    exit_code = create_tables()
    if exit_code != 0:
        sys.exit(exit_code)
    
    # Parse optional date argument (format: YYYY-MM-DD)
    target_date = None
    if len(sys.argv) > 1:
        target_date = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()
    
    sys.exit(run_etl(target_date))
    