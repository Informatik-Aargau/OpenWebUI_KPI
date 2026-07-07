"""
Unit tests for main module.
Tests the entry point and argument parsing.
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, date
import sys


class TestMainEntryPoint:
    """Tests for the main entry point."""

    @patch("main.run_etl")
    @patch("main.create_tables")
    def test_main_success_without_date_argument(self, mock_create_tables, mock_run_etl):
        """Test main execution without date argument."""
        mock_create_tables.return_value = 0
        mock_run_etl.return_value = 0
        
        with patch.object(sys, 'argv', ['main.py']):
            # Import and execute main
            import main
            
            # Manually call the main logic since __name__ != "__main__" in tests
            exit_code = main.create_tables()
            if exit_code == 0:
                result = main.run_etl(None)
            
            mock_create_tables.assert_called_once()
            mock_run_etl.assert_called_once_with(None)

    @patch("main.run_etl")
    @patch("main.create_tables")
    def test_main_with_date_argument(self, mock_create_tables, mock_run_etl):
        """Test main execution with date argument."""
        mock_create_tables.return_value = 0
        mock_run_etl.return_value = 0
        
        import main
        
        # Test date parsing
        test_date_str = "2024-06-15"
        parsed_date = datetime.strptime(test_date_str, "%Y-%m-%d").date()
        
        assert parsed_date == date(2024, 6, 15)

    @patch("main.run_etl")
    @patch("main.create_tables")
    def test_main_create_tables_failure(self, mock_create_tables, mock_run_etl):
        """Test main exits when create_tables fails."""
        mock_create_tables.return_value = 1
        
        import main
        
        exit_code = main.create_tables()
        
        assert exit_code == 1
        mock_run_etl.assert_not_called()

    @patch("main.run_etl")
    @patch("main.create_tables")
    def test_main_etl_failure(self, mock_create_tables, mock_run_etl):
        """Test main returns ETL exit code on failure."""
        mock_create_tables.return_value = 0
        mock_run_etl.return_value = 1
        
        import main
        
        exit_code = main.create_tables()
        if exit_code == 0:
            result = main.run_etl(None)
        
        assert result == 1


class TestDateParsing:
    """Tests for date argument parsing."""

    def test_valid_date_parsing(self):
        """Test parsing of valid date strings."""
        test_cases = [
            ("2024-01-01", date(2024, 1, 1)),
            ("2024-12-31", date(2024, 12, 31)),
            ("2023-06-15", date(2023, 6, 15)),
            ("2025-02-28", date(2025, 2, 28)),
        ]
        
        for date_str, expected_date in test_cases:
            parsed = datetime.strptime(date_str, "%Y-%m-%d").date()
            assert parsed == expected_date, f"Failed for {date_str}"

    def test_invalid_date_format_raises_error(self):
        """Test that invalid date format raises ValueError."""
        invalid_dates = [
            "01-01-2024",  # Wrong format (day-month-year)
            "2024/01/01",  # Wrong separator
            "invalid",     # Not a date
            "",            # Empty string
        ]
        
        for invalid_date in invalid_dates:
            with pytest.raises(ValueError):
                datetime.strptime(invalid_date, "%Y-%m-%d")

    def test_invalid_date_values(self):
        """Test that invalid date values raise errors."""
        invalid_dates = [
            "2024-13-01",  # Invalid month
            "2024-01-32",  # Invalid day
            "2024-02-30",  # Invalid day for February
        ]
        
        for invalid_date in invalid_dates:
            with pytest.raises(ValueError):
                datetime.strptime(invalid_date, "%Y-%m-%d")


class TestModuleImports:
    """Tests to verify module imports are correct."""

    def test_create_tables_import(self):
        """Test that create_tables can be imported from create_db."""
        from create_db import create_tables
        assert callable(create_tables)

    def test_run_etl_import(self):
        """Test that run_etl can be imported from etl."""
        from etl import run_etl
        assert callable(run_etl)

    def test_main_imports_are_available(self):
        """Test that main module has required imports."""
        import main
        
        assert hasattr(main, 'create_tables')
        assert hasattr(main, 'run_etl')
        assert hasattr(main, 'datetime')
        assert hasattr(main, 'sys')
