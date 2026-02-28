"""Schema validator — checks table/column existence, types, constraints."""

from __future__ import annotations

import logging
import time
from typing import Any

from db_validator.config import ValidatorConfig
from db_validator.connectors.base import BaseConnector
from db_validator.type_normalizer import normalize_type
from db_validator.validators.base import ValidationResult

logger = logging.getLogger(__name__)


class SchemaValidator:
    """Validate database schema against expected configuration.

    Checks performed (in order):
      1. table_exists
      2. unexpected_tables (drift detection)
      3. column_exists
      4. unexpected_columns
      5. column_type
      6. column_nullable
      7. primary_key
      8. foreign_keys
      9. indexes
      10. unique_constraints
    """

    def validate(
        self, config: ValidatorConfig, connector: BaseConnector
    ) -> list[ValidationResult]:
        """Run all schema validation checks.

        Args:
            config: The loaded validator configuration.
            connector: A connected database connector.

        Returns:
            List of ValidationResult objects.
        """
        results: list[ValidationResult] = []
        dialect = connector.dialect

        try:
            actual_tables = set(connector.get_tables())
        except Exception as exc:
            results.append(ValidationResult(
                category="schema", table="*", check="get_tables",
                status="SKIP", severity="critical",
                message=f"Could not list tables: {exc}",
            ))
            return results

        expected_table_names = {t.name for t in config.schema_tables}

        # 1. table_exists
        for table_cfg in config.schema_tables:
            start = time.perf_counter()
            try:
                if table_cfg.name in actual_tables:
                    results.append(ValidationResult(
                        category="schema", table=table_cfg.name,
                        check="table_exists", status="PASS", severity="critical",
                        message=f"Table '{table_cfg.name}' exists",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))
                else:
                    results.append(ValidationResult(
                        category="schema", table=table_cfg.name,
                        check="table_exists", status="FAIL", severity="critical",
                        message=f"Table '{table_cfg.name}' not found in database",
                        expected="exists", actual="missing",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))
            except Exception as exc:
                results.append(ValidationResult(
                    category="schema", table=table_cfg.name,
                    check="table_exists", status="SKIP", severity="critical",
                    message=f"Error checking table existence: {exc}",
                    duration_ms=(time.perf_counter() - start) * 1000,
                ))

        # 2. unexpected_tables (schema drift)
        start = time.perf_counter()
        unexpected = actual_tables - expected_table_names
        for uname in sorted(unexpected):
            results.append(ValidationResult(
                category="schema", table=uname,
                check="unexpected_tables", status="WARN", severity="warning",
                message=f"Table '{uname}' exists in DB but not in config (schema drift)",
                duration_ms=(time.perf_counter() - start) * 1000,
            ))

        # Per-table checks (only for tables that exist)
        for table_cfg in config.schema_tables:
            if table_cfg.name not in actual_tables:
                continue

            table = table_cfg.name
            try:
                actual_columns = connector.get_columns(table)
            except Exception as exc:
                results.append(ValidationResult(
                    category="schema", table=table, check="get_columns",
                    status="SKIP", severity="critical",
                    message=f"Could not get columns: {exc}",
                ))
                continue

            actual_col_map: dict[str, dict[str, Any]] = {
                c["name"]: c for c in actual_columns
            }
            expected_col_names = {c.name for c in table_cfg.columns}

            # 3. column_exists
            for col_cfg in table_cfg.columns:
                start = time.perf_counter()
                try:
                    if col_cfg.name in actual_col_map:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_exists", status="PASS", severity="critical",
                            message=f"Column '{col_cfg.name}' exists",
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_exists", status="FAIL", severity="critical",
                            message=f"Column '{col_cfg.name}' not found in table '{table}'",
                            expected="exists", actual="missing",
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, column=col_cfg.name,
                        check="column_exists", status="SKIP", severity="critical",
                        message=f"Error: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

            # 4. unexpected_columns
            actual_col_names = set(actual_col_map.keys())
            unexpected_cols = actual_col_names - expected_col_names
            for ucol in sorted(unexpected_cols):
                results.append(ValidationResult(
                    category="schema", table=table, column=ucol,
                    check="unexpected_columns", status="WARN", severity="warning",
                    message=(
                        f"Column '{ucol}' in table '{table}' "
                        f"not in config (schema drift)"
                    ),
                ))

            # 5. column_type & 6. column_nullable
            for col_cfg in table_cfg.columns:
                if col_cfg.name not in actual_col_map:
                    continue
                actual_col = actual_col_map[col_cfg.name]

                # Type check
                start = time.perf_counter()
                try:
                    expected_norm = normalize_type(col_cfg.type, dialect)
                    actual_norm = normalize_type(actual_col["type"], dialect)
                    if expected_norm == actual_norm:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_type", status="PASS", severity="critical",
                            message=f"Type matches: {actual_norm}",
                            expected=expected_norm, actual=actual_norm,
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_type", status="FAIL", severity="critical",
                            message=(
                                f"Type mismatch: expected '{expected_norm}', "
                                f"got '{actual_norm}'"
                            ),
                            expected=expected_norm, actual=actual_norm,
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, column=col_cfg.name,
                        check="column_type", status="SKIP", severity="critical",
                        message=f"Error comparing types: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

                # Nullable check
                start = time.perf_counter()
                try:
                    actual_nullable = actual_col.get("nullable", True)
                    if col_cfg.nullable == actual_nullable:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_nullable", status="PASS", severity="critical",
                            message=f"Nullable matches: {actual_nullable}",
                            expected=str(col_cfg.nullable),
                            actual=str(actual_nullable),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, column=col_cfg.name,
                            check="column_nullable", status="FAIL", severity="critical",
                            message=(
                                f"Nullable mismatch: expected {col_cfg.nullable}, "
                                f"got {actual_nullable}"
                            ),
                            expected=str(col_cfg.nullable),
                            actual=str(actual_nullable),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, column=col_cfg.name,
                        check="column_nullable", status="SKIP", severity="critical",
                        message=f"Error checking nullable: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

            # 7. primary_key
            if table_cfg.primary_key:
                start = time.perf_counter()
                try:
                    pk_info = connector.get_pk_constraint(table)
                    actual_pk = sorted(pk_info.get("constrained_columns", []))
                    expected_pk = sorted(table_cfg.primary_key)
                    if actual_pk == expected_pk:
                        results.append(ValidationResult(
                            category="schema", table=table, check="primary_key",
                            status="PASS", severity="critical",
                            message=f"Primary key matches: {actual_pk}",
                            expected=str(expected_pk), actual=str(actual_pk),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, check="primary_key",
                            status="FAIL", severity="critical",
                            message=(
                                f"Primary key mismatch: expected {expected_pk}, "
                                f"got {actual_pk}"
                            ),
                            expected=str(expected_pk), actual=str(actual_pk),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, check="primary_key",
                        status="SKIP", severity="critical",
                        message=f"Error checking primary key: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

            # 8. foreign_keys
            for fk_cfg in table_cfg.foreign_keys:
                start = time.perf_counter()
                try:
                    actual_fks = connector.get_foreign_keys(table)
                    expected_cols = sorted(fk_cfg.get("columns", []))
                    expected_ref_table = fk_cfg.get("referred_table", "")
                    expected_ref_cols = sorted(fk_cfg.get("referred_columns", []))

                    found = False
                    for afk in actual_fks:
                        a_cols = sorted(afk.get("constrained_columns", []))
                        a_ref = afk.get("referred_table", "")
                        a_ref_cols = sorted(afk.get("referred_columns", []))
                        if (a_cols == expected_cols and a_ref == expected_ref_table
                                and a_ref_cols == expected_ref_cols):
                            found = True
                            break

                    if found:
                        results.append(ValidationResult(
                            category="schema", table=table, check="foreign_keys",
                            status="PASS", severity="critical",
                            message=(
                                f"FK {expected_cols} → "
                                f"{expected_ref_table}.{expected_ref_cols} exists"
                            ),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, check="foreign_keys",
                            status="FAIL", severity="critical",
                            message=(
                                f"FK {expected_cols} → "
                                f"{expected_ref_table}.{expected_ref_cols} not found"
                            ),
                            expected=str(fk_cfg),
                            actual=str([fk for fk in actual_fks]),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, check="foreign_keys",
                        status="SKIP", severity="critical",
                        message=f"Error checking FK: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

            # 9. indexes
            for idx_cfg in table_cfg.indexes:
                start = time.perf_counter()
                try:
                    actual_indexes = connector.get_indexes(table)
                    expected_cols = sorted(idx_cfg.get("columns", []))

                    found = False
                    for aidx in actual_indexes:
                        a_cols = sorted(aidx.get("column_names", []))
                        if a_cols == expected_cols:
                            found = True
                            break

                    if found:
                        results.append(ValidationResult(
                            category="schema", table=table, check="indexes",
                            status="PASS", severity="critical",
                            message=f"Index on {expected_cols} exists",
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table, check="indexes",
                            status="FAIL", severity="critical",
                            message=f"Index on {expected_cols} not found",
                            expected=str(idx_cfg),
                            actual=str([idx for idx in actual_indexes]),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table, check="indexes",
                        status="SKIP", severity="critical",
                        message=f"Error checking index: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

            # 10. unique_constraints
            for uc_cols in table_cfg.unique_constraints:
                start = time.perf_counter()
                try:
                    actual_ucs = connector.get_unique_constraints(table)
                    expected_sorted = sorted(uc_cols)

                    found = False
                    for auc in actual_ucs:
                        a_cols = sorted(auc.get("column_names", []))
                        if a_cols == expected_sorted:
                            found = True
                            break

                    # Also check unique indexes as a fallback
                    if not found:
                        actual_indexes = connector.get_indexes(table)
                        for aidx in actual_indexes:
                            if aidx.get("unique") and sorted(
                                aidx.get("column_names", [])
                            ) == expected_sorted:
                                found = True
                                break

                    if found:
                        results.append(ValidationResult(
                            category="schema", table=table,
                            check="unique_constraints",
                            status="PASS", severity="critical",
                            message=f"Unique constraint on {expected_sorted} exists",
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                    else:
                        results.append(ValidationResult(
                            category="schema", table=table,
                            check="unique_constraints",
                            status="FAIL", severity="critical",
                            message=f"Unique constraint on {expected_sorted} not found",
                            expected=str(expected_sorted),
                            actual=str([uc for uc in actual_ucs]),
                            duration_ms=(time.perf_counter() - start) * 1000,
                        ))
                except Exception as exc:
                    results.append(ValidationResult(
                        category="schema", table=table,
                        check="unique_constraints", status="SKIP",
                        severity="critical",
                        message=f"Error checking unique constraint: {exc}",
                        duration_ms=(time.perf_counter() - start) * 1000,
                    ))

        return results
