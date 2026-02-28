"""Tests for the ValidationRunner."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from db_validator.config import (
    DatabaseConfig,
    SettingsConfig,
    ValidatorConfig,
)
from db_validator.runner import ValidationRunner
from db_validator.validators.base import ValidationResult


def _make_safe_connector(real_connector):
    """Wrap a real connector so connect()/disconnect() are no-ops.

    The runner calls connect() which would create a new engine and lose
    in-memory data, and disconnect() which would dispose it.
    """
    original_connect = real_connector.connect
    original_disconnect = real_connector.disconnect
    real_connector.connect = lambda: None
    real_connector.disconnect = lambda: None
    return real_connector, original_disconnect


class TestRunnerInit:
    """Test runner initialization and properties."""

    def test_init_with_config_path(self):
        runner = ValidationRunner(config_path="test.yaml")
        assert runner.run_id  # UUID generated
        assert runner.results == []
        assert runner.summary is None
        assert runner.duration_seconds == 0.0
        assert runner.config is None

    def test_init_with_config_object(self, good_config):
        runner = ValidationRunner(config=good_config)
        assert runner.config is good_config


class TestRunnerExitCodes:
    """Test runner exit codes for various scenarios."""

    def test_exit_code_0_all_pass(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run()
        cleanup()
        assert exit_code == 0
        assert runner.summary is not None
        assert runner.summary.failed == 0

    def test_exit_code_1_failures(self, bad_db, bad_config):
        safe_conn, cleanup = _make_safe_connector(bad_db)
        runner = ValidationRunner(config=bad_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run()
        cleanup()
        assert exit_code == 1
        assert runner.summary is not None
        assert runner.summary.failed > 0

    def test_exit_code_2_config_error(self, tmp_path):
        bad_yaml = tmp_path / "bad.yaml"
        bad_yaml.write_text("not: valid: yaml: [", encoding="utf-8")
        runner = ValidationRunner(config_path=str(bad_yaml))
        exit_code = runner.run()
        assert exit_code == 2

    def test_exit_code_3_connection_error(self):
        config = ValidatorConfig(
            database=DatabaseConfig(type="nonexistent", connection_string="bad://"),
            settings=SettingsConfig(),
        )
        runner = ValidationRunner(config=config)
        exit_code = runner.run()
        assert exit_code == 3

    def test_exit_code_3_connect_fails(self):
        mock_connector = MagicMock()
        mock_connector.connect.side_effect = Exception("connection refused")
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
        )
        runner = ValidationRunner(config=config)
        with patch("db_validator.runner.get_connector", return_value=mock_connector):
            exit_code = runner.run()
        assert exit_code == 3

    def test_exit_code_3_test_connection_fails_both_times(self):
        mock_connector = MagicMock()
        mock_connector.test_connection.return_value = False
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
        )
        runner = ValidationRunner(config=config)
        with (
            patch("db_validator.runner.get_connector", return_value=mock_connector),
            patch("time.sleep"),  # Don't actually sleep
        ):
            exit_code = runner.run()
        assert exit_code == 3
        mock_connector.disconnect.assert_called()

    def test_exit_code_3_test_connection_exception(self):
        mock_connector = MagicMock()
        mock_connector.test_connection.side_effect = Exception("boom")
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
        )
        runner = ValidationRunner(config=config)
        with patch("db_validator.runner.get_connector", return_value=mock_connector):
            exit_code = runner.run()
        assert exit_code == 3
        mock_connector.disconnect.assert_called()


class TestRunnerDryRun:
    """Test dry-run mode."""

    def test_dry_run_success(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run(dry_run=True)
        cleanup()
        assert exit_code == 0
        assert runner.results == []
        assert runner.summary is None
        assert runner.duration_seconds > 0


class TestRunnerCategories:
    """Test category filtering."""

    def test_schema_only(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run(categories=["schema"])
        cleanup()
        assert exit_code == 0
        categories = {r.category for r in runner.results}
        assert "schema" in categories
        assert "data_quality" not in categories
        assert "integrity" not in categories

    def test_data_quality_only(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run(categories=["data_quality"])
        cleanup()
        assert exit_code == 0
        categories = {r.category for r in runner.results}
        assert "data_quality" in categories
        assert "schema" not in categories

    def test_integrity_only(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            exit_code = runner.run(categories=["integrity"])
        cleanup()
        assert exit_code == 0
        categories = {r.category for r in runner.results}
        assert "integrity" in categories
        assert "schema" not in categories


class TestRunnerReportData:
    """Test get_report_data() output."""

    def test_report_data_before_run(self):
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
        )
        runner = ValidationRunner(config=config, config_path="test.yaml")
        data = runner.get_report_data()
        assert data["run_id"] == runner.run_id
        assert data["validator_version"] == "1.0.0"
        assert data["database"]["type"] == "sqlite"
        assert data["config_file"] == "test.yaml"
        assert data["summary"]["total"] == 0
        assert data["summary"]["status"] == "UNKNOWN"
        assert data["results"] == []

    def test_report_data_after_run(self, good_db, good_config):
        safe_conn, cleanup = _make_safe_connector(good_db)
        runner = ValidationRunner(config=good_config)
        with patch("db_validator.runner.get_connector", return_value=safe_conn):
            runner.run()
        cleanup()
        data = runner.get_report_data()
        assert data["summary"]["total"] > 0
        assert data["summary"]["status"] in ("PASS", "FAIL", "WARN")
        assert len(data["results"]) == data["summary"]["total"]
        assert data["duration_seconds"] > 0
        # Verify result structure
        for r in data["results"]:
            assert "category" in r
            assert "table" in r
            assert "check" in r
            assert "status" in r

    def test_report_data_no_config(self):
        runner = ValidationRunner()
        data = runner.get_report_data()
        assert data["database"]["type"] == "unknown"
        assert data["database"]["connection_string"] == ""
        assert data["config_file"] == "inline"
