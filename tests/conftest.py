"""
Pytest configuration and shared fixtures for tests.
"""

import pytest
from unittest.mock import MagicMock
from datetime import date


@pytest.fixture
def mock_db_connection():
    """Create a mock database connection."""
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value.__enter__ = MagicMock(return_value=cursor)
    conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    return conn, cursor


@pytest.fixture
def sample_total_counts():
    """Sample total counts data."""
    return {
        "file_count": 100,
        "chat_count": 200,
        "user_count": 50,
        "api_key_count": 25,
    }


@pytest.fixture
def sample_active_users():
    """Sample active users data."""
    return [
        {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": 10},
        {"user_id": "user2", "active_chat_count": 3, "user_written_message_count": 7},
        {"user_id": "user3", "active_chat_count": 8, "user_written_message_count": 15},
    ]


@pytest.fixture
def sample_api_keys():
    """Sample API keys data."""
    return [
        {"api_key_id": "key1", "user_id": "user1"},
        {"api_key_id": "key2", "user_id": "user2"},
        {"api_key_id": "key3", "user_id": "user1"},
    ]


@pytest.fixture
def sample_api_key_counts():
    """Sample API key counts per user."""
    return {"user1": 2, "user2": 1}


@pytest.fixture
def sample_date():
    """Sample date for testing."""
    return date(2024, 6, 15)


@pytest.fixture
def sample_combined_stats(sample_total_counts):
    """Sample combined stats for daily figures."""
    return {
        **sample_total_counts,
        "active_user_count": 3,
        "active_chat_count": 16,
        "user_written_message_count": 32,
        "used_api_key_count": 3,
    }


@pytest.fixture
def mock_source_db_config():
    """Mock source database configuration."""
    return {
        "host": "source-host",
        "port": "5432",
        "database": "source_db",
        "user": "source_user",
        "password": "source_pass",
    }


@pytest.fixture
def mock_target_db_config():
    """Mock target database configuration."""
    return {
        "host": "target-host",
        "port": "5432",
        "database": "target_db",
        "user": "target_user",
        "password": "target_pass",
    }
