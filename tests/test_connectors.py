"""Tests for connector factory and PostgreSQL/MySQL connectors via mocks."""

from __future__ import annotations

from unittest.mock import MagicMock, patch, PropertyMock

import pytest

from db_validator.connectors import get_connector
from db_validator.connectors.base import BaseConnector
from db_validator.connectors.postgresql import PostgreSQLConnector
from db_validator.connectors.mysql import MySQLConnector
from db_validator.exceptions import ConnectionError


# ---------------------------------------------------------------------------
# Factory tests
# ---------------------------------------------------------------------------

class TestGetConnector:
    """Connector factory tests."""

    def test_sqlite_type(self):
        conn = get_connector("sqlite", "sqlite:///:memory:")
        assert conn.dialect == "sqlite"

    def test_sqlite_case_insensitive(self):
        conn = get_connector("SQLite", "sqlite:///:memory:")
        assert conn.dialect == "sqlite"

    def test_sqlite_with_whitespace(self):
        conn = get_connector("  sqlite  ", "sqlite:///:memory:")
        assert conn.dialect == "sqlite"

    @patch("db_validator.connectors.postgresql.PostgreSQLConnector.__init__", return_value=None)
    def test_postgresql_type(self, mock_init):
        conn = get_connector("postgresql", "postgresql://user:pass@host/db")
        assert isinstance(conn, PostgreSQLConnector)

    @patch("db_validator.connectors.postgresql.PostgreSQLConnector.__init__", return_value=None)
    def test_postgres_alias(self, mock_init):
        conn = get_connector("postgres", "postgresql://user:pass@host/db")
        assert isinstance(conn, PostgreSQLConnector)

    @patch("db_validator.connectors.mysql.MySQLConnector.__init__", return_value=None)
    def test_mysql_type(self, mock_init):
        conn = get_connector("mysql", "mysql://user:pass@host/db")
        assert isinstance(conn, MySQLConnector)

    def test_unsupported_type_raises(self):
        with pytest.raises(ConnectionError, match="Unsupported database type"):
            get_connector("oracle", "oracle://something")

    def test_unsupported_type_has_db_type(self):
        with pytest.raises(ConnectionError) as exc_info:
            get_connector("oracle", "oracle://something")
        assert exc_info.value.db_type == "oracle"


# ---------------------------------------------------------------------------
# PostgreSQL connector tests (mocked)
# ---------------------------------------------------------------------------

