"""
ETL Module for KPI Data Extraction
Extracts usage statistics from OpenWebUI and stores them in the analytics database.
"""

import os
import sys
from datetime import date, timedelta
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import RealDictCursor

# Load environment variables
load_dotenv()

# Source database connection (OpenWebUI data)
SOURCE_DB_CONFIG = {
    "host": os.getenv("SOURCE_DB_HOST", "localhost"),
    "port": os.getenv("SOURCE_DB_PORT", "5432"),
    "database": os.getenv("SOURCE_DB_NAME", "dfr_openwebui_conf_stage"),
    "user": os.getenv("SOURCE_DB_USER"),
    "password": os.getenv("SOURCE_DB_PASSWORD"),
}

# Target database connection (Analytics/KPI data)
TARGET_DB_CONFIG = {
    "host": os.getenv("TARGET_DB_HOST", "localhost"),
    "port": os.getenv("TARGET_DB_PORT", "5432"),
    "database": os.getenv("TARGET_DB_NAME", "dfr_openwebui_analytics_stage"),
    "user": os.getenv("TARGET_DB_USER"),
    "password": os.getenv("TARGET_DB_PASSWORD"),
}

# Data retention configuration (days to keep detailed user/API key data)
# Set to 0 to disable automatic cleanup
DATA_RETENTION_DAYS = int(os.getenv("DATA_RETENTION_DAYS", "365"))


def get_connection(config: dict):
    """Create a database connection."""
    return psycopg2.connect(**config)


def start_batch_execution(conn) -> int:
    """Insert a new batch execution record and return its ID."""
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO public.kpi_batch_execution DEFAULT VALUES RETURNING id"
        )
        batch_id = cur.fetchone()[0]
        conn.commit()
        return batch_id


def end_batch_execution(conn, batch_id: int, exit_code: int):
    """Update batch execution with end time, duration, and exit code."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE public.kpi_batch_execution
            SET "end" = CURRENT_TIMESTAMP,
                duration = EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - start))::integer,
                exit_code = %s
            WHERE id = %s
            """,
            (exit_code, batch_id),
        )
        conn.commit()


def api_key_table_exists(conn) -> bool:
    """Check if the api_key table exists."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_name = 'api_key'
            )
            """
        )
        return cur.fetchone()[0]


def get_total_counts(conn) -> dict:
    """Get total counts for files, chats, users, and api_keys."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if api_key_table_exists(conn):
            cur.execute(
                """
                SELECT 
                    (SELECT COUNT(*) FROM public."file") AS file_count,
                    (SELECT COUNT(*) FROM public."chat") AS chat_count,
                    (SELECT COUNT(*) FROM public."user") AS user_count,
                    (SELECT COUNT(*) FROM public."api_key") AS api_key_count
                """
            )
        else:
            cur.execute(
                """
                SELECT 
                    (SELECT COUNT(*) FROM public."file") AS file_count,
                    (SELECT COUNT(*) FROM public."chat") AS chat_count,
                    (SELECT COUNT(*) FROM public."user") AS user_count,
                    (SELECT COUNT(api_key) FROM public."user" WHERE api_key IS NOT NULL) AS api_key_count
                """
            )
        return cur.fetchone()


def insert_daily_figures(conn, batch_id: int, target_date: date, stats: dict) -> int:
    """Insert daily figures and return the generated ID."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.kpi_daily_figures (
                batch_id, date, file_count, chat_count, user_count, 
                active_user_count, active_chat_count, user_written_message_count,
                api_key_count, used_api_key_count
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                batch_id,
                target_date,
                stats["file_count"],
                stats["chat_count"],
                stats["user_count"],
                stats["active_user_count"],
                stats["active_chat_count"],
                stats["user_written_message_count"],
                stats["api_key_count"],
                stats["used_api_key_count"],
            ),
        )
        daily_figures_id = cur.fetchone()[0]
        conn.commit()
        return daily_figures_id


def get_active_user_count(conn, date_from: date, date_to: date) -> int:
    """Get count of active users based on last_active_at in the user table."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM public."user"
            WHERE last_active_at >= EXTRACT(EPOCH FROM %s::date)
              AND last_active_at < EXTRACT(EPOCH FROM %s::date)
            """,
            (date_from, date_to),
        )
        return cur.fetchone()[0]


