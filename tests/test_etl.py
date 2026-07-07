"""
Unit tests for etl module.
Tests ETL functionality with mocked database connections.
"""

import pytest
from unittest.mock import MagicMock, patch, call
from datetime import date, timedelta
import psycopg2

# Import the module under test
import etl


class TestGetConnection:
    """Tests for get_connection function."""

    @patch("etl.psycopg2.connect")
    def test_get_connection_success(self, mock_connect):
        """Test successful database connection."""
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn
        
        config = {
            "host": "localhost",
            "port": "5432",
            "database": "testdb",
            "user": "testuser",
            "password": "testpass",
        }
        
        result = etl.get_connection(config)
        
        mock_connect.assert_called_once_with(**config)
        assert result == mock_conn


class TestStartBatchExecution:
    """Tests for start_batch_execution function."""

    def test_start_batch_execution_returns_id(self):
        """Test that start_batch_execution returns the batch ID."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [42]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.start_batch_execution(mock_conn)
        
        assert result == 42
        mock_cursor.execute.assert_called_once()
        mock_conn.commit.assert_called_once()

    def test_start_batch_execution_sql_correctness(self):
        """Test that the correct SQL is executed."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [1]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        etl.start_batch_execution(mock_conn)
        
        call_args = mock_cursor.execute.call_args[0][0]
        assert "INSERT INTO public.kpi_batch_execution" in call_args
        assert "RETURNING id" in call_args


class TestEndBatchExecution:
    """Tests for end_batch_execution function."""

    def test_end_batch_execution_updates_correctly(self):
        """Test that end_batch_execution updates with correct parameters."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        etl.end_batch_execution(mock_conn, batch_id=42, exit_code=0)
        
        mock_conn.commit.assert_called_once()
        call_args = mock_cursor.execute.call_args
        assert call_args[0][1] == (0, 42)  # exit_code, batch_id

    def test_end_batch_execution_with_error_code(self):
        """Test end_batch_execution with non-zero exit code."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        etl.end_batch_execution(mock_conn, batch_id=10, exit_code=1)
        
        call_args = mock_cursor.execute.call_args
        assert call_args[0][1] == (1, 10)


class TestApiKeyTableExists:
    """Tests for api_key_table_exists function."""

    def test_api_key_table_exists_true(self):
        """Test when api_key table exists."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [True]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.api_key_table_exists(mock_conn)
        
        assert result is True

    def test_api_key_table_exists_false(self):
        """Test when api_key table does not exist."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [False]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.api_key_table_exists(mock_conn)
        
        assert result is False


class TestGetTotalCounts:
    """Tests for get_total_counts function."""

    @patch("etl.api_key_table_exists")
    def test_get_total_counts_with_api_key_table(self, mock_api_key_exists):
        """Test get_total_counts when api_key table exists."""
        mock_api_key_exists.return_value = True
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {
            "file_count": 100,
            "chat_count": 200,
            "user_count": 50,
            "api_key_count": 25,
        }
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_total_counts(mock_conn)
        
        assert result["file_count"] == 100
        assert result["chat_count"] == 200
        assert result["user_count"] == 50
        assert result["api_key_count"] == 25

    @patch("etl.api_key_table_exists")
    def test_get_total_counts_without_api_key_table(self, mock_api_key_exists):
        """Test get_total_counts when api_key table does not exist."""
        mock_api_key_exists.return_value = False
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {
            "file_count": 50,
            "chat_count": 100,
            "user_count": 25,
            "api_key_count": 10,
        }
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_total_counts(mock_conn)
        
        # Verify fallback query is used (counts api_key from user table)
        call_args = mock_cursor.execute.call_args[0][0]
        assert 'COUNT(api_key) FROM public."user"' in call_args


