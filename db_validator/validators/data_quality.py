"""Data quality validator — checks null, uniqueness, range, regex, freshness, etc."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from db_validator.config import ValidatorConfig
from db_validator.connectors.base import BaseConnector
from db_validator.sql_generator import (
    allowed_values_check,
    allowed_values_sample,
    freshness_check,
    not_null_check,
    not_null_sample,
    range_check,
    range_sample,
    regex_check,
    regex_sample,
    row_count_check,
    string_length_check,
    string_length_sample,
    uniqueness_check,
)
from db_validator.validators.base import ValidationResult

logger = logging.getLogger(__name__)


class DataQualityValidator:
    """Validate data quality rules against actual database contents.

    Supported rule types:
      - not_null, unique, range, regex, row_count, freshness,
        allowed_values, string_length, custom_sql.

    For every failure, sample rows are fetched to illustrate the issue.
    """

    def validate(
        self, config: ValidatorConfig, connector: BaseConnector
    ) -> list[ValidationResult]:
        """Run all data quality checks defined in the config.

        Args:
            config: The loaded validator configuration.
            connector: A connected database connector.

        Returns:
            List of ValidationResult objects.
        """
        results: list[ValidationResult] = []
        dialect = connector.dialect
        max_samples = config.settings.max_sample_failures

        for dq_table in config.data_quality:
            table = dq_table.table
            for rule in dq_table.rules:
                start = time.perf_counter()
                try:
                    result = self._run_rule(
                        table, rule.type, rule, dialect, connector, max_samples
                    )
                    result.duration_ms = (time.perf_counter() - start) * 1000
                    results.append(result)
                except Exception as exc:
                    elapsed = (time.perf_counter() - start) * 1000
                    results.append(ValidationResult(
                        category="data_quality", table=table,
                        check=rule.type,
                        column=rule.column or "",
                        status="SKIP", severity=rule.severity,
                        message=f"Error running {rule.type} check: {exc}",
                        duration_ms=elapsed,
                    ))

        return results

    def _run_rule(
        self,
        table: str,
        rule_type: str,
        rule: Any,
        dialect: str,
        connector: BaseConnector,
        max_samples: int,
    ) -> ValidationResult:
        """Dispatch a single rule to the appropriate check method."""
        dispatch = {
            "not_null": self._check_not_null,
            "unique": self._check_unique,
            "range": self._check_range,
            "regex": self._check_regex,
            "row_count": self._check_row_count,
            "freshness": self._check_freshness,
            "allowed_values": self._check_allowed_values,
            "string_length": self._check_string_length,
            "custom_sql": self._check_custom_sql,
        }
        handler = dispatch.get(rule_type)
        if handler is None:
            return ValidationResult(
                category="data_quality", table=table, check=rule_type,
                status="SKIP", severity="warning",
                message=f"Unknown rule type: {rule_type}",
            )
        return handler(table, rule, dialect, connector, max_samples)

    def _check_not_null(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that a column has no NULL values."""
        col = rule.column
        sql, _ = not_null_check(table, col, dialect)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="data_quality", table=table, check="not_null",
                column=col, status="PASS", severity=rule.severity,
                message=f"No NULLs found in {col}",
                expected="0 nulls", actual="0 nulls",
            )

        # Fetch samples
        sample_sql, _ = not_null_sample(table, col, dialect, limit=max_samples)
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="data_quality", table=table, check="not_null",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{count} NULL value(s) found in {col}",
            expected="0 nulls", actual=f"{count} nulls",
            sample_failures=samples,
        )

    def _check_unique(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that a column has no duplicate values."""
        col = rule.column
        sql, _ = uniqueness_check(table, col, dialect)
        rows = connector.execute_query(sql)

        if not rows:
            return ValidationResult(
                category="data_quality", table=table, check="unique",
                column=col, status="PASS", severity=rule.severity,
                message=f"No duplicates found in {col}",
                expected="0 duplicates", actual="0 duplicates",
            )

        return ValidationResult(
            category="data_quality", table=table, check="unique",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{len(rows)} duplicate value(s) found in {col}",
            expected="0 duplicates", actual=f"{len(rows)} duplicate groups",
            sample_failures=rows[:max_samples],
        )

    def _check_range(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that a column's values fall within a range."""
        col = rule.column
        sql, _ = range_check(table, col, dialect, min_val=rule.min, max_val=rule.max)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="data_quality", table=table, check="range",
                column=col, status="PASS", severity=rule.severity,
                message=f"All values in {col} within range [{rule.min}, {rule.max}]",
                expected=f"[{rule.min}, {rule.max}]", actual="all in range",
            )

        sample_sql, _ = range_sample(
            table, col, dialect, min_val=rule.min, max_val=rule.max, limit=max_samples
        )
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="data_quality", table=table, check="range",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{count} value(s) in {col} outside range [{rule.min}, {rule.max}]",
            expected=f"[{rule.min}, {rule.max}]", actual=f"{count} out of range",
            sample_failures=samples,
        )

    def _check_regex(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that a column's values match a regex pattern."""
        col = rule.column
        pattern = rule.pattern
        sql, _ = regex_check(table, col, pattern, dialect)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="data_quality", table=table, check="regex",
                column=col, status="PASS", severity=rule.severity,
                message=f"All values in {col} match pattern '{pattern}'",
                expected=f"pattern: {pattern}", actual="all match",
            )

        sample_sql, _ = regex_sample(table, col, pattern, dialect, limit=max_samples)
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="data_quality", table=table, check="regex",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{count} value(s) in {col} don't match pattern '{pattern}'",
            expected=f"pattern: {pattern}", actual=f"{count} mismatches",
            sample_failures=samples,
        )

    def _check_row_count(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that the table's row count is within bounds."""
        sql, _ = row_count_check(table, dialect)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0
        min_val = rule.min
        max_val = rule.max

        in_range = True
        if min_val is not None and count < min_val:
            in_range = False
        if max_val is not None and count > max_val:
            in_range = False

        if in_range:
            return ValidationResult(
                category="data_quality", table=table, check="row_count",
                status="PASS", severity=rule.severity,
                message=f"Row count {count} within [{min_val}, {max_val}]",
                expected=f"[{min_val}, {max_val}]", actual=str(count),
            )

        return ValidationResult(
            category="data_quality", table=table, check="row_count",
            status="FAIL", severity=rule.severity,
            message=f"Row count {count} outside [{min_val}, {max_val}]",
            expected=f"[{min_val}, {max_val}]", actual=str(count),
        )

    def _check_freshness(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that data in a timestamp column is recent enough."""
        col = rule.column
        sql, _ = freshness_check(table, col, dialect)
        rows = connector.execute_query(sql)
        max_ts = rows[0]["max_ts"] if rows and rows[0]["max_ts"] else None

        if max_ts is None:
            return ValidationResult(
                category="data_quality", table=table, check="freshness",
                column=col, status="FAIL", severity=rule.severity,
                message=f"No timestamps found in {col} (table may be empty)",
                expected=f"within {rule.max_age_hours}h", actual="no data",
            )

        # Parse the timestamp
        if isinstance(max_ts, str):
            # Try common formats
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
            ):
                try:
                    max_ts = datetime.strptime(max_ts, fmt)
                    break
                except ValueError:
                    continue
            else:
                return ValidationResult(
                    category="data_quality", table=table, check="freshness",
                    column=col, status="SKIP", severity=rule.severity,
                    message=f"Could not parse timestamp: {max_ts}",
                )

        if isinstance(max_ts, datetime):
            now = datetime.now(timezone.utc)
            # Make max_ts timezone-aware if it isn't
            if max_ts.tzinfo is None:
                max_ts = max_ts.replace(tzinfo=timezone.utc)
            age_hours = (now - max_ts).total_seconds() / 3600
            threshold = rule.max_age_hours

            if age_hours <= threshold:
                return ValidationResult(
                    category="data_quality", table=table, check="freshness",
                    column=col, status="PASS", severity=rule.severity,
                    message=f"Data is {age_hours:.1f}h old (threshold: {threshold}h)",
                    expected=f"within {threshold}h",
                    actual=f"{age_hours:.1f}h old",
                )
            else:
                return ValidationResult(
                    category="data_quality", table=table, check="freshness",
                    column=col, status="FAIL", severity=rule.severity,
                    message=f"Data is {age_hours:.1f}h old (threshold: {threshold}h)",
                    expected=f"within {threshold}h",
                    actual=f"{age_hours:.1f}h old",
                )

        return ValidationResult(
            category="data_quality", table=table, check="freshness",
            column=col, status="SKIP", severity=rule.severity,
            message=f"Unexpected timestamp type: {type(max_ts)}",
        )

    def _check_allowed_values(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that a column only contains allowed values."""
        col = rule.column
        values = rule.values or []
        sql, _ = allowed_values_check(table, col, values, dialect)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="data_quality", table=table, check="allowed_values",
                column=col, status="PASS", severity=rule.severity,
                message=f"All values in {col} are in allowed set",
                expected=str(values), actual="all allowed",
            )

        sample_sql, _ = allowed_values_sample(
            table, col, values, dialect, limit=max_samples
        )
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="data_quality", table=table, check="allowed_values",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{count} value(s) in {col} not in allowed set",
            expected=str(values), actual=f"{count} disallowed",
            sample_failures=samples,
        )

    def _check_string_length(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Check that string values don't exceed maximum length."""
        col = rule.column
        max_len = rule.max_length
        sql, _ = string_length_check(table, col, max_len, dialect)
        rows = connector.execute_query(sql)
        count = rows[0]["cnt"] if rows else 0

        if count == 0:
            return ValidationResult(
                category="data_quality", table=table, check="string_length",
                column=col, status="PASS", severity=rule.severity,
                message=f"All strings in {col} within {max_len} chars",
                expected=f"max {max_len}", actual="all within limit",
            )

        sample_sql, _ = string_length_sample(
            table, col, max_len, dialect, limit=max_samples
        )
        samples = connector.execute_query(sample_sql)

        return ValidationResult(
            category="data_quality", table=table, check="string_length",
            column=col, status="FAIL", severity=rule.severity,
            message=f"{count} value(s) in {col} exceed {max_len} chars",
            expected=f"max {max_len}", actual=f"{count} too long",
            sample_failures=samples,
        )

    def _check_custom_sql(
        self, table: str, rule: Any, dialect: str,
        connector: BaseConnector, max_samples: int,
    ) -> ValidationResult:
        """Execute custom SQL — FAIL if it returns any rows."""
        sql = rule.sql
        desc = rule.description or "Custom SQL check"
        rows = connector.execute_query(sql)

        if not rows:
            return ValidationResult(
                category="data_quality", table=table, check="custom_sql",
                status="PASS", severity=rule.severity,
                message=f"{desc}: passed (0 rows returned)",
                expected="0 rows", actual="0 rows",
            )

        return ValidationResult(
            category="data_quality", table=table, check="custom_sql",
            status="FAIL", severity=rule.severity,
            message=f"{desc}: {len(rows)} row(s) returned",
            expected="0 rows", actual=f"{len(rows)} rows",
            sample_failures=rows[:max_samples],
        )
