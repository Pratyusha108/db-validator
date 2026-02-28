"""SQLite connector using SQLAlchemy."""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import create_engine, inspect, text

from db_validator.connectors.base import BaseConnector
from db_validator.exceptions import ConnectionError

logger = logging.getLogger(__name__)


class SQLiteConnector(BaseConnector):
    """Connector for SQLite databases via SQLAlchemy.

    Supports both file-based and in-memory SQLite databases.
    Registers a Python ``regexp`` function so that regex-based
    data quality checks work inside SQLite SQL.
    """

    def __init__(self, connection_string: str) -> None:
        super().__init__(connection_string)
        self._dialect = "sqlite"

    def connect(self) -> None:
        """Establish a SQLite connection."""
        try:
            self._engine = create_engine(self.connection_string)
            # Register regexp function for SQLite
            from sqlalchemy import event

            @event.listens_for(self._engine, "connect")
            def _register_regexp(dbapi_conn: Any, _: Any) -> None:
                def _regexp(pattern: str, value: str | None) -> bool:
                    if value is None:
                        return False
                    return bool(re.search(pattern, str(value)))

                dbapi_conn.create_function("regexp", 2, _regexp)

            logger.info("Connected to SQLite: %s", self.connection_string)
        except Exception as exc:
            raise ConnectionError(str(exc), db_type="sqlite") from exc

    def disconnect(self) -> None:
        """Close the SQLite connection."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            logger.info("Disconnected from SQLite")

    def test_connection(self) -> bool:
        """Test the connection with SELECT 1."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def get_tables(self) -> list[str]:
        """Return all table names."""
        insp = inspect(self._engine)
        return insp.get_table_names()

    def get_columns(self, table: str) -> list[dict[str, Any]]:
        """Return column metadata for a table."""
        insp = inspect(self._engine)
        columns = insp.get_columns(table)
        result: list[dict[str, Any]] = []
        for col in columns:
            result.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
            })
        return result

    def get_pk_constraint(self, table: str) -> dict[str, Any]:
        """Return primary key constraint."""
        insp = inspect(self._engine)
        pk = insp.get_pk_constraint(table)
        return {"constrained_columns": pk.get("constrained_columns", [])}

    def get_foreign_keys(self, table: str) -> list[dict[str, Any]]:
        """Return foreign key constraints."""
        insp = inspect(self._engine)
        fks = insp.get_foreign_keys(table)
        result: list[dict[str, Any]] = []
        for fk in fks:
            result.append({
                "constrained_columns": fk.get("constrained_columns", []),
                "referred_table": fk.get("referred_table", ""),
                "referred_columns": fk.get("referred_columns", []),
            })
        return result

    def get_indexes(self, table: str) -> list[dict[str, Any]]:
        """Return index metadata."""
        insp = inspect(self._engine)
        indexes = insp.get_indexes(table)
        result: list[dict[str, Any]] = []
        for idx in indexes:
            result.append({
                "name": idx.get("name", ""),
                "column_names": idx.get("column_names", []),
                "unique": idx.get("unique", False),
            })
        return result

    def get_unique_constraints(self, table: str) -> list[dict[str, Any]]:
        """Return unique constraints."""
        insp = inspect(self._engine)
        try:
            ucs = insp.get_unique_constraints(table)
        except NotImplementedError:
            # Some SQLAlchemy versions may not support this for SQLite
            ucs = []
        result: list[dict[str, Any]] = []
        for uc in ucs:
            result.append({
                "column_names": uc.get("column_names", []),
            })
        return result

    def execute_query(self, sql: str) -> list[dict[str, Any]]:
        """Execute SQL and return results as list of dicts."""
        with self._engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows: list[dict[str, Any]] = []
            for row in result:
                rows.append(dict(zip(columns, row)))
            return rows

    def get_row_count(self, table: str) -> int:
        """Return the row count for a table."""
        with self._engine.connect() as conn:
            result = conn.execute(text(f'SELECT COUNT(*) AS cnt FROM "{table}"'))
            row = result.fetchone()
            return int(row[0]) if row else 0
