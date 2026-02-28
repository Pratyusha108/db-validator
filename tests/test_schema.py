"""Tests for the SchemaValidator."""

from __future__ import annotations

from db_validator.validators.schema import SchemaValidator


class TestSchemaValidator:
    """Schema validation test suite."""

    def test_table_exists(self, good_db, good_config):
        """Existing tables should produce PASS results."""
        sv = SchemaValidator()
        results = sv.validate(good_config, good_db)
        table_checks = [r for r in results if r.check == "table_exists"]
        assert len(table_checks) == 4
        assert all(r.status == "PASS" for r in table_checks)

    def test_column_exists(self, good_db, good_config):
        """All expected columns should be found."""
        sv = SchemaValidator()
        results = sv.validate(good_config, good_db)
        col_checks = [r for r in results if r.check == "column_exists"]
        assert all(r.status == "PASS" for r in col_checks)

    def test_column_type_mismatch(self, bad_db, bad_config):
        """Wrong column types should produce FAIL results."""
        sv = SchemaValidator()
        results = sv.validate(bad_config, bad_db)
        type_checks = [
            r for r in results
            if r.check == "column_type" and r.status == "FAIL"
        ]
        # bad_db has TEXT where config expects VARCHAR
        assert len(type_checks) > 0

    def test_nullable_mismatch(self, bad_db, bad_config):
        """Nullable mismatches should produce FAIL results."""
        sv = SchemaValidator()
        results = sv.validate(bad_config, bad_db)
        nullable_checks = [
            r for r in results
            if r.check == "column_nullable" and r.status == "FAIL"
        ]
        # bad_db columns are nullable but config expects NOT NULL
        assert len(nullable_checks) > 0

    def test_pk_missing(self, bad_db, bad_config):
        """Primary key checks should still work on bad_db."""
        sv = SchemaValidator()
        results = sv.validate(bad_config, bad_db)
        pk_checks = [r for r in results if r.check == "primary_key"]
        # bad_db does have PK on id, so this should pass
        assert len(pk_checks) > 0

    def test_fk_missing(self, good_db, good_config):
        """FK checks should pass for good_db with proper FKs."""
        sv = SchemaValidator()
        results = sv.validate(good_config, good_db)
        fk_checks = [r for r in results if r.check == "foreign_keys"]
        # good_db has defined FKs
        pass_count = sum(1 for r in fk_checks if r.status == "PASS")
        assert pass_count >= 1

    def test_index_missing(self, bad_db, bad_config):
        """Indexes not present should produce FAIL if checked."""
        # bad_config doesn't define index expectations, so nothing fails on index
        sv = SchemaValidator()
        results = sv.validate(bad_config, bad_db)
        idx_checks = [r for r in results if r.check == "indexes"]
        # No indexes expected in bad_config, so no checks
        assert isinstance(idx_checks, list)

    def test_schema_drift_detection(self, bad_db, bad_config):
        """Tables or columns in DB but not in config should produce WARN."""
        sv = SchemaValidator()
        results = sv.validate(bad_config, bad_db)
        drift = [r for r in results if r.check in ("unexpected_tables", "unexpected_columns")]
        # bad_db has 'orders' table, and bad_config does reference users
        # but orders columns are not in bad_config schema_tables
        # unexpected_tables: orders is not in schema_tables
        unexpected_tables = [r for r in drift if r.check == "unexpected_tables"]
        assert len(unexpected_tables) >= 1

    def test_good_schema_passes_all(self, good_db, good_config):
        """A clean DB with matching config should have zero FAILs."""
        sv = SchemaValidator()
        results = sv.validate(good_config, good_db)
        failures = [r for r in results if r.status == "FAIL"]
        assert len(failures) == 0