def get_active_users_data(conn, date_from: date, date_to: date) -> list:
    """Get per-user statistics for active users in the date range."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT 
                user_id,
                COUNT(chat) AS active_chat_count,
                SUM(
                    (SELECT COUNT(*) 
                     FROM json_array_elements(chat->'messages') AS msg 
                     WHERE (msg->>'timestamp')::bigint >= EXTRACT(EPOCH FROM %s::date)
                       AND (msg->>'timestamp')::bigint < EXTRACT(EPOCH FROM %s::date)
                       AND (msg->>'role') = 'user'
                    )
                ) AS user_written_message_count
            FROM public.chat
            WHERE updated_at >= EXTRACT(EPOCH FROM %s::date)
              AND updated_at < EXTRACT(EPOCH FROM %s::date)
            GROUP BY user_id
            """,
            (date_from, date_to, date_from, date_to),
        )
        return cur.fetchall()


def get_user_api_key_counts(conn, date_from: date, date_to: date) -> dict:
    """Get used API key counts per user."""
    if not api_key_table_exists(conn):
        return {}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT user_id, COUNT(*) AS used_api_key_count
            FROM public."api_key"
            WHERE last_used_at >= EXTRACT(EPOCH FROM %s::date)
              AND last_used_at < EXTRACT(EPOCH FROM %s::date)
            GROUP BY user_id
            """,
            (date_from, date_to),
        )
        return {row["user_id"]: row["used_api_key_count"] for row in cur.fetchall()}


def insert_active_users(conn, daily_figures_id: int, users_data: list, api_key_counts: dict):
    """Insert active users data."""
    with conn.cursor() as cur:
        for user in users_data:
            cur.execute(
                """
                INSERT INTO public.kpi_active_users (
                    kpi_daily_figures_id, user_id, active_chat_count, 
                    user_written_message_count, used_api_key_count
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    daily_figures_id,
                    user["user_id"],
                    user["active_chat_count"],
                    user["user_written_message_count"] or 0,
                    api_key_counts.get(user["user_id"], 0),
                ),
            )
        conn.commit()


