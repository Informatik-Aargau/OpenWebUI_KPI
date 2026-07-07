"""
Database Setup Script
Creates the required tables and indexes for the KPI analytics database.
"""

import os
import sys
from dotenv import load_dotenv
import psycopg2

# Load environment variables
load_dotenv()

# Target database connection (Analytics/KPI data)
TARGET_DB_CONFIG = {
    "host": os.getenv("TARGET_DB_HOST", "localhost"),
    "port": os.getenv("TARGET_DB_PORT", "5432"),
    "database": os.getenv("TARGET_DB_NAME", "dfr_openwebui_analytics_stage"),
    "user": os.getenv("TARGET_DB_USER"),
    "password": os.getenv("TARGET_DB_PASSWORD"),
}

# SQL statements to create tables and indexes
CREATE_TABLES_SQL = """
-- Batch execution tracking table
CREATE TABLE IF NOT EXISTS public.kpi_batch_execution (
    id SERIAL PRIMARY KEY,
    start TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "end" TIMESTAMP,
    duration INTEGER,  -- duration in seconds
    exit_code INTEGER
);

-- Daily figures table
CREATE TABLE IF NOT EXISTS public.kpi_daily_figures (
    id SERIAL PRIMARY KEY,
    batch_id BIGINT NOT NULL REFERENCES public.kpi_batch_execution(id),
    date DATE NOT NULL,
    file_count INTEGER DEFAULT 0,
    chat_count INTEGER DEFAULT 0,
    user_count INTEGER DEFAULT 0,
    active_user_count INTEGER DEFAULT 0,
    active_chat_count INTEGER DEFAULT 0,
    user_written_message_count INTEGER DEFAULT 0,
    api_key_count INTEGER DEFAULT 0,
    used_api_key_count INTEGER DEFAULT 0
);

-- Index on batch_id for faster joins
CREATE INDEX IF NOT EXISTS idx_kpi_daily_figures_batch_id ON public.kpi_daily_figures(batch_id);

-- Index on date for faster date-based queries
CREATE INDEX IF NOT EXISTS idx_kpi_daily_figures_date ON public.kpi_daily_figures(date);

-- Active users table
CREATE TABLE IF NOT EXISTS public.kpi_active_users (
    id SERIAL PRIMARY KEY,
    kpi_daily_figures_id INTEGER NOT NULL REFERENCES public.kpi_daily_figures(id),
    user_id VARCHAR(255) NOT NULL,
    active_chat_count INTEGER DEFAULT 0,
    user_written_message_count INTEGER DEFAULT 0,
    used_api_key_count INTEGER DEFAULT 0
);

-- Index on kpi_daily_figures_id for faster joins
CREATE INDEX IF NOT EXISTS idx_kpi_active_users_kpi_daily_figures_id ON public.kpi_active_users(kpi_daily_figures_id);

-- Index on user_id for faster lookups
CREATE INDEX IF NOT EXISTS idx_kpi_active_users_user_id ON public.kpi_active_users(user_id);

-- Active API keys table
CREATE TABLE IF NOT EXISTS public.kpi_active_api_keys (
    id SERIAL PRIMARY KEY,
    kpi_daily_figures_id INTEGER NOT NULL REFERENCES public.kpi_daily_figures(id),
    api_key_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL
);

-- Index on kpi_daily_figures_id for faster joins
CREATE INDEX IF NOT EXISTS idx_kpi_active_api_keys_kpi_daily_figures_id ON public.kpi_active_api_keys(kpi_daily_figures_id);

-- Index on api_key_id for faster lookups
CREATE INDEX IF NOT EXISTS idx_kpi_active_api_keys_api_key_id ON public.kpi_active_api_keys(api_key_id);

-- Index on user_id for faster lookups
CREATE INDEX IF NOT EXISTS idx_kpi_active_api_keys_user_id ON public.kpi_active_api_keys(user_id);
"""


def get_connection(config: dict):
    """Create a database connection."""
    return psycopg2.connect(**config)


def create_tables():
    """Create all required tables and indexes."""
    print("Connecting to target database...")
    conn = None
    
    try:
        conn = get_connection(TARGET_DB_CONFIG)
        
        print("Creating tables and indexes...")
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLES_SQL)
        
        conn.commit()
        print("Database setup completed successfully!")
        return 0
        
    except Exception as e:
        print(f"Error during database setup: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return 1
        
    finally:
        if conn:
            conn.close()
