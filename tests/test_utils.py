"""Tests for shared utility functions."""

import logging
from datetime import date, timedelta
from unittest.mock import patch

from raz_fitness.utils import date_range, setup_logging, yesterday


class TestSetupLogging:
    def test_configures_root_logger(self):
        # Clear existing handlers so basicConfig takes effect
        root = logging.getLogger()
        root.handlers.clear()
        setup_logging(level=logging.DEBUG)
        assert root.level == logging.DEBUG

    def test_adds_stdout_handler(self):
        root = logging.getLogger()
        root.handlers.clear()
        setup_logging()
        assert len(root.handlers) > 0


class TestYesterday:
    def test_returns_yesterday(self):
        with patch("raz_fitness.utils.date") as mock_date:
            mock_date.today.return_value = date(2025, 3, 15)
            mock_date.side_effect = lambda *args, **kw: date(*args, **kw)
            result = yesterday()
            assert result == date(2025, 3, 14)

    def test_returns_date_object(self):
        result = yesterday()
        assert isinstance(result, date)
        assert result == date.today() - timedelta(days=1)


class TestDateRange:
    def test_formats_range(self):
        result = date_range(date(2025, 1, 1), date(2025, 3, 1))
        assert result == "2025-01-01 to 2025-03-01"

    def test_same_day_range(self):
        result = date_range(date(2025, 6, 15), date(2025, 6, 15))
        assert result == "2025-06-15 to 2025-06-15"