def get_active_api_keys_data(conn, date_from: date, date_to: date) -> list:
    """Get active API keys in the date range."""
    if not api_key_table_exists(conn):
        return []
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT id AS api_key_id, user_id
            FROM public."api_key"
            WHERE last_used_at >= EXTRACT(EPOCH FROM %s::date)
              AND last_used_at < EXTRACT(EPOCH FROM %s::date)
            """,
            (date_from, date_to),
        )
        return cur.fetchall()


def insert_active_api_keys(conn, daily_figures_id: int, api_keys_data: list):
    """Insert active API keys data."""
    with conn.cursor() as cur:
        for api_key in api_keys_data:
            cur.execute(
                """
                INSERT INTO public.kpi_active_api_keys (
                    kpi_daily_figures_id, api_key_id, user_id
                )
                VALUES (%s, %s, %s)
                """,
                (daily_figures_id, api_key["api_key_id"], api_key["user_id"]),
            )
        conn.commit()


def cleanup_old_data(conn, retention_days: int) -> tuple[int, int]:
    """
    Delete old records from kpi_active_users and kpi_active_api_keys tables.
    
    Records are deleted based on the date in the linked kpi_daily_figures table.
    The kpi_daily_figures table itself is NOT deleted to preserve aggregated statistics.
    
    Args:
        conn: Database connection to the target database
        retention_days: Number of days to keep data. Records older than this will be deleted.
                       Set to 0 to disable cleanup.
    
    Returns:
        Tuple of (deleted_users_count, deleted_api_keys_count)
    """
    if retention_days <= 0:
        return (0, 0)
    
    cutoff_date = date.today() - timedelta(days=retention_days)
    
    deleted_users = 0
    deleted_api_keys = 0
    
    with conn.cursor() as cur:
        # Delete old active users records
        cur.execute(
            """
            DELETE FROM public.kpi_active_users
            WHERE kpi_daily_figures_id IN (
                SELECT id FROM public.kpi_daily_figures
                WHERE date < %s
            )
            """,
            (cutoff_date,),
        )
        deleted_users = cur.rowcount
        
        # Delete old active API keys records
        cur.execute(
            """
            DELETE FROM public.kpi_active_api_keys
            WHERE kpi_daily_figures_id IN (
                SELECT id FROM public.kpi_daily_figures
                WHERE date < %s
            )
            """,
            (cutoff_date,),
        )
        deleted_api_keys = cur.rowcount
        
    conn.commit()
    
    return (deleted_users, deleted_api_keys)


def run_etl(target_date: date = None):
    """Main ETL process."""
    # Default to yesterday if no date provided
    if target_date is None:
        target_date = date.today() - timedelta(days=1)
    
    date_from = target_date
    date_to = target_date + timedelta(days=1)
    
    print(f"Starting KPI extraction for date: {target_date}")
    
    source_conn = None
    target_conn = None
    batch_id = None
    exit_code = 1  # Default to error
    
    try:
        # Connect to databases
        print("Connecting to source database...")
        source_conn = get_connection(SOURCE_DB_CONFIG)
        
        print("Connecting to target database...")
        target_conn = get_connection(TARGET_DB_CONFIG)
        
        # Start batch execution
        batch_id = start_batch_execution(target_conn)
        print(f"Started batch execution with ID: {batch_id}")
        
        # Get total counts from source
        print("Extracting total counts...")
        total_counts = get_total_counts(source_conn)
        
        # Get active users data first (to aggregate stats)
        print("Extracting active users data...")
        active_users = get_active_users_data(source_conn, date_from, date_to)
        api_key_counts = get_user_api_key_counts(source_conn, date_from, date_to)
        
        # Get active API keys data
        print("Extracting active API keys data...")
        active_api_keys = get_active_api_keys_data(source_conn, date_from, date_to)
        
        # Get active user count from user table
        print("Extracting active user count...")
        active_user_count = get_active_user_count(source_conn, date_from, date_to)
        
        # Aggregate stats from active users and api keys data
        active_chat_count = sum(user["active_chat_count"] or 0 for user in active_users)
        user_written_message_count = sum(user["user_written_message_count"] or 0 for user in active_users)
        used_api_key_count = len(active_api_keys)
        
        # Combine stats
        combined_stats = {
            "file_count": total_counts["file_count"],
            "chat_count": total_counts["chat_count"],
            "user_count": total_counts["user_count"],
            "api_key_count": total_counts["api_key_count"],
            "active_user_count": active_user_count,
            "active_chat_count": active_chat_count,
            "user_written_message_count": user_written_message_count,
            "used_api_key_count": used_api_key_count,
        }
        
        # Insert daily figures
        print("Inserting daily figures...")
        daily_figures_id = insert_daily_figures(
            target_conn, batch_id, target_date, combined_stats
        )
        print(f"Created daily_figures record with ID: {daily_figures_id}")
        
        # Insert active users
        print(f"Inserting {len(active_users)} active user records...")
        insert_active_users(target_conn, daily_figures_id, active_users, api_key_counts)
        
        # Insert active API keys
        print(f"Inserting {len(active_api_keys)} active API key records...")
        insert_active_api_keys(target_conn, daily_figures_id, active_api_keys)
        
        # Cleanup old data based on retention policy
        if DATA_RETENTION_DAYS > 0:
            print(f"Cleaning up data older than {DATA_RETENTION_DAYS} days...")
            deleted_users, deleted_api_keys = cleanup_old_data(target_conn, DATA_RETENTION_DAYS)
            print(f"Cleaned up {deleted_users} user records and {deleted_api_keys} API key records")
        
        exit_code = 0  # Success
        print("ETL process completed successfully!")
        
    except Exception as e:
        print(f"Error during ETL process: {e}", file=sys.stderr)
        raise
        
    finally:
        # Update batch execution with end time and exit code
        if target_conn and batch_id:
            end_batch_execution(target_conn, batch_id, exit_code)
            print(f"Batch execution {batch_id} finished with exit code: {exit_code}")
        
        # Close connections
        if source_conn:
            source_conn.close()
        if target_conn:
            target_conn.close()
    
    return exit_code
