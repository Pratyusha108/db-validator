"""Tests for the reporter modules."""

from __future__ import annotations

import json

from rich.console import Console

from db_validator.reporters.console import ConsoleReporter
from db_validator.reporters.html_reporter import HTMLReporter
from db_validator.reporters.json_reporter import JSONReporter


def _sample_report_data():
    """Create minimal report data for testing."""
    return {
        "run_id": "test-run-123",
        "validator_version": "1.0.0",
        "database": {"type": "sqlite", "connection_string": "sqlite:///:memory:"},
        "config_file": "test.yaml",
        "timestamp": "2024-01-01T00:00:00Z",
        "duration_seconds": 1.23,
        "summary": {
            "total": 3,
            "passed": 2,
            "failed": 1,
            "warnings": 0,
            "skipped": 0,
            "status": "FAIL",
            "by_category": {
                "schema": {"total": 2, "passed": 2, "failed": 0, "warnings": 0, "skipped": 0},
                "data_quality": {"total": 1, "passed": 0, "failed": 1, "warnings": 0, "skipped": 0},
            },
        },
        "results": [
            {
                "category": "schema", "table": "users", "check": "table_exists",
                "column": "", "status": "PASS", "severity": "critical",
                "message": "Table 'users' exists", "expected": "", "actual": "",
                "sample_failures": [], "duration_ms": 0.5,
            },
            {
                "category": "schema", "table": "users", "check": "column_exists",
                "column": "id", "status": "PASS", "severity": "critical",
                "message": "Column 'id' exists", "expected": "", "actual": "",
                "sample_failures": [], "duration_ms": 0.3,
            },
            {
                "category": "data_quality", "table": "users", "check": "not_null",
                "column": "email", "status": "FAIL", "severity": "critical",
                "message": "1 NULL value(s) found in email",
                "expected": "0 nulls", "actual": "1 nulls",
                "sample_failures": [{"id": 3, "email": None}],
                "duration_ms": 1.2,
            },
        ],
    }


class TestJSONReporter:
    """JSON reporter test suite."""

    def test_json_output_structure(self):
        """JSON output should contain all required top-level keys."""
        data = _sample_report_data()
        reporter = JSONReporter()
        result = reporter.render(data)
        parsed = json.loads(result)

        assert "run_id" in parsed
        assert "validator_version" in parsed
        assert "database" in parsed
        assert "timestamp" in parsed
        assert "duration_seconds" in parsed
        assert "summary" in parsed
        assert "results" in parsed
        assert len(parsed["results"]) == 3
        assert parsed["summary"]["total"] == 3
        assert parsed["summary"]["status"] == "FAIL"

    def test_json_writes_to_file(self, tmp_path):
        """JSON output should be writable to a file."""
        data = _sample_report_data()
        reporter = JSONReporter()
        out = tmp_path / "report.json"
        reporter.render(data, output_path=out)
        assert out.exists()
        parsed = json.loads(out.read_text(encoding="utf-8"))
        assert parsed["run_id"] == "test-run-123"


class TestConsoleReporter:
    """Console reporter test suite."""

    def test_console_output_runs(self):
        """Console reporter should render without errors."""
        data = _sample_report_data()
        console = Console(file=None, force_terminal=True, width=120)
        reporter = ConsoleReporter(console=console)
        # Should not raise
        reporter.render(data)


class TestHTMLReporter:
    """HTML reporter test suite."""

    def test_html_output_contains_key_elements(self):
        """HTML output should contain expected structural elements."""
        data = _sample_report_data()
        reporter = HTMLReporter()
        html_str = reporter.render(data)

        assert "<!DOCTYPE html>" in html_str
        assert "Database Validation Report" in html_str
        assert "test-run-123" in html_str
        assert "svg" in html_str.lower()  # donut chart
        assert "<details" in html_str  # collapsible sections
        assert "badge" in html_str  # status badges
        assert "PASS" in html_str
        assert "FAIL" in html_str
        assert "@media print" in html_str  # print-friendly CSS

    def test_html_writes_to_file(self, tmp_path):
        """HTML should be writable to a file."""
        data = _sample_report_data()
        reporter = HTMLReporter()
        out = tmp_path / "report.html"
        reporter.render(data, output_path=out)
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "<!DOCTYPE html>" in content
