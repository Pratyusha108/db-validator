"""Tests for the CLI module using Typer's CliRunner."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from db_validator.cli import app

runner = CliRunner()


class TestVersionFlag:
    """Test --version flag."""

    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "1.0.0" in result.output


class TestRunCommand:
    """Test the 'run' command."""

    @patch("db_validator.runner.ValidationRunner")
    def test_run_console_format(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file), "--format", "console"])
        assert result.exit_code == 0

    @patch("db_validator.runner.ValidationRunner")
    def test_run_json_format_stdout(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file), "--format", "json"])
        assert result.exit_code == 0

    @patch("db_validator.runner.ValidationRunner")
    def test_run_json_format_file(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "out.json"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "run", "--config", str(config_file),
            "--format", "json", "--output", str(output_file),
        ])
        assert result.exit_code == 0

    @patch("db_validator.runner.ValidationRunner")
    def test_run_html_format_stdout(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file), "--format", "html"])
        assert result.exit_code == 0

    @patch("db_validator.runner.ValidationRunner")
    def test_run_html_format_file(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "report.html"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "run", "--config", str(config_file),
            "--format", "html", "--output", str(output_file),
        ])
        assert result.exit_code == 0
        assert "HTML report written" in result.output

    @patch("db_validator.runner.ValidationRunner")
    def test_run_unknown_format(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file), "--format", "xml"])
        assert result.exit_code == 2
        assert "Unknown format" in result.output

    @patch("db_validator.runner.ValidationRunner")
    def test_run_with_categories(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "run", "--config", str(config_file), "--categories", "schema,data_quality",
        ])
        assert result.exit_code == 0
        mock_instance.run.assert_called_once_with(categories=["schema", "data_quality"])

    @patch("db_validator.runner.ValidationRunner")
    def test_run_exit_code_propagated(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 1  # Failures found
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 1, "passed": 0, "failed": 1, "warnings": 0, "skipped": 0, "status": "FAIL", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file)])
        assert result.exit_code == 1


class TestDryRunCommand:
    """Test the 'dry-run' command."""

    @patch("db_validator.runner.ValidationRunner")
    def test_dry_run_success(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["dry-run", "--config", str(config_file)])
        assert result.exit_code == 0
        assert "successful" in result.output
        mock_instance.run.assert_called_once_with(dry_run=True)

    @patch("db_validator.runner.ValidationRunner")
    def test_dry_run_failure(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 3
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["dry-run", "--config", str(config_file)])
        assert result.exit_code == 3
        assert "failed" in result.output


class TestInitCommand:
    """Test the 'init' command."""

    def test_init_default_output(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = runner.invoke(app, ["init"])
        assert result.exit_code == 0
        assert "Config template written" in result.output
        generated = (tmp_path / "db_validator_config.yaml")
        assert generated.exists()
        content = generated.read_text(encoding="utf-8")
        assert "database:" in content
        assert "schema:" in content

    def test_init_custom_output(self, tmp_path):
        out = tmp_path / "custom.yaml"
        result = runner.invoke(app, ["init", "--output", str(out)])
        assert result.exit_code == 0
        assert out.exists()


class TestReportCommand:
    """Test the 'report' command."""

    @patch("db_validator.runner.ValidationRunner")
    def test_report_json(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "report.json"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "report", "--config", str(config_file),
            "--format", "json", "--output", str(output_file),
        ])
        assert result.exit_code == 0
        assert "Report written" in result.output

    @patch("db_validator.runner.ValidationRunner")
    def test_report_html(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "report.html"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "report", "--config", str(config_file),
            "--format", "html", "--output", str(output_file),
        ])
        assert result.exit_code == 0
        assert "Report written" in result.output

    @patch("db_validator.runner.ValidationRunner")
    def test_report_unknown_format(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "report.xml"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "report", "--config", str(config_file),
            "--format", "xml", "--output", str(output_file),
        ])
        assert result.exit_code == 2
        assert "Unknown format" in result.output

    @patch("db_validator.runner.ValidationRunner")
    def test_report_with_categories(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")
        output_file = tmp_path / "report.json"

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, [
            "report", "--config", str(config_file),
            "--format", "json", "--output", str(output_file),
            "--categories", "schema,integrity",
        ])
        assert result.exit_code == 0
        mock_instance.run.assert_called_once_with(categories=["schema", "integrity"])


class TestVerboseFlag:
    """Test verbose logging flag."""

    @patch("db_validator.runner.ValidationRunner")
    def test_verbose_run(self, MockRunner, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("database:\n  type: sqlite\n  connection_string: 'sqlite:///:memory:'\n", encoding="utf-8")

        mock_instance = MagicMock()
        mock_instance.run.return_value = 0
        mock_instance.get_report_data.return_value = {
            "run_id": "test", "validator_version": "1.0.0",
            "database": {"type": "sqlite", "connection_string": ""},
            "config_file": "test.yaml", "timestamp": "2024-01-01T00:00:00Z",
            "duration_seconds": 0.1,
            "summary": {"total": 0, "passed": 0, "failed": 0, "warnings": 0, "skipped": 0, "status": "PASS", "by_category": {}},
            "results": [],
        }
        MockRunner.return_value = mock_instance

        result = runner.invoke(app, ["run", "--config", str(config_file), "--verbose"])
        assert result.exit_code == 0