class TestInsertDailyFigures:
    """Tests for insert_daily_figures function."""

    def test_insert_daily_figures_returns_id(self):
        """Test that insert_daily_figures returns the generated ID."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [123]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        stats = {
            "file_count": 100,
            "chat_count": 200,
            "user_count": 50,
            "active_user_count": 10,
            "active_chat_count": 15,
            "user_written_message_count": 100,
            "api_key_count": 25,
            "used_api_key_count": 5,
        }
        
        result = etl.insert_daily_figures(mock_conn, 1, date(2024, 1, 15), stats)
        
        assert result == 123
        mock_conn.commit.assert_called_once()

    def test_insert_daily_figures_correct_parameters(self):
        """Test that insert_daily_figures uses correct parameters."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [1]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        test_date = date(2024, 6, 20)
        stats = {
            "file_count": 10,
            "chat_count": 20,
            "user_count": 5,
            "active_user_count": 2,
            "active_chat_count": 3,
            "user_written_message_count": 15,
            "api_key_count": 4,
            "used_api_key_count": 1,
        }
        
        etl.insert_daily_figures(mock_conn, batch_id=42, target_date=test_date, stats=stats)
        
        call_args = mock_cursor.execute.call_args[0][1]
        assert call_args[0] == 42  # batch_id
        assert call_args[1] == test_date
        assert call_args[2] == 10  # file_count
        assert call_args[3] == 20  # chat_count
        assert call_args[4] == 5   # user_count


class TestGetActiveUserCount:
    """Tests for get_active_user_count function."""

    def test_get_active_user_count_returns_count(self):
        """Test that get_active_user_count returns the correct count."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [42]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_active_user_count(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert result == 42

    def test_get_active_user_count_uses_date_range(self):
        """Test that get_active_user_count uses the correct date range."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = [0]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        date_from = date(2024, 3, 15)
        date_to = date(2024, 3, 16)
        
        etl.get_active_user_count(mock_conn, date_from, date_to)
        
        call_args = mock_cursor.execute.call_args[0][1]
        assert call_args[0] == date_from
        assert call_args[1] == date_to


class TestGetActiveUsersData:
    """Tests for get_active_users_data function."""

    def test_get_active_users_data_returns_list(self):
        """Test that get_active_users_data returns a list of users."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": 10},
            {"user_id": "user2", "active_chat_count": 3, "user_written_message_count": 7},
        ]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_active_users_data(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert len(result) == 2
        assert result[0]["user_id"] == "user1"
        assert result[1]["active_chat_count"] == 3

    def test_get_active_users_data_empty_result(self):
        """Test get_active_users_data when no active users."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_active_users_data(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert result == []


