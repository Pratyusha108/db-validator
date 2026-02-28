"""Connector factory for database connections."""

from __future__ import annotations

import logging

from db_validator.connectors.base import BaseConnector
from db_validator.exceptions import ConnectionError

logger = logging.getLogger(__name__)

_CONNECTOR_MAP: dict[str, str] = {
    "postgresql": "db_validator.connectors.postgresql.PostgreSQLConnector",
    "postgres": "db_validator.connectors.postgresql.PostgreSQLConnector",
    "mysql": "db_validator.connectors.mysql.MySQLConnector",
    "sqlite": "db_validator.connectors.sqlite.SQLiteConnector",
}


def get_connector(db_type: str, connection_string: str) -> BaseConnector:
    """Create and return a connector instance for the given database type.

    Args:
        db_type: Database type string ("postgresql", "mysql", "sqlite").
        connection_string: SQLAlchemy connection URL.

    Returns:
        An instance of the appropriate BaseConnector subclass.

    Raises:
        ConnectionError: If the db_type is not supported.
    """
    key = db_type.lower().strip()
    if key not in _CONNECTOR_MAP:
        raise ConnectionError(
            f"Unsupported database type '{db_type}'. "
            f"Supported: {', '.join(sorted(set(_CONNECTOR_MAP.keys())))}",
            db_type=db_type,
        )

    # Dynamic import to avoid requiring all DB drivers
    class_path = _CONNECTOR_MAP[key]
    module_path, class_name = class_path.rsplit(".", 1)

    import importlib
    module = importlib.import_module(module_path)
    connector_class = getattr(module, class_name)

    logger.info("Creating %s connector", db_type)
    return connector_class(connection_string)
