"""Tests for the IntegrityValidator."""

from __future__ import annotations

from db_validator.config import (
    DatabaseConfig,
    IntegrityCheck,
    SettingsConfig,
    ValidatorConfig,
)
from db_validator.validators.integrity import IntegrityValidator


class TestIntegrityValidator:
    """Integrity validation test suite."""

    def test_orphan_detection(self, bad_db, bad_config):
        """Orphan foreign key references should be detected."""
        iv = IntegrityValidator()
        results = iv.validate(bad_config, bad_db)
        ref_checks = [r for r in results if r.check == "referential"]
        # bad_db has order with user_id=999 which doesn't exist
        fail_count = sum(1 for r in ref_checks if r.status == "FAIL")
        assert fail_count >= 1

    def test_count_match_within_tolerance(self, good_db):
        """Tables with similar row counts should pass within tolerance."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="row_count_match",
                    table_a="users",
                    table_b="products",
                    tolerance_percent=50.0,
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "PASS"

    def test_count_match_outside_tolerance(self, good_db):
        """Tables with very different row counts should fail with tight tolerance."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="row_count_match",
                    table_a="users",
                    table_b="order_items",
                    tolerance_percent=5.0,
                    severity="critical",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "FAIL"

    def test_cardinality_violation(self, good_db):
        """Parents with fewer children than required should be detected."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="cardinality",
                    parent_table="users",
                    parent_column="id",
                    child_table="orders",
                    child_column="user_id",
                    min_children=5,  # Each user has 2 orders, so this should fail
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "FAIL"

    def test_good_integrity_passes_all(self, good_db, good_config):
        """Good data should pass all integrity checks."""
        iv = IntegrityValidator()
        results = iv.validate(good_config, good_db)
        failures = [r for r in results if r.status == "FAIL"]
        assert len(failures) == 0


class TestIntegrityEdgeCases:
    """Edge case tests for integrity validator."""

    def test_unknown_check_type(self, good_db):
        """Unknown check type should produce SKIP."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="nonexistent_check",
                    child_table="orders",
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "Unknown integrity check type" in results[0].message

    def test_check_exception_skips(self, good_db):
        """If a check raises, should produce SKIP result."""
        from unittest.mock import patch
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="referential",
                    child_table="orders",
                    child_column="user_id",
                    parent_table="users",
                    parent_column="id",
                    severity="critical",
                ),
            ],
        )
        iv = IntegrityValidator()
        with patch.object(iv, "_check_referential", side_effect=Exception("db error")):
            results = iv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "db error" in results[0].message

    def test_temporal_check_pass(self, good_db):
        """Temporal check where child >= parent should pass."""
        # good_db doesn't have temporal columns set up for this,
        # but we can use the created_at column with a self-join mock
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = []  # No anomalies

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="temporal",
                    child_table="orders",
                    child_ts_column="created_at",
                    parent_table="users",
                    parent_ts_column="created_at",
                    join_child_col="user_id",
                    join_parent_col="id",
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "PASS"

    def test_temporal_check_fail(self):
        """Temporal check with anomalies should produce WARN."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = [
            {"id": 1, "created_at": "2024-01-01", "parent_ts": "2024-06-01"}
        ]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="temporal",
                    child_table="orders",
                    child_ts_column="created_at",
                    parent_table="users",
                    parent_ts_column="created_at",
                    join_child_col="user_id",
                    join_parent_col="id",
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "WARN"
        assert results[0].sample_failures

    def test_row_count_match_both_zero(self):
        """Both tables empty should pass (0% difference)."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = [{"cnt": 0}]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="row_count_match",
                    table_a="empty_a",
                    table_b="empty_b",
                    tolerance_percent=5.0,
                    severity="warning",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "PASS"

    def test_row_count_match_one_zero(self):
        """One table empty, one not should give 100% diff → FAIL."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.side_effect = [
            [{"cnt": 0}],   # table_a
            [{"cnt": 10}],  # table_b
        ]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            integrity=[
                IntegrityCheck(
                    type="row_count_match",
                    table_a="empty_table",
                    table_b="full_table",
                    tolerance_percent=5.0,
                    severity="critical",
                ),
            ],
        )
        iv = IntegrityValidator()
        results = iv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "FAIL"
