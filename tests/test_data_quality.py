"""Tests for the DataQualityValidator."""

from __future__ import annotations

from db_validator.config import (
    DataQualityRule,
    DataQualityTableConfig,
    ValidatorConfig,
    DatabaseConfig,
    SettingsConfig,
)
from db_validator.validators.data_quality import DataQualityValidator


class TestDataQualityValidator:
    """Data quality validation test suite."""

    def test_null_detection(self, bad_db, bad_config):
        """NULL values should be detected as failures."""
        dqv = DataQualityValidator()
        results = dqv.validate(bad_config, bad_db)
        null_checks = [
            r for r in results
            if r.check == "not_null" and r.table == "users"
        ]
        # bad_db has a NULL email
        fail_count = sum(1 for r in null_checks if r.status == "FAIL")
        assert fail_count >= 1

    def test_uniqueness_violation(self, bad_db, bad_config):
        """Duplicate values should be detected as failures."""
        dqv = DataQualityValidator()
        results = dqv.validate(bad_config, bad_db)
        unique_checks = [
            r for r in results
            if r.check == "unique" and r.table == "users"
        ]
        fail_count = sum(1 for r in unique_checks if r.status == "FAIL")
        assert fail_count >= 1

    def test_range_violation(self, bad_db, bad_config):
        """Values outside range should be detected."""
        dqv = DataQualityValidator()
        results = dqv.validate(bad_config, bad_db)
        range_checks = [
            r for r in results
            if r.check == "range" and r.table == "orders"
        ]
        # bad_db has negative total_amount
        fail_count = sum(1 for r in range_checks if r.status == "FAIL")
        assert fail_count >= 1

    def test_regex_mismatch(self, good_db):
        """Regex mismatches should be detected."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="regex",
                            column="email",
                            pattern=r"^NOPE",
                            severity="critical",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        regex_checks = [r for r in results if r.check == "regex"]
        assert len(regex_checks) == 1
        assert regex_checks[0].status == "FAIL"

    def test_row_count_bounds(self, good_db):
        """Row count outside bounds should fail."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(type="row_count", min=1, max=100, severity="warning"),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "PASS"

        # Now test with bounds that are too tight
        config2 = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(type="row_count", min=100, max=200, severity="warning"),
                    ],
                ),
            ],
        )
        results2 = dqv.validate(config2, good_db)
        assert len(results2) == 1
        assert results2[0].status == "FAIL"

    def test_freshness_stale(self, bad_db):
        """Stale data should be detected (but bad_db has no timestamp column, so skip)."""
        # bad_db doesn't have a timestamp column, so we test with good_db-like scenario
        # This tests that the validator handles missing data gracefully
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="email",
                            max_age_hours=1,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, bad_db)
        # Should either FAIL or SKIP since email is not a timestamp
        assert len(results) == 1
        assert results[0].status in ("FAIL", "SKIP")

    def test_custom_sql(self, good_db):
        """Custom SQL that returns rows should fail."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="custom_sql",
                            sql="SELECT * FROM users WHERE id > 5",
                            description="Users with id > 5",
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "FAIL"  # There are users with id > 5

    def test_good_data_passes_all(self, good_db, good_config):
        """Good data should pass all data quality checks."""
        dqv = DataQualityValidator()
        results = dqv.validate(good_config, good_db)
        failures = [r for r in results if r.status == "FAIL"]
        assert len(failures) == 0


class TestDataQualityEdgeCases:
    """Edge case tests for data quality validator."""

    def test_unknown_rule_type(self, good_db):
        """Unknown rule type should produce SKIP result."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(type="nonexistent_type", column="email", severity="warning"),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "Unknown rule type" in results[0].message

    def test_rule_execution_exception(self, good_db):
        """If a rule execution raises, should produce SKIP result."""
        from unittest.mock import patch
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(type="not_null", column="email", severity="critical"),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        with patch.object(dqv, "_check_not_null", side_effect=Exception("boom")):
            results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "boom" in results[0].message

    def test_freshness_recent_data_passes(self, good_db):
        """Recent timestamps should pass freshness check."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="created_at",
                            max_age_hours=48,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "PASS"

    def test_freshness_stale_data_fails(self):
        """Old timestamps should fail freshness check."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        # Return a timestamp that is 48 hours old
        from datetime import datetime, timedelta, timezone
        old_ts = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
        mock_conn.execute_query.return_value = [{"max_ts": old_ts}]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="created_at",
                            max_age_hours=1,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "FAIL"

    def test_freshness_unparseable_timestamp(self):
        """Unparseable timestamp should produce SKIP."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = [{"max_ts": "not-a-date"}]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="created_at",
                            max_age_hours=24,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "Could not parse" in results[0].message

    def test_freshness_none_value(self):
        """NULL max timestamp should produce FAIL."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = [{"max_ts": None}]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="created_at",
                            max_age_hours=24,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "FAIL"
        assert "no data" in results[0].actual

    def test_freshness_unexpected_type(self):
        """Non-string, non-datetime timestamp should SKIP."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.execute_query.return_value = [{"max_ts": 12345}]

        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="freshness",
                            column="created_at",
                            max_age_hours=24,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert "Unexpected timestamp type" in results[0].message

    def test_string_length_pass(self, good_db):
        """Strings within max_length should pass."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="string_length",
                            column="email",
                            max_length=255,
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "PASS"

    def test_string_length_fail(self, good_db):
        """Strings exceeding max_length should fail."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="string_length",
                            column="email",
                            max_length=5,  # Very short — all emails exceed this
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "FAIL"
        assert results[0].sample_failures

    def test_allowed_values_fail(self, good_db):
        """Values not in allowed set should fail."""
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            data_quality=[
                DataQualityTableConfig(
                    table="users",
                    rules=[
                        DataQualityRule(
                            type="allowed_values",
                            column="status",
                            values=["deleted"],  # None of the users have "deleted"
                            severity="warning",
                        ),
                    ],
                ),
            ],
        )
        dqv = DataQualityValidator()
        results = dqv.validate(config, good_db)
        assert len(results) == 1
        assert results[0].status == "FAIL"
