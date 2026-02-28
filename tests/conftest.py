"""Pytest fixtures: good_db and bad_db with SQLite in-memory databases."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text

from db_validator.config import (
    ColumnConfig,
    DataQualityRule,
    DataQualityTableConfig,
    DatabaseConfig,
    IntegrityCheck,
    SchemaTableConfig,
    SettingsConfig,
    ValidatorConfig,
)
from db_validator.connectors.sqlite import SQLiteConnector


# ---------------------------------------------------------------------------
# good_db: clean schema, correct data, all constraints satisfied
# ---------------------------------------------------------------------------

@pytest.fixture
def good_db():
    """Create a clean SQLite in-memory database with correct schema and data.

    Tables: users, orders, order_items, products.
    10 users, 20 orders, 50 order_items, 15 products — all constraints met.
    """
    connector = SQLiteConnector("sqlite:///:memory:")
    connector.connect()

    # Create tables with proper constraints
    stmts = [
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            email VARCHAR(255) NOT NULL UNIQUE,
            status VARCHAR(50) NOT NULL,
            created_at TIMESTAMP NOT NULL
        )
        """,
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            price DECIMAL(10, 2) NOT NULL
        )
        """,
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            total_amount DECIMAL(10, 2) NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """,
        """
        CREATE TABLE order_items (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER,
            quantity INTEGER NOT NULL,
            unit_price DECIMAL(10, 2) NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
        """,
        "CREATE INDEX idx_orders_user_id ON orders(user_id)",
        "CREATE INDEX idx_order_items_order_id ON order_items(order_id)",
    ]
    with connector._engine.connect() as conn:
        for stmt in stmts:
            conn.execute(text(stmt))

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        # Insert 10 users
        for i in range(1, 11):
            conn.execute(text(
                "INSERT INTO users (id, email, status, created_at) "
                "VALUES (:id, :email, :status, :ts)"
            ), {"id": i, "email": f"user{i}@example.com", "status": "active", "ts": now})

        # Insert 15 products
        for i in range(1, 16):
            conn.execute(text(
                "INSERT INTO products (id, name, price) VALUES (:id, :name, :price)"
            ), {"id": i, "name": f"Product {i}", "price": round(9.99 + i, 2)})

        # Insert 20 orders (2 per user)
        for i in range(1, 21):
            user_id = ((i - 1) % 10) + 1
            conn.execute(text(
                "INSERT INTO orders (id, user_id, total_amount) VALUES (:id, :uid, :amt)"
            ), {"id": i, "uid": user_id, "amt": round(25.0 + i * 1.5, 2)})

        # Insert 50 order_items (~2-3 per order)
        item_id = 1
        for order_id in range(1, 21):
            items_count = 2 if order_id <= 10 else 3
            for j in range(items_count):
                product_id = ((item_id - 1) % 15) + 1
                conn.execute(text(
                    "INSERT INTO order_items (id, order_id, product_id, quantity, unit_price) "
                    "VALUES (:id, :oid, :pid, :qty, :price)"
                ), {
                    "id": item_id, "oid": order_id,
                    "pid": product_id, "qty": j + 1,
                    "price": round(9.99 + product_id, 2),
                })
                item_id += 1

        conn.commit()

    yield connector
    connector.disconnect()


# ---------------------------------------------------------------------------
# bad_db: wrong types, missing columns, NULL data, dupes, orphans
# ---------------------------------------------------------------------------

@pytest.fixture
def bad_db():
    """Create a SQLite in-memory database with deliberate problems.

    Missing columns (created_at), wrong types (TEXT vs VARCHAR),
    missing constraints, NULL emails, duplicate emails,
    orphan order.user_id=999, negative total_amount,
    stale timestamps (30 days old).
    """
    connector = SQLiteConnector("sqlite:///:memory:")
    connector.connect()

    stmts = [
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            email TEXT,
            status TEXT
        )
        """,
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            total_amount REAL
        )
        """,
    ]
    with connector._engine.connect() as conn:
        for stmt in stmts:
            conn.execute(text(stmt))

        stale_ts = (
            datetime.now(timezone.utc) - timedelta(days=30)
        ).strftime("%Y-%m-%d %H:%M:%S")

        # Insert users with problems
        conn.execute(text(
            "INSERT INTO users (id, email, status) VALUES (1, 'dup@example.com', 'active')"
        ))
        conn.execute(text(
            "INSERT INTO users (id, email, status) VALUES (2, 'dup@example.com', 'inactive')"
        ))
        conn.execute(text(
            "INSERT INTO users (id, email, status) VALUES (3, NULL, 'active')"
        ))

        # Insert orders with problems
        conn.execute(text(
            "INSERT INTO orders (id, user_id, total_amount) VALUES (1, 1, 50.00)"
        ))
        conn.execute(text(
            "INSERT INTO orders (id, user_id, total_amount) VALUES (2, 999, -10.00)"
        ))

        conn.commit()

    yield connector
    connector.disconnect()