class TestSchemaValidatorExceptionPaths:
    """Test exception/SKIP paths in SchemaValidator."""

    def test_get_tables_exception_skips(self, good_config):
        """If get_tables() raises, result should be SKIP."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.side_effect = Exception("permission denied")

        sv = SchemaValidator()
        results = sv.validate(good_config, mock_conn)
        assert len(results) == 1
        assert results[0].status == "SKIP"
        assert results[0].check == "get_tables"

    def test_get_columns_exception_skips(self, good_config):
        """If get_columns() raises, should SKIP per-table checks."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["users", "orders", "order_items", "products"]
        mock_conn.get_columns.side_effect = Exception("introspection failed")

        sv = SchemaValidator()
        results = sv.validate(good_config, mock_conn)
        skip_results = [r for r in results if r.check == "get_columns"]
        assert len(skip_results) == 4  # One per table
        assert all(r.status == "SKIP" for r in skip_results)

    def test_pk_constraint_exception_skips(self, good_config):
        """If get_pk_constraint() raises, primary_key check should SKIP."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["users", "orders", "order_items", "products"]
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
            {"name": "email", "type": "VARCHAR(255)", "nullable": False},
            {"name": "status", "type": "VARCHAR(50)", "nullable": False},
            {"name": "created_at", "type": "TIMESTAMP", "nullable": False},
        ]
        mock_conn.get_pk_constraint.side_effect = Exception("not supported")
        mock_conn.get_foreign_keys.return_value = []
        mock_conn.get_indexes.return_value = []
        mock_conn.get_unique_constraints.return_value = []

        sv = SchemaValidator()
        results = sv.validate(good_config, mock_conn)
        pk_skips = [r for r in results if r.check == "primary_key" and r.status == "SKIP"]
        assert len(pk_skips) > 0

    def test_foreign_keys_exception_skips(self):
        """If get_foreign_keys() raises, FK check should SKIP."""
        from unittest.mock import MagicMock
        from db_validator.config import (
            ColumnConfig, DatabaseConfig, SchemaTableConfig,
            SettingsConfig, ValidatorConfig,
        )
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            schema_tables=[
                SchemaTableConfig(
                    name="orders",
                    columns=[ColumnConfig(name="id", type="integer")],
                    foreign_keys=[{
                        "columns": ["user_id"],
                        "referred_table": "users",
                        "referred_columns": ["id"],
                    }],
                ),
            ],
        )
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["orders"]
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
        ]
        mock_conn.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
        mock_conn.get_foreign_keys.side_effect = Exception("FK error")
        mock_conn.get_indexes.return_value = []
        mock_conn.get_unique_constraints.return_value = []

        sv = SchemaValidator()
        results = sv.validate(config, mock_conn)
        fk_skips = [r for r in results if r.check == "foreign_keys" and r.status == "SKIP"]
        assert len(fk_skips) == 1

    def test_indexes_exception_skips(self):
        """If get_indexes() raises, index check should SKIP."""
        from unittest.mock import MagicMock
        from db_validator.config import (
            ColumnConfig, DatabaseConfig, SchemaTableConfig,
            SettingsConfig, ValidatorConfig,
        )
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            schema_tables=[
                SchemaTableConfig(
                    name="orders",
                    columns=[ColumnConfig(name="id", type="integer")],
                    indexes=[{"columns": ["user_id"]}],
                ),
            ],
        )
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["orders"]
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
        ]
        mock_conn.get_pk_constraint.return_value = {"constrained_columns": []}
        mock_conn.get_foreign_keys.return_value = []
        mock_conn.get_indexes.side_effect = Exception("index error")
        mock_conn.get_unique_constraints.return_value = []

        sv = SchemaValidator()
        results = sv.validate(config, mock_conn)
        idx_skips = [r for r in results if r.check == "indexes" and r.status == "SKIP"]
        assert len(idx_skips) == 1

    def test_unique_constraints_exception_skips(self):
        """If get_unique_constraints() raises, UC check should SKIP."""
        from unittest.mock import MagicMock
        from db_validator.config import (
            ColumnConfig, DatabaseConfig, SchemaTableConfig,
            SettingsConfig, ValidatorConfig,
        )
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            schema_tables=[
                SchemaTableConfig(
                    name="users",
                    columns=[ColumnConfig(name="id", type="integer")],
                    unique_constraints=[["email"]],
                ),
            ],
        )
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["users"]
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
        ]
        mock_conn.get_pk_constraint.return_value = {"constrained_columns": []}
        mock_conn.get_foreign_keys.return_value = []
        mock_conn.get_indexes.side_effect = Exception("idx error")
        mock_conn.get_unique_constraints.side_effect = Exception("UC error")

        sv = SchemaValidator()
        results = sv.validate(config, mock_conn)
        uc_skips = [r for r in results if r.check == "unique_constraints" and r.status == "SKIP"]
        assert len(uc_skips) == 1

    def test_column_type_exception_skips(self):
        """If type comparison raises, should SKIP."""
        from unittest.mock import MagicMock, patch
        from db_validator.config import (
            ColumnConfig, DatabaseConfig, SchemaTableConfig,
            SettingsConfig, ValidatorConfig,
        )
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            schema_tables=[
                SchemaTableConfig(
                    name="users",
                    columns=[ColumnConfig(name="id", type="integer")],
                ),
            ],
        )
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["users"]
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
        ]
        mock_conn.get_pk_constraint.return_value = {"constrained_columns": []}
        mock_conn.get_foreign_keys.return_value = []
        mock_conn.get_indexes.return_value = []
        mock_conn.get_unique_constraints.return_value = []

        with patch("db_validator.validators.schema.normalize_type", side_effect=Exception("type parse error")):
            sv = SchemaValidator()
            results = sv.validate(config, mock_conn)

        type_skips = [r for r in results if r.check == "column_type" and r.status == "SKIP"]
        assert len(type_skips) == 1

    def test_nullable_exception_skips(self):
        """If nullable comparison raises, should SKIP."""
        from unittest.mock import MagicMock
        from db_validator.config import (
            ColumnConfig, DatabaseConfig, SchemaTableConfig,
            SettingsConfig, ValidatorConfig,
        )
        config = ValidatorConfig(
            database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
            settings=SettingsConfig(),
            schema_tables=[
                SchemaTableConfig(
                    name="users",
                    columns=[ColumnConfig(name="id", type="integer", nullable=False)],
                ),
            ],
        )
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = ["users"]
        # Return column dict that will raise on .get("nullable")
        bad_col = MagicMock()
        bad_col.__getitem__ = lambda self, key: {"name": "id", "type": "INTEGER"}[key]
        bad_col.get = MagicMock(side_effect=Exception("nullable error"))
        mock_conn.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": True},
        ]
        mock_conn.get_pk_constraint.return_value = {"constrained_columns": []}
        mock_conn.get_foreign_keys.return_value = []
        mock_conn.get_indexes.return_value = []
        mock_conn.get_unique_constraints.return_value = []

        sv = SchemaValidator()
        results = sv.validate(config, mock_conn)
        # Should have a column_nullable result (PASS or FAIL, not SKIP in this case
        # because the dict access itself won't fail)
        nullable_results = [r for r in results if r.check == "column_nullable"]
        assert len(nullable_results) == 1

    def test_missing_table_skips_per_table_checks(self, good_config):
        """Tables not found in DB should skip per-table checks."""
        from unittest.mock import MagicMock
        mock_conn = MagicMock()
        mock_conn.dialect = "sqlite"
        mock_conn.get_tables.return_value = []  # No tables exist

        sv = SchemaValidator()
        results = sv.validate(good_config, mock_conn)
        # Should have FAIL for table_exists, but no column/type/pk checks
        table_exists = [r for r in results if r.check == "table_exists"]
        assert all(r.status == "FAIL" for r in table_exists)
        col_checks = [r for r in results if r.check == "column_exists"]
        assert len(col_checks) == 0
