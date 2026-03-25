"""Tests for the __main__ entry point."""

from unittest.mock import patch


class TestMainModule:
    def test_main_module_calls_main(self):
        """python -m raz_fitness should call sync.main()."""
        with patch("raz_fitness.sync.main") as mock_main:
            import importlib
            importlib.reload(importlib.import_module("raz_fitness.__main__"))
            assert mock_main.call_count >= 1