# ---------------------------------------------------------------------------
# Config fixtures matching good_db expectations
# ---------------------------------------------------------------------------

@pytest.fixture
def good_config():
    """Config that matches the good_db schema and data expectations."""
    return ValidatorConfig(
        database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
        settings=SettingsConfig(
            max_sample_failures=5,
            query_timeout_seconds=30,
            continue_on_error=True,
            categories=["schema", "data_quality", "integrity"],
        ),
        schema_tables=[
            # Note: SQLite reports INTEGER PRIMARY KEY as nullable=True
            # and column-level UNIQUE as autoindexes not visible via inspection.
            SchemaTableConfig(
                name="users",
                columns=[
                    ColumnConfig(name="id", type="integer", nullable=True),
                    ColumnConfig(name="email", type="varchar", nullable=False),
                    ColumnConfig(name="status", type="varchar", nullable=False),
                    ColumnConfig(name="created_at", type="timestamp", nullable=False),
                ],
                primary_key=["id"],
                foreign_keys=[],
                indexes=[],
                unique_constraints=[],
            ),
            SchemaTableConfig(
                name="orders",
                columns=[
                    ColumnConfig(name="id", type="integer", nullable=True),
                    ColumnConfig(name="user_id", type="integer", nullable=False),
                    ColumnConfig(name="total_amount", type="numeric", nullable=False),
                ],
                primary_key=["id"],
                foreign_keys=[{
                    "columns": ["user_id"],
                    "referred_table": "users",
                    "referred_columns": ["id"],
                }],
                indexes=[{"columns": ["user_id"]}],
            ),
            SchemaTableConfig(
                name="order_items",
                columns=[
                    ColumnConfig(name="id", type="integer", nullable=True),
                    ColumnConfig(name="order_id", type="integer", nullable=False),
                    ColumnConfig(name="product_id", type="integer", nullable=True),
                    ColumnConfig(name="quantity", type="integer", nullable=False),
                    ColumnConfig(name="unit_price", type="numeric", nullable=False),
                ],
                primary_key=["id"],
                foreign_keys=[
                    {
                        "columns": ["order_id"],
                        "referred_table": "orders",
                        "referred_columns": ["id"],
                    },
                    {
                        "columns": ["product_id"],
                        "referred_table": "products",
                        "referred_columns": ["id"],
                    },
                ],
                indexes=[{"columns": ["order_id"]}],
            ),
            SchemaTableConfig(
                name="products",
                columns=[
                    ColumnConfig(name="id", type="integer", nullable=True),
                    ColumnConfig(name="name", type="varchar", nullable=False),
                    ColumnConfig(name="price", type="numeric", nullable=False),
                ],
                primary_key=["id"],
            ),
        ],
        data_quality=[
            DataQualityTableConfig(
                table="users",
                rules=[
                    DataQualityRule(type="not_null", column="email", severity="critical"),
                    DataQualityRule(type="unique", column="email", severity="critical"),
                    DataQualityRule(type="row_count", min=1, max=100, severity="warning"),
                    DataQualityRule(
                        type="allowed_values", column="status",
                        values=["active", "inactive", "suspended"],
                        severity="warning",
                    ),
                ],
            ),
            DataQualityTableConfig(
                table="orders",
                rules=[
                    DataQualityRule(
                        type="range", column="total_amount", min=0, severity="critical"
                    ),
                    DataQualityRule(type="not_null", column="user_id", severity="critical"),
                ],
            ),
        ],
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


@pytest.fixture
def bad_config():
    """Config that expects the good schema but validates against bad_db."""
    return ValidatorConfig(
        database=DatabaseConfig(type="sqlite", connection_string="sqlite:///:memory:"),
        settings=SettingsConfig(
            max_sample_failures=5,
            query_timeout_seconds=30,
            continue_on_error=True,
            categories=["schema", "data_quality", "integrity"],
        ),
        schema_tables=[
            SchemaTableConfig(
                name="users",
                columns=[
                    ColumnConfig(name="id", type="integer", nullable=False),
                    ColumnConfig(name="email", type="varchar", nullable=False),
                    ColumnConfig(name="status", type="varchar", nullable=False),
                    ColumnConfig(name="created_at", type="timestamp", nullable=False),
                ],
                primary_key=["id"],
            ),
        ],
        data_quality=[
            DataQualityTableConfig(
                table="users",
                rules=[
                    DataQualityRule(type="not_null", column="email", severity="critical"),
                    DataQualityRule(type="unique", column="email", severity="critical"),
                ],
            ),
            DataQualityTableConfig(
                table="orders",
                rules=[
                    DataQualityRule(
                        type="range", column="total_amount", min=0, severity="critical"
                    ),
                ],
            ),
        ],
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
