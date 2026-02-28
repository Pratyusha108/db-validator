"""Tests for ValidationResult and ValidationSummary in validators.base."""

from __future__ import annotations

from db_validator.validators.base import ValidationResult, ValidationSummary


class TestValidationResult:
    """ValidationResult dataclass tests."""

    def test_defaults(self):
        r = ValidationResult(category="schema", table="users", check="table_exists")
        assert r.status == "PASS"
        assert r.severity == "critical"
        assert r.column == ""
        assert r.message == ""
        assert r.expected == ""
        assert r.actual == ""
        assert r.sample_failures == []
        assert r.duration_ms == 0.0


class TestValidationSummary:
    """ValidationSummary tests."""

    def test_from_empty_results(self):
        summary = ValidationSummary.from_results([])
        assert summary.total == 0
        assert summary.passed == 0
        assert summary.failed == 0
        assert summary.warnings == 0
        assert summary.skipped == 0
        assert summary.by_category == {}
        assert summary.overall_status == "PASS"

    def test_from_all_pass(self):
        results = [
            ValidationResult(category="schema", table="t1", check="c1", status="PASS"),
            ValidationResult(category="schema", table="t2", check="c2", status="PASS"),
        ]
        summary = ValidationSummary.from_results(results)
        assert summary.total == 2
        assert summary.passed == 2
        assert summary.failed == 0
        assert summary.overall_status == "PASS"
        assert "schema" in summary.by_category
        assert summary.by_category["schema"]["passed"] == 2

    def test_from_mixed_results(self):
        results = [
            ValidationResult(category="schema", table="t", check="c1", status="PASS"),
            ValidationResult(category="schema", table="t", check="c2", status="FAIL"),
            ValidationResult(category="data_quality", table="t", check="c3", status="WARN"),
            ValidationResult(category="data_quality", table="t", check="c4", status="SKIP"),
        ]
        summary = ValidationSummary.from_results(results)
        assert summary.total == 4
        assert summary.passed == 1
        assert summary.failed == 1
        assert summary.warnings == 1
        assert summary.skipped == 1

    def test_overall_status_fail(self):
        results = [
            ValidationResult(category="schema", table="t", check="c", status="FAIL"),
        ]
        summary = ValidationSummary.from_results(results)
        assert summary.overall_status == "FAIL"

    def test_overall_status_warn(self):
        results = [
            ValidationResult(category="schema", table="t", check="c", status="WARN"),
        ]
        summary = ValidationSummary.from_results(results)
        assert summary.overall_status == "WARN"

    def test_overall_status_fail_takes_precedence(self):
        results = [
            ValidationResult(category="schema", table="t", check="c1", status="WARN"),
            ValidationResult(category="schema", table="t", check="c2", status="FAIL"),
        ]
        summary = ValidationSummary.from_results(results)
        assert summary.overall_status == "FAIL"

    def test_by_category_breakdown(self):
        results = [
            ValidationResult(category="schema", table="t", check="c1", status="PASS"),
            ValidationResult(category="data_quality", table="t", check="c2", status="FAIL"),
            ValidationResult(category="integrity", table="t", check="c3", status="WARN"),
        ]
        summary = ValidationSummary.from_results(results)
        assert len(summary.by_category) == 3
        assert summary.by_category["schema"]["total"] == 1
        assert summary.by_category["schema"]["passed"] == 1
        assert summary.by_category["data_quality"]["failed"] == 1
        assert summary.by_category["integrity"]["warnings"] == 1
