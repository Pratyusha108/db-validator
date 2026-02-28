"""Abstract base class for database connectors."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger(__name__)


class BaseConnector(ABC):
    """Abstract base class for all database connectors.

    Subclasses must implement every abstract method to provide
    dialect-specific database introspection and query execution.
    """

    def __init__(self, connection_string: str) -> None:
        """Initialize the connector.

        Args:
            connection_string: SQLAlchemy connection URL.
        """
        self.connection_string = connection_string
        self._engine: Any = None
        self._dialect: str = "generic"

    @property
    def dialect(self) -> str:
        """Return the dialect name (postgresql, mysql, sqlite)."""
        return self._dialect

    @abstractmethod
    def connect(self) -> None:
        """Establish a connection to the database.

        Raises:
            db_validator.exceptions.ConnectionError: If connection fails.
        """

    @abstractmethod
    def disconnect(self) -> None:
        """Close the database connection and dispose engine."""

    @abstractmethod
    def test_connection(self) -> bool:
        """Test the database connection with a simple query (SELECT 1).

        Returns:
            True if the connection is alive.
        """

    @abstractmethod
    def get_tables(self) -> list[str]:
        """Return a list of all table names in the database/schema.

        Returns:
            List of table name strings.
        """

    @abstractmethod
    def get_columns(self, table: str) -> list[dict[str, Any]]:
        """Return column metadata for a table.

        Args:
            table: Table name.

        Returns:
            List of dicts with keys: name, type, nullable.
        """

    @abstractmethod
    def get_pk_constraint(self, table: str) -> dict[str, Any]:
        """Return primary key constraint info for a table.

        Args:
            table: Table name.

        Returns:
            Dict with key 'constrained_columns' → list of column names.
        """

    @abstractmethod
    def get_foreign_keys(self, table: str) -> list[dict[str, Any]]:
        """Return foreign key constraints for a table.

        Args:
            table: Table name.

        Returns:
            List of dicts with keys: constrained_columns, referred_table, referred_columns.
        """

    @abstractmethod
    def get_indexes(self, table: str) -> list[dict[str, Any]]:
        """Return index metadata for a table.

        Args:
            table: Table name.

        Returns:
            List of dicts with keys: name, column_names, unique.
        """

    @abstractmethod
    def get_unique_constraints(self, table: str) -> list[dict[str, Any]]:
        """Return unique constraints for a table.

        Args:
            table: Table name.

        Returns:
            List of dicts with key 'column_names' → list of column names.
        """

    @abstractmethod
    def execute_query(self, sql: str) -> list[dict[str, Any]]:
        """Execute a SQL query and return results as list of dicts.

        Args:
            sql: The SQL query to execute.

        Returns:
            List of row dicts.
        """

    @abstractmethod
    def get_row_count(self, table: str) -> int:
        """Return the row count for a table.

        Args:
            table: Table name.

        Returns:
            Integer row count.
        """

    def __enter__(self) -> BaseConnector:
        """Context manager entry: connect."""
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit: disconnect."""
        self.disconnect()
