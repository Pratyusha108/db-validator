"""Base dataclasses and types for validation results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ValidationResult:
    """The result of a single validation check.

    Attributes:
        category: The validator category (schema, data_quality, integrity).
        table: The table name being validated.
        check: The specific check name (e.g. "column_exists", "not_null").
        column: The column name (if applicable), otherwise empty string.
        status: One of PASS, FAIL, WARN, SKIP.
        severity: One of critical, warning, info.
        message: Human-readable description of the result.
        expected: What was expected (string representation).
        actual: What was actually found (string representation).
        sample_failures: Sample rows that illustrate the failure.
        duration_ms: Time taken for this check in milliseconds.
    """

    category: str
    table: str
    check: str
    column: str = ""
    status: str = "PASS"  # PASS, FAIL, WARN, SKIP
    severity: str = "critical"  # critical, warning, info
    message: str = ""
    expected: str = ""
    actual: str = ""
    sample_failures: list[dict[str, Any]] = field(default_factory=list)
    duration_ms: float = 0.0


@dataclass
class ValidationSummary:
    """Aggregate summary of all validation results.

    Attributes:
        total: Total number of checks run.
        passed: Number of checks that passed.
        failed: Number of checks that failed.
        warnings: Number of checks that produced warnings.
        skipped: Number of checks that were skipped.
        by_category: Breakdown of results by category.
    """

    total: int = 0
    passed: int = 0
    failed: int = 0
    warnings: int = 0
    skipped: int = 0
    by_category: dict[str, dict[str, int]] = field(default_factory=dict)

    @classmethod
    def from_results(cls, results: list[ValidationResult]) -> ValidationSummary:
        """Build a summary from a list of validation results.

        Args:
            results: List of ValidationResult objects.

        Returns:
            A populated ValidationSummary.
        """
        summary = cls()
        summary.total = len(results)
        for r in results:
            if r.status == "PASS":
                summary.passed += 1
            elif r.status == "FAIL":
                summary.failed += 1
            elif r.status == "WARN":
                summary.warnings += 1
            elif r.status == "SKIP":
                summary.skipped += 1

            cat = r.category
            if cat not in summary.by_category:
                summary.by_category[cat] = {
                    "total": 0, "passed": 0, "failed": 0,
                    "warnings": 0, "skipped": 0,
                }
            summary.by_category[cat]["total"] += 1
            if r.status == "PASS":
                summary.by_category[cat]["passed"] += 1
            elif r.status == "FAIL":
                summary.by_category[cat]["failed"] += 1
            elif r.status == "WARN":
                summary.by_category[cat]["warnings"] += 1
            elif r.status == "SKIP":
                summary.by_category[cat]["skipped"] += 1

        return summary

    @property
    def overall_status(self) -> str:
        """Return the overall run status: PASS, FAIL, or WARN."""
        if self.failed > 0:
            return "FAIL"
        if self.warnings > 0:
            return "WARN"
        return "PASS"
