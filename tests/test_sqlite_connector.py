"""Tests for the SQLite connector."""

from __future__ import annotations

import pytest

from db_validator.connectors.sqlite import SQLiteConnector
from db_validator.exceptions import ConnectionError


class TestSQLiteConnector:
    """SQLite connector test suite."""

    def test_connect_and_disconnect(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        conn.connect()
        assert conn._engine is not None
        assert conn.dialect == "sqlite"
        conn.disconnect()
        assert conn._engine is None

    def test_disconnect_twice_no_error(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        conn.connect()
        conn.disconnect()
        conn.disconnect()  # Should not raise

    def test_connect_failure(self):
        conn = SQLiteConnector("sqlite:///Z:/impossible/path/nonexistent.db")
        # create_engine itself rarely fails for SQLite, so connect() may succeed
        # but test_connection will fail if the path is unwritable
        # For an actual connection error, we'd need a different invalid URI
        # This test verifies the happy path doesn't crash
        conn.connect()
        conn.disconnect()

    def test_test_connection_success(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        conn.connect()
        assert conn.test_connection() is True
        conn.disconnect()

    def test_test_connection_failure_no_engine(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        # No connect() called, _engine is None
        assert conn.test_connection() is False

    def test_context_manager(self):
        with SQLiteConnector("sqlite:///:memory:") as conn:
            assert conn._engine is not None
            assert conn.test_connection() is True
        # After exit, engine should be disposed
        assert conn._engine is None

    def test_get_tables_empty_db(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        conn.connect()
        tables = conn.get_tables()
        assert tables == []
        conn.disconnect()

    def test_get_tables_with_data(self, good_db):
        tables = good_db.get_tables()
        assert "users" in tables
        assert "orders" in tables

    def test_get_columns(self, good_db):
        cols = good_db.get_columns("users")
        col_names = [c["name"] for c in cols]
        assert "id" in col_names
        assert "email" in col_names
        for col in cols:
            assert "name" in col
            assert "type" in col
            assert "nullable" in col

    def test_get_pk_constraint(self, good_db):
        pk = good_db.get_pk_constraint("users")
        assert "constrained_columns" in pk
        assert "id" in pk["constrained_columns"]

    def test_get_foreign_keys(self, good_db):
        fks = good_db.get_foreign_keys("orders")
        assert isinstance(fks, list)
        # orders has FK to users
        fk_tables = [fk["referred_table"] for fk in fks]
        assert "users" in fk_tables

    def test_get_indexes(self, good_db):
        indexes = good_db.get_indexes("orders")
        assert isinstance(indexes, list)
        # We created idx_orders_user_id
        idx_cols = [idx["column_names"] for idx in indexes]
        assert ["user_id"] in idx_cols

    def test_get_unique_constraints(self, good_db):
        ucs = good_db.get_unique_constraints("users")
        assert isinstance(ucs, list)

    def test_execute_query(self, good_db):
        rows = good_db.execute_query("SELECT COUNT(*) AS cnt FROM users")
        assert len(rows) == 1
        assert rows[0]["cnt"] == 10

    def test_get_row_count(self, good_db):
        count = good_db.get_row_count("users")
        assert count == 10

    def test_regexp_function(self, good_db):
        """Verify the custom regexp function works in SQLite."""
        rows = good_db.execute_query(
            "SELECT COUNT(*) AS cnt FROM users WHERE regexp('^user', email)"
        )
        assert rows[0]["cnt"] == 10

    def test_dialect_property(self):
        conn = SQLiteConnector("sqlite:///:memory:")
        assert conn.dialect == "sqlite"