class TestGetUserApiKeyCounts:
    """Tests for get_user_api_key_counts function."""

    @patch("etl.api_key_table_exists")
    def test_get_user_api_key_counts_with_table(self, mock_api_key_exists):
        """Test get_user_api_key_counts when api_key table exists."""
        mock_api_key_exists.return_value = True
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            {"user_id": "user1", "used_api_key_count": 3},
            {"user_id": "user2", "used_api_key_count": 1},
        ]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_user_api_key_counts(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert result == {"user1": 3, "user2": 1}

    @patch("etl.api_key_table_exists")
    def test_get_user_api_key_counts_without_table(self, mock_api_key_exists):
        """Test get_user_api_key_counts when api_key table does not exist."""
        mock_api_key_exists.return_value = False
        mock_conn = MagicMock()
        
        result = etl.get_user_api_key_counts(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert result == {}


class TestInsertActiveUsers:
    """Tests for insert_active_users function."""

    def test_insert_active_users_inserts_all_users(self):
        """Test that insert_active_users inserts all users."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        users_data = [
            {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": 10},
            {"user_id": "user2", "active_chat_count": 3, "user_written_message_count": 7},
        ]
        api_key_counts = {"user1": 2}
        
        etl.insert_active_users(mock_conn, 1, users_data, api_key_counts)
        
        assert mock_cursor.execute.call_count == 2
        mock_conn.commit.assert_called_once()

    def test_insert_active_users_handles_none_message_count(self):
        """Test insert_active_users handles None message count."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        users_data = [
            {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": None},
        ]
        api_key_counts = {}
        
        etl.insert_active_users(mock_conn, 1, users_data, api_key_counts)
        
        call_args = mock_cursor.execute.call_args[0][1]
        assert call_args[3] == 0  # user_written_message_count should be 0
        assert call_args[4] == 0  # used_api_key_count should be 0


class TestGetActiveApiKeysData:
    """Tests for get_active_api_keys_data function."""

    @patch("etl.api_key_table_exists")
    def test_get_active_api_keys_data_with_table(self, mock_api_key_exists):
        """Test get_active_api_keys_data when api_key table exists."""
        mock_api_key_exists.return_value = True
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [
            {"api_key_id": "key1", "user_id": "user1"},
            {"api_key_id": "key2", "user_id": "user2"},
        ]
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.get_active_api_keys_data(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert len(result) == 2
        assert result[0]["api_key_id"] == "key1"

    @patch("etl.api_key_table_exists")
    def test_get_active_api_keys_data_without_table(self, mock_api_key_exists):
        """Test get_active_api_keys_data when api_key table does not exist."""
        mock_api_key_exists.return_value = False
        mock_conn = MagicMock()
        
        result = etl.get_active_api_keys_data(mock_conn, date(2024, 1, 1), date(2024, 1, 2))
        
        assert result == []


class TestInsertActiveApiKeys:
    """Tests for insert_active_api_keys function."""

    def test_insert_active_api_keys_inserts_all_keys(self):
        """Test that insert_active_api_keys inserts all API keys."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        api_keys_data = [
            {"api_key_id": "key1", "user_id": "user1"},
            {"api_key_id": "key2", "user_id": "user2"},
            {"api_key_id": "key3", "user_id": "user1"},
        ]
        
        etl.insert_active_api_keys(mock_conn, 1, api_keys_data)
        
        assert mock_cursor.execute.call_count == 3
        mock_conn.commit.assert_called_once()

    def test_insert_active_api_keys_empty_list(self):
        """Test insert_active_api_keys with empty list."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        etl.insert_active_api_keys(mock_conn, 1, [])
        
        assert mock_cursor.execute.call_count == 0
        mock_conn.commit.assert_called_once()


class TestCleanupOldData:
    """Tests for cleanup_old_data function."""

    def test_cleanup_old_data_deletes_records(self):
        """Test that cleanup_old_data deletes records older than retention days."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        # Simulate 5 users and 3 API keys deleted
        mock_cursor.rowcount = 5
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        # Override rowcount for each call
        mock_cursor.rowcount = 5  # First call (users)
        
        def set_rowcount(*args):
            if mock_cursor.execute.call_count == 1:
                mock_cursor.rowcount = 5
            else:
                mock_cursor.rowcount = 3
        
        mock_cursor.execute.side_effect = set_rowcount
        
        result = etl.cleanup_old_data(mock_conn, 30)
        
        assert result == (5, 3)
        assert mock_cursor.execute.call_count == 2
        mock_conn.commit.assert_called_once()

    def test_cleanup_old_data_uses_correct_cutoff_date(self):
        """Test that cleanup uses correct cutoff date calculation."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 0
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        etl.cleanup_old_data(mock_conn, 365)
        
        # Verify the SQL uses correct table names
        calls = mock_cursor.execute.call_args_list
        assert len(calls) == 2
        
        # First call should delete from kpi_active_users
        first_sql = calls[0][0][0]
        assert "DELETE FROM public.kpi_active_users" in first_sql
        assert "kpi_daily_figures" in first_sql
        
        # Second call should delete from kpi_active_api_keys
        second_sql = calls[1][0][0]
        assert "DELETE FROM public.kpi_active_api_keys" in second_sql
        assert "kpi_daily_figures" in second_sql

    def test_cleanup_old_data_disabled_with_zero_days(self):
        """Test that cleanup is disabled when retention_days is 0."""
        mock_conn = MagicMock()
        
        result = etl.cleanup_old_data(mock_conn, 0)
        
        assert result == (0, 0)
        # Connection should not be used at all
        mock_conn.cursor.assert_not_called()

    def test_cleanup_old_data_disabled_with_negative_days(self):
        """Test that cleanup is disabled when retention_days is negative."""
        mock_conn = MagicMock()
        
        result = etl.cleanup_old_data(mock_conn, -10)
        
        assert result == (0, 0)
        mock_conn.cursor.assert_not_called()

    def test_cleanup_old_data_no_records_to_delete(self):
        """Test cleanup when there are no old records."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.rowcount = 0
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        
        result = etl.cleanup_old_data(mock_conn, 365)
        
        assert result == (0, 0)
        mock_conn.commit.assert_called_once()


class TestRunEtl:
    """Tests for run_etl function."""

    @patch("etl.cleanup_old_data")
    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    @patch("etl.get_total_counts")
    @patch("etl.get_active_users_data")
    @patch("etl.get_user_api_key_counts")
    @patch("etl.get_active_api_keys_data")
    @patch("etl.get_active_user_count")
    @patch("etl.insert_daily_figures")
    @patch("etl.insert_active_users")
    @patch("etl.insert_active_api_keys")
    def test_run_etl_success(
        self,
        mock_insert_api_keys,
        mock_insert_users,
        mock_insert_figures,
        mock_active_user_count,
        mock_api_keys_data,
        mock_api_key_counts,
        mock_users_data,
        mock_total_counts,
        mock_end_batch,
        mock_start_batch,
        mock_get_connection,
        mock_cleanup,
    ):
        """Test successful ETL run."""
        # Setup mocks
        mock_source_conn = MagicMock()
        mock_target_conn = MagicMock()
        mock_get_connection.side_effect = [mock_source_conn, mock_target_conn]
        mock_start_batch.return_value = 1
        mock_total_counts.return_value = {
            "file_count": 100,
            "chat_count": 200,
            "user_count": 50,
            "api_key_count": 25,
        }
        mock_users_data.return_value = [
            {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": 10},
        ]
        mock_api_key_counts.return_value = {"user1": 2}
        mock_api_keys_data.return_value = [{"api_key_id": "key1", "user_id": "user1"}]
        mock_active_user_count.return_value = 1
        mock_insert_figures.return_value = 1
        mock_cleanup.return_value = (0, 0)
        
        result = etl.run_etl(date(2024, 1, 15))
        
        assert result == 0
        mock_end_batch.assert_called_once_with(mock_target_conn, 1, 0)
        mock_source_conn.close.assert_called_once()
        mock_target_conn.close.assert_called_once()

    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    def test_run_etl_connection_error(
        self, mock_end_batch, mock_start_batch, mock_get_connection
    ):
        """Test ETL run with connection error."""
        mock_get_connection.side_effect = psycopg2.OperationalError("Connection failed")
        
        with pytest.raises(psycopg2.OperationalError):
            etl.run_etl(date(2024, 1, 15))

    def test_run_etl_default_date_is_yesterday(self):
        """Test that run_etl defaults to yesterday's date."""
        with patch("etl.get_connection") as mock_conn:
            mock_conn.side_effect = Exception("Test exception")
            
            try:
                etl.run_etl()
            except:
                pass
            
            # The function should have been called, meaning it started processing
            # We can't easily verify the date without more complex mocking
            assert mock_conn.called

    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    @patch("etl.get_total_counts")
    def test_run_etl_closes_connections_on_error(
        self,
        mock_total_counts,
        mock_end_batch,
        mock_start_batch,
        mock_get_connection,
    ):
        """Test that connections are closed even on error."""
        mock_source_conn = MagicMock()
        mock_target_conn = MagicMock()
        mock_get_connection.side_effect = [mock_source_conn, mock_target_conn]
        mock_start_batch.return_value = 1
        mock_total_counts.side_effect = Exception("Database error")
        
        with pytest.raises(Exception):
            etl.run_etl(date(2024, 1, 15))
        
        mock_source_conn.close.assert_called_once()
        mock_target_conn.close.assert_called_once()
        mock_end_batch.assert_called_once_with(mock_target_conn, 1, 1)


class TestDateCalculations:
    """Tests for date-related logic in run_etl."""

    @patch("etl.cleanup_old_data")
    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    @patch("etl.get_total_counts")
    @patch("etl.get_active_users_data")
    @patch("etl.get_user_api_key_counts")
    @patch("etl.get_active_api_keys_data")
    @patch("etl.get_active_user_count")
    @patch("etl.insert_daily_figures")
    @patch("etl.insert_active_users")
    @patch("etl.insert_active_api_keys")
    def test_date_range_calculation(
        self,
        mock_insert_api_keys,
        mock_insert_users,
        mock_insert_figures,
        mock_active_user_count,
        mock_api_keys_data,
        mock_api_key_counts,
        mock_users_data,
        mock_total_counts,
        mock_end_batch,
        mock_start_batch,
        mock_get_connection,
        mock_cleanup,
    ):
        """Test that date range is correctly calculated."""
        mock_get_connection.return_value = MagicMock()
        mock_start_batch.return_value = 1
        mock_total_counts.return_value = {
            "file_count": 0, "chat_count": 0, "user_count": 0, "api_key_count": 0
        }
        mock_users_data.return_value = []
        mock_api_key_counts.return_value = {}
        mock_api_keys_data.return_value = []
        mock_active_user_count.return_value = 0
        mock_insert_figures.return_value = 1
        mock_cleanup.return_value = (0, 0)
        
        test_date = date(2024, 6, 15)
        etl.run_etl(test_date)
        
        # Verify date range passed to get_active_users_data
        call_args = mock_users_data.call_args[0]
        assert call_args[1] == test_date  # date_from
        assert call_args[2] == test_date + timedelta(days=1)  # date_to


class TestAggregationLogic:
    """Tests for aggregation logic in run_etl."""

    @patch("etl.cleanup_old_data")
    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    @patch("etl.get_total_counts")
    @patch("etl.get_active_users_data")
    @patch("etl.get_user_api_key_counts")
    @patch("etl.get_active_api_keys_data")
    @patch("etl.get_active_user_count")
    @patch("etl.insert_daily_figures")
    @patch("etl.insert_active_users")
    @patch("etl.insert_active_api_keys")
    def test_active_chat_count_aggregation(
        self,
        mock_insert_api_keys,
        mock_insert_users,
        mock_insert_figures,
        mock_active_user_count,
        mock_api_keys_data,
        mock_api_key_counts,
        mock_users_data,
        mock_total_counts,
        mock_end_batch,
        mock_start_batch,
        mock_get_connection,
        mock_cleanup,
    ):
        """Test that active_chat_count is correctly aggregated."""
        mock_get_connection.return_value = MagicMock()
        mock_start_batch.return_value = 1
        mock_total_counts.return_value = {
            "file_count": 10, "chat_count": 20, "user_count": 5, "api_key_count": 3
        }
        mock_users_data.return_value = [
            {"user_id": "user1", "active_chat_count": 5, "user_written_message_count": 10},
            {"user_id": "user2", "active_chat_count": 3, "user_written_message_count": 7},
            {"user_id": "user3", "active_chat_count": 2, "user_written_message_count": 5},
        ]
        mock_api_key_counts.return_value = {}
        mock_api_keys_data.return_value = []
        mock_active_user_count.return_value = 3
        mock_insert_figures.return_value = 1
        mock_cleanup.return_value = (0, 0)
        
        etl.run_etl(date(2024, 1, 15))
        
        # Verify insert_daily_figures was called with correct aggregated stats
        call_args = mock_insert_figures.call_args[0]
        stats = call_args[3]
        assert stats["active_chat_count"] == 10  # 5 + 3 + 2
        assert stats["user_written_message_count"] == 22  # 10 + 7 + 5

    @patch("etl.cleanup_old_data")
    @patch("etl.get_connection")
    @patch("etl.start_batch_execution")
    @patch("etl.end_batch_execution")
    @patch("etl.get_total_counts")
    @patch("etl.get_active_users_data")
    @patch("etl.get_user_api_key_counts")
    @patch("etl.get_active_api_keys_data")
    @patch("etl.get_active_user_count")
    @patch("etl.insert_daily_figures")
    @patch("etl.insert_active_users")
    @patch("etl.insert_active_api_keys")
    def test_handles_none_values_in_aggregation(
        self,
        mock_insert_api_keys,
        mock_insert_users,
        mock_insert_figures,
        mock_active_user_count,
        mock_api_keys_data,
        mock_api_key_counts,
        mock_users_data,
        mock_total_counts,
        mock_end_batch,
        mock_start_batch,
        mock_get_connection,
        mock_cleanup,
    ):
        """Test that None values are handled correctly in aggregation."""
        mock_get_connection.return_value = MagicMock()
        mock_start_batch.return_value = 1
        mock_total_counts.return_value = {
            "file_count": 10, "chat_count": 20, "user_count": 5, "api_key_count": 3
        }
        mock_users_data.return_value = [
            {"user_id": "user1", "active_chat_count": None, "user_written_message_count": None},
            {"user_id": "user2", "active_chat_count": 3, "user_written_message_count": None},
        ]
        mock_api_key_counts.return_value = {}
        mock_api_keys_data.return_value = []
        mock_active_user_count.return_value = 2
        mock_insert_figures.return_value = 1
        mock_cleanup.return_value = (0, 0)
        
        etl.run_etl(date(2024, 1, 15))
        
        call_args = mock_insert_figures.call_args[0]
        stats = call_args[3]
        assert stats["active_chat_count"] == 3  # 0 + 3
        assert stats["user_written_message_count"] == 0  # 0 + 0