class TestPostgreSQLConnector:
    """PostgreSQL connector tests using mocked SQLAlchemy."""

    def _make_connector(self):
        return PostgreSQLConnector("postgresql://user:pass@localhost/testdb")

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_connect_success(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn._engine is mock_engine
        mock_ce.assert_called_once()

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_connect_failure(self, mock_ce):
        mock_ce.side_effect = Exception("connection refused")
        conn = self._make_connector()
        with pytest.raises(ConnectionError, match="connection refused"):
            conn.connect()

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_disconnect(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        conn.disconnect()
        mock_engine.dispose.assert_called_once()
        assert conn._engine is None

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_disconnect_no_engine(self, mock_ce):
        conn = self._make_connector()
        conn.disconnect()  # Should not raise

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_test_connection_success(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn.test_connection() is True

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_test_connection_failure(self, mock_ce):
        mock_engine = MagicMock()
        mock_engine.connect.side_effect = Exception("dead")
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn.test_connection() is False

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_tables(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_table_names.return_value = ["users", "orders"]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        tables = conn.get_tables()
        assert tables == ["users", "orders"]
        insp.get_table_names.assert_called_once_with(schema="public")

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_columns(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": False},
            {"name": "email", "type": "VARCHAR(255)", "nullable": True},
        ]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        cols = conn.get_columns("users")
        assert len(cols) == 2
        assert cols[0]["name"] == "id"
        assert cols[1]["nullable"] is True

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_pk_constraint(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        pk = conn.get_pk_constraint("users")
        assert pk == {"constrained_columns": ["id"]}

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_foreign_keys(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_foreign_keys.return_value = [
            {
                "constrained_columns": ["user_id"],
                "referred_table": "users",
                "referred_columns": ["id"],
            }
        ]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        fks = conn.get_foreign_keys("orders")
        assert len(fks) == 1
        assert fks[0]["referred_table"] == "users"

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_indexes(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_indexes.return_value = [
            {"name": "idx_user_email", "column_names": ["email"], "unique": True}
        ]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        indexes = conn.get_indexes("users")
        assert len(indexes) == 1
        assert indexes[0]["unique"] is True

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_unique_constraints(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_unique_constraints.return_value = [
            {"column_names": ["email"]}
        ]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        ucs = conn.get_unique_constraints("users")
        assert len(ucs) == 1
        assert ucs[0]["column_names"] == ["email"]

    @patch("db_validator.connectors.postgresql.inspect")
    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_unique_constraints_not_implemented(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_unique_constraints.side_effect = NotImplementedError
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        ucs = conn.get_unique_constraints("users")
        assert ucs == []

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_execute_query(self, mock_ce):
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.keys.return_value = ["cnt"]
        mock_result.__iter__ = lambda self: iter([(10,)])
        mock_conn.execute.return_value = mock_result
        mock_conn.__enter__ = lambda self: self
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn
        mock_ce.return_value = mock_engine

        conn = self._make_connector()
        conn.connect()
        rows = conn.execute_query("SELECT COUNT(*) AS cnt FROM users")
        assert rows == [{"cnt": 10}]

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_row_count(self, mock_ce):
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (42,)
        mock_conn.execute.return_value = mock_result
        mock_conn.__enter__ = lambda self: self
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn
        mock_ce.return_value = mock_engine

        conn = self._make_connector()
        conn.connect()
        count = conn.get_row_count("users")
        assert count == 42

    @patch("db_validator.connectors.postgresql.create_engine")
    def test_get_row_count_empty(self, mock_ce):
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = None
        mock_conn.execute.return_value = mock_result
        mock_conn.__enter__ = lambda self: self
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn
        mock_ce.return_value = mock_engine

        conn = self._make_connector()
        conn.connect()
        count = conn.get_row_count("users")
        assert count == 0

    def test_dialect_property(self):
        conn = self._make_connector()
        assert conn.dialect == "postgresql"


# ---------------------------------------------------------------------------
# MySQL connector tests (mocked)
# ---------------------------------------------------------------------------

class TestMySQLConnector:
    """MySQL connector tests using mocked SQLAlchemy."""

    def _make_connector(self):
        return MySQLConnector("mysql://user:pass@localhost/testdb")

    @patch("db_validator.connectors.mysql.create_engine")
    def test_connect_success(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn._engine is mock_engine

    @patch("db_validator.connectors.mysql.create_engine")
    def test_connect_failure(self, mock_ce):
        mock_ce.side_effect = Exception("access denied")
        conn = self._make_connector()
        with pytest.raises(ConnectionError, match="access denied"):
            conn.connect()

    @patch("db_validator.connectors.mysql.create_engine")
    def test_disconnect(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        conn.disconnect()
        mock_engine.dispose.assert_called_once()
        assert conn._engine is None

    @patch("db_validator.connectors.mysql.create_engine")
    def test_disconnect_no_engine(self, mock_ce):
        conn = self._make_connector()
        conn.disconnect()  # Should not raise

    @patch("db_validator.connectors.mysql.create_engine")
    def test_test_connection_success(self, mock_ce):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn.test_connection() is True

    @patch("db_validator.connectors.mysql.create_engine")
    def test_test_connection_failure(self, mock_ce):
        mock_engine = MagicMock()
        mock_engine.connect.side_effect = Exception("dead")
        mock_ce.return_value = mock_engine
        conn = self._make_connector()
        conn.connect()
        assert conn.test_connection() is False

    @patch("db_validator.connectors.mysql.inspect")
    @patch("db_validator.connectors.mysql.create_engine")
    def test_get_tables(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_table_names.return_value = ["users", "orders"]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        tables = conn.get_tables()
        assert tables == ["users", "orders"]
        # MySQL does not pass schema="public"
        insp.get_table_names.assert_called_once_with()

    @patch("db_validator.connectors.mysql.inspect")
    @patch("db_validator.connectors.mysql.create_engine")
    def test_get_columns(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_columns.return_value = [
            {"name": "id", "type": "INTEGER", "nullable": False},
        ]
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        cols = conn.get_columns("users")
        assert len(cols) == 1
        assert cols[0]["name"] == "id"

    @patch("db_validator.connectors.mysql.inspect")
    @patch("db_validator.connectors.mysql.create_engine")
    def test_get_unique_constraints_not_implemented(self, mock_ce, mock_inspect):
        mock_engine = MagicMock()
        mock_ce.return_value = mock_engine
        insp = MagicMock()
        insp.get_unique_constraints.side_effect = NotImplementedError
        mock_inspect.return_value = insp

        conn = self._make_connector()
        conn.connect()
        ucs = conn.get_unique_constraints("users")
        assert ucs == []

    @patch("db_validator.connectors.mysql.create_engine")
    def test_get_row_count_uses_backticks(self, mock_ce):
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchone.return_value = (5,)
        mock_conn.execute.return_value = mock_result
        mock_conn.__enter__ = lambda self: self
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn
        mock_ce.return_value = mock_engine

        conn = self._make_connector()
        conn.connect()
        count = conn.get_row_count("users")
        assert count == 5
        # Verify backtick quoting was used
        call_args = mock_conn.execute.call_args
        sql_text = str(call_args[0][0].text) if hasattr(call_args[0][0], 'text') else str(call_args[0][0])
        assert "`users`" in sql_text

    def test_dialect_property(self):
        conn = self._make_connector()
        assert conn.dialect == "mysql"
