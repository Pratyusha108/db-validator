"""Integrity validator — referential integrity, count matching, cardinality, temporal."""

from __future__ import annotations

import logging
import time
from typing import Any

from db_validator.config import IntegrityCheck, ValidatorConfig
from db_validator.connectors.base import BaseConnector
from db_validator.sql_generator import (
    cardinality_check,
    orphan_check,
    orphan_count,
    row_count_check,
    temporal_check,
)
from db_validator.validators.base import ValidationResult

logger = logging.getLogger(__name__)


class IntegrityValidator:
    """Validate referential integrity and cross-table consistency.

    Supported check types:
      - referential: detect orphan foreign key references
      - row_count_match: compare row counts between two tables
      - cardinality: ensure minimum child-per-parent counts
      - temporal: detect child timestamps earlier than parent timestamps
    """

    def validate(
        self, config: ValidatorConfig, connector: BaseConnector
    ) -> list[ValidationResult]:
        """Run all integrity checks defined in the config.

        Args:
            config: The loaded validator configuration.
            connector: A connected database connector.

        Returns:
            List of ValidationResult objects.
        """
        results: list[ValidationResult] = []
        dialect = connector.dialect
        max_samples = config.settings.max_sample_failures

        for check in config.integrity:
            start = time.perf_counter()
            try:
                result = self._run_check(check, dialect, connector, max_samples)
                result.duration_ms = (time.perf_counter() - start) * 1000
                results.append(result)
            except Exception as exc:
                elapsed = (time.perf_counter() - start) * 1000
                results.append(ValidationResult(
                    category="integrity",
                    table=check.child_table or check.table_a or "unknown",
                    check=check.type,
                    status="SKIP", severity=check.severity,
                    message=f"Error running {check.type} check: {exc}",
                    duration_ms=elapsed,
                ))

        return results

    def _run_check(
        self,
        check: IntegrityCheck,
        dialect: str,
        connector: BaseConnector,
        max_samples: int,
    ) -> ValidationResult:
        """Dispatch a single integrity check."""
        dispatch = {
            "referential": self._check_referential,
            "row_count_match": self._check_row_count_match,
            "cardinality": self._check_cardinality,
            "temporal": self._check_temporal,
        }
        handler = dispatch.get(check.type)
        if handler is None:
            return ValidationResult(
                category="integrity",
                table=check.child_table or check.table_a or "unknown",
                check=check.type,
                status="SKIP", severity="warning",
                message=f"Unknown integrity check type: {check.type}",
            )
        return handler(check, dialect, connector, max_samples)

    def _check_referential(
        self, check: IntegrityCheck, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Detect orphaned foreign key references."""
        child_table = check.child_table or ""
        child_column = check.child_column or ""
        parent_table = check.parent_table or ""
        parent_column = check.parent_column or ""

        # Count orphans
        count_sql, _ = orphan_count(
            child_table, child_column, parent_table, parent_column, dialect
        )
        rows = connector.execute_query(count_sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="integrity", table=child_table, check="referential",
                column=child_column, status="PASS", severity=check.severity,
                message=(
                    f"No orphans: {child_table}.{child_column} → "
                    f"{parent_table}.{parent_column}"
                ),
                expected="0 orphans", actual="0 orphans",
            )

        # Fetch sample orphan rows
        sample_sql, _ = orphan_check(
            child_table, child_column, parent_table, parent_column, dialect
        )
        sample_sql += f" LIMIT {max_samples}"
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="integrity", table=child_table, check="referential",
            column=child_column, status="FAIL", severity=check.severity,
            message=(
                f"{count} orphan(s): {child_table}.{child_column} → "
                f"{parent_table}.{parent_column}"
            ),
            expected="0 orphans", actual=f"{count} orphans",
            sample_failures=samples,
        )

    def _check_row_count_match(
        self, check: IntegrityCheck, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Compare row counts between two tables within a tolerance."""
        table_a = check.table_a or ""
        table_b = check.table_b or ""
        tolerance = check.tolerance_percent

        sql_a, _ = row_count_check(table_a, dialect)
        sql_b, _ = row_count_check(table_b, dialect)

        rows_a = connector.execute_query(sql_a)
        rows_b = connector.execute_query(sql_b)
        count_a = rows_a[0]["cnt"] if rows_a else 0
        count_b = rows_b[0]["cnt"] if rows_b else 0

        if count_a == 0 and count_b == 0:
            diff_pct = 0.0
        elif count_a == 0 or count_b == 0:
            diff_pct = 100.0
        else:
            diff_pct = abs(count_a - count_b) / max(count_a, count_b) * 100

        if diff_pct <= tolerance:
            return ValidationResult(
                category="integrity", table=f"{table_a} vs {table_b}",
                check="row_count_match",
                status="PASS", severity=check.severity,
                message=(
                    f"Row counts match within {tolerance}%: "
                    f"{table_a}={count_a}, {table_b}={count_b} "
                    f"(diff={diff_pct:.1f}%)"
                ),
                expected=f"within {tolerance}%",
                actual=f"{diff_pct:.1f}% difference",
            )

        return ValidationResult(
            category="integrity", table=f"{table_a} vs {table_b}",
            check="row_count_match",
            status="FAIL", severity=check.severity,
            message=(
                f"Row count mismatch: {table_a}={count_a}, "
                f"{table_b}={count_b} (diff={diff_pct:.1f}%, "
                f"tolerance={tolerance}%)"
            ),
            expected=f"within {tolerance}%",
            actual=f"{diff_pct:.1f}% difference",
        )

    def _check_cardinality(
        self, check: IntegrityCheck, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Ensure each parent has at least min_children children."""
        parent_table = check.parent_table or ""
        parent_column = check.parent_column or ""
        child_table = check.child_table or ""
        child_column = check.child_column or ""
        min_children = check.min_children

        sql, _ = cardinality_check(
            parent_table, parent_column, child_table, child_column,
            min_children, dialect,
        )
        rows = connector.execute_query(sql)

        if not rows:
            return ValidationResult(
                category="integrity", table=parent_table, check="cardinality",
                status="PASS", severity=check.severity,
                message=(
                    f"All {parent_table} have >= {min_children} "
                    f"children in {child_table}"
                ),
                expected=f">= {min_children} children",
                actual="all satisfy",
            )

        return ValidationResult(
            category="integrity", table=parent_table, check="cardinality",
            status="FAIL", severity=check.severity,
            message=(
                f"{len(rows)} parent(s) in {parent_table} have < "
                f"{min_children} children in {child_table}"
            ),
            expected=f">= {min_children} children",
            actual=f"{len(rows)} parents below threshold",
            sample_failures=rows[:max_samples],
        )

    def _check_temporal(
        self, check: IntegrityCheck, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that child timestamps are not earlier than parent timestamps."""
        child_table = check.child_table or ""
        child_ts = check.child_ts_column or ""
        parent_table = check.parent_table or ""
        parent_ts = check.parent_ts_column or ""
        join_child = check.join_child_col or ""
        join_parent = check.join_parent_col or ""

        sql, _ = temporal_check(
            child_table, child_ts, parent_table, parent_ts,
            join_child, join_parent, dialect,
        )
        rows = connector.execute_query(sql)

        if not rows:
            return ValidationResult(
                category="integrity", table=child_table, check="temporal",
                status="PASS", severity=check.severity,
                message=(
                    f"No temporal anomalies: {child_table}.{child_ts} "
                    f">= {parent_table}.{parent_ts}"
                ),
                expected="child_ts >= parent_ts",
                actual="all consistent",
            )

        return ValidationResult(
            category="integrity", table=child_table, check="temporal",
            status="WARN", severity="warning",
            message=(
                f"{len(rows)} row(s) where {child_table}.{child_ts} "
                f"< {parent_table}.{parent_ts}"
            ),
            expected="child_ts >= parent_ts",
            actual=f"{len(rows)} anomalies",
            sample_failures=rows[:max_samples],
        )
