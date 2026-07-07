"""
Unit tests for create_db module.
Tests database setup functionality with mocked connections.
"""

import pytest
from unittest.mock import MagicMock, patch, call
import psycopg2

# Import the module under test
import create_db


class TestGetConnection:
    """Tests for get_connection function."""

    @patch("create_db.psycopg2.connect")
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
        
        result = create_db.get_connection(config)
        
        mock_connect.assert_called_once_with(**config)
        assert result == mock_conn

    @patch("create_db.psycopg2.connect")
    def test_get_connection_failure(self, mock_connect):
        """Test database connection failure."""
        mock_connect.side_effect = psycopg2.OperationalError("Connection failed")
        
        config = {"host": "invalid", "port": "5432", "database": "testdb"}
        
        with pytest.raises(psycopg2.OperationalError):
            create_db.get_connection(config)


class TestCreateTables:
    """Tests for create_tables function."""

    @patch("create_db.get_connection")
    def test_create_tables_success(self, mock_get_connection):
        """Test successful table creation."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_get_connection.return_value = mock_conn
        
        result = create_db.create_tables()
        
        assert result == 0
        mock_cursor.execute.assert_called_once_with(create_db.CREATE_TABLES_SQL)
        mock_conn.commit.assert_called_once()
        mock_conn.close.assert_called_once()

    @patch("create_db.get_connection")
    def test_create_tables_connection_error(self, mock_get_connection):
        """Test table creation with connection error."""
        mock_get_connection.side_effect = psycopg2.OperationalError("Connection failed")
        
        result = create_db.create_tables()
        
        assert result == 1

    @patch("create_db.get_connection")
    def test_create_tables_execution_error(self, mock_get_connection):
        """Test table creation with SQL execution error."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = psycopg2.Error("SQL error")
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_get_connection.return_value = mock_conn
        
        result = create_db.create_tables()
        
        assert result == 1
        mock_conn.rollback.assert_called_once()
        mock_conn.close.assert_called_once()

    @patch("create_db.get_connection")
    def test_create_tables_closes_connection_on_error(self, mock_get_connection):
        """Test that connection is always closed even on error."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Unexpected error")
        mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
        mock_get_connection.return_value = mock_conn
        
        result = create_db.create_tables()
        
        assert result == 1
        mock_conn.close.assert_called_once()


class TestCreateTablesSQLStructure:
    """Tests to verify the SQL structure is correct."""

    def test_sql_contains_batch_execution_table(self):
        """Test that SQL contains batch execution table definition."""
        assert "CREATE TABLE IF NOT EXISTS public.kpi_batch_execution" in create_db.CREATE_TABLES_SQL

    def test_sql_contains_daily_figures_table(self):
        """Test that SQL contains daily figures table definition."""
        assert "CREATE TABLE IF NOT EXISTS public.kpi_daily_figures" in create_db.CREATE_TABLES_SQL

    def test_sql_contains_active_users_table(self):
        """Test that SQL contains active users table definition."""
        assert "CREATE TABLE IF NOT EXISTS public.kpi_active_users" in create_db.CREATE_TABLES_SQL

    def test_sql_contains_active_api_keys_table(self):
        """Test that SQL contains active API keys table definition."""
        assert "CREATE TABLE IF NOT EXISTS public.kpi_active_api_keys" in create_db.CREATE_TABLES_SQL

    def test_sql_contains_required_indexes(self):
        """Test that SQL contains all required indexes."""
        required_indexes = [
            "idx_kpi_daily_figures_batch_id",
            "idx_kpi_daily_figures_date",
            "idx_kpi_active_users_kpi_daily_figures_id",
            "idx_kpi_active_users_user_id",
            "idx_kpi_active_api_keys_kpi_daily_figures_id",
            "idx_kpi_active_api_keys_api_key_id",
            "idx_kpi_active_api_keys_user_id",
        ]
        for index in required_indexes:
            assert index in create_db.CREATE_TABLES_SQL, f"Missing index: {index}"

    def test_sql_contains_foreign_key_constraints(self):
        """Test that SQL contains proper foreign key constraints."""
        assert "REFERENCES public.kpi_batch_execution(id)" in create_db.CREATE_TABLES_SQL
        assert "REFERENCES public.kpi_daily_figures(id)" in create_db.CREATE_TABLES_SQL
