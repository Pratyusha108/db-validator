"""Generate validation SQL statements with proper identifier quoting per dialect."""

from __future__ import annotations

import logging
from typing import Any, Sequence

logger = logging.getLogger(__name__)


def quote_identifier(name: str, dialect: str) -> str:
    """Quote a SQL identifier for the given dialect.

    Args:
        name: The identifier (table or column name) to quote.
        dialect: The database dialect ("postgresql", "mysql", "sqlite").

    Returns:
        Properly quoted identifier string.
    """
    if dialect == "mysql":
        return f"`{name}`"
    # PostgreSQL and SQLite both use double-quotes
    return f'"{name}"'


def _qi(name: str, dialect: str) -> str:
    """Shorthand for quote_identifier."""
    return quote_identifier(name, dialect)


def validate_identifiers(
    identifiers: Sequence[str], allowed: set[str]
) -> None:
    """Validate that all identifiers exist in the allowed set.

    Args:
        identifiers: Identifiers to validate.
        allowed: Set of known-good identifiers from schema introspection.

    Raises:
        ValueError: If any identifier is not in the allowed set.
    """
    for ident in identifiers:
        if ident not in allowed:
            raise ValueError(
                f"Identifier '{ident}' not found in schema. "
                f"Available: {sorted(allowed)}"
            )


# ---------------------------------------------------------------------------
# Not-null check
# ---------------------------------------------------------------------------

def not_null_check(
    table: str, column: str, dialect: str
) -> tuple[str, str]:
    """Generate SQL to count NULL values in a column.

    Returns:
        Tuple of (sql, description).
    """
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE {c} IS NULL"
    desc = f"Count NULLs in {table}.{column}"
    return sql, desc


def not_null_sample(
    table: str, column: str, dialect: str, limit: int = 5
) -> tuple[str, str]:
    """Generate SQL to sample rows where the column is NULL."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = f"SELECT * FROM {t} WHERE {c} IS NULL LIMIT {limit}"
    desc = f"Sample NULLs in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Uniqueness check
# ---------------------------------------------------------------------------

def uniqueness_check(
    table: str, column: str, dialect: str
) -> tuple[str, str]:
    """Generate SQL to find duplicate values in a column."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = (
        f"SELECT {c}, COUNT(*) AS cnt FROM {t} "
        f"GROUP BY {c} HAVING COUNT(*) > 1"
    )
    desc = f"Find duplicates in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Range check
# ---------------------------------------------------------------------------

def range_check(
    table: str,
    column: str,
    dialect: str,
    min_val: Any | None = None,
    max_val: Any | None = None,
) -> tuple[str, str]:
    """Generate SQL to count values outside the expected range."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    conditions: list[str] = []
    if min_val is not None:
        conditions.append(f"{c} < {min_val}")
    if max_val is not None:
        conditions.append(f"{c} > {max_val}")
    where = " OR ".join(conditions) if conditions else "1=0"
    sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE {where}"
    desc = f"Count out-of-range values in {table}.{column}"
    return sql, desc


def range_sample(
    table: str,
    column: str,
    dialect: str,
    min_val: Any | None = None,
    max_val: Any | None = None,
    limit: int = 5,
) -> tuple[str, str]:
    """Generate SQL to sample rows outside the expected range."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    conditions: list[str] = []
    if min_val is not None:
        conditions.append(f"{c} < {min_val}")
    if max_val is not None:
        conditions.append(f"{c} > {max_val}")
    where = " OR ".join(conditions) if conditions else "1=0"
    sql = f"SELECT * FROM {t} WHERE {where} LIMIT {limit}"
    desc = f"Sample out-of-range rows in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Regex check
# ---------------------------------------------------------------------------

def regex_check(
    table: str, column: str, pattern: str, dialect: str
) -> tuple[str, str]:
    """Generate SQL to count values not matching a regex pattern."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    if dialect == "postgresql":
        sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE NOT ({c} ~ '{pattern}')"
    elif dialect == "mysql":
        sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE NOT ({c} REGEXP '{pattern}')"
    else:
        # SQLite: handled in Python via registered function
        sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE NOT regexp('{pattern}', {c})"
    desc = f"Count regex mismatches in {table}.{column}"
    return sql, desc


def regex_sample(
    table: str, column: str, pattern: str, dialect: str, limit: int = 5
) -> tuple[str, str]:
    """Generate SQL to sample rows not matching a regex pattern."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    if dialect == "postgresql":
        sql = f"SELECT * FROM {t} WHERE NOT ({c} ~ '{pattern}') LIMIT {limit}"
    elif dialect == "mysql":
        sql = f"SELECT * FROM {t} WHERE NOT ({c} REGEXP '{pattern}') LIMIT {limit}"
    else:
        sql = f"SELECT * FROM {t} WHERE NOT regexp('{pattern}', {c}) LIMIT {limit}"
    desc = f"Sample regex mismatches in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Row count check
# ---------------------------------------------------------------------------

def row_count_check(table: str, dialect: str) -> tuple[str, str]:
    """Generate SQL to get the row count of a table."""
    t = _qi(table, dialect)
    sql = f"SELECT COUNT(*) AS cnt FROM {t}"
    desc = f"Row count of {table}"
    return sql, desc


# ---------------------------------------------------------------------------
# Freshness check
# ---------------------------------------------------------------------------

def freshness_check(
    table: str, column: str, dialect: str
) -> tuple[str, str]:
    """Generate SQL to get the most recent timestamp in a column."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = f"SELECT MAX({c}) AS max_ts FROM {t}"
    desc = f"Most recent value in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Allowed values check
# ---------------------------------------------------------------------------

def allowed_values_check(
    table: str,
    column: str,
    values: Sequence[str],
    dialect: str,
) -> tuple[str, str]:
    """Generate SQL to count values not in the allowed set."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    quoted = ", ".join(f"'{v}'" for v in values)
    sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE {c} NOT IN ({quoted})"
    desc = f"Count disallowed values in {table}.{column}"
    return sql, desc


def allowed_values_sample(
    table: str,
    column: str,
    values: Sequence[str],
    dialect: str,
    limit: int = 5,
) -> tuple[str, str]:
    """Generate SQL to sample rows with disallowed values."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    quoted = ", ".join(f"'{v}'" for v in values)
    sql = f"SELECT * FROM {t} WHERE {c} NOT IN ({quoted}) LIMIT {limit}"
    desc = f"Sample disallowed values in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# String length check
# ---------------------------------------------------------------------------

def string_length_check(
    table: str, column: str, max_length: int, dialect: str
) -> tuple[str, str]:
    """Generate SQL to count values exceeding maximum string length."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = f"SELECT COUNT(*) AS cnt FROM {t} WHERE LENGTH({c}) > {max_length}"
    desc = f"Count over-length strings in {table}.{column}"
    return sql, desc


def string_length_sample(
    table: str, column: str, max_length: int, dialect: str, limit: int = 5
) -> tuple[str, str]:
    """Generate SQL to sample rows exceeding maximum string length."""
    t = _qi(table, dialect)
    c = _qi(column, dialect)
    sql = f"SELECT * FROM {t} WHERE LENGTH({c}) > {max_length} LIMIT {limit}"
    desc = f"Sample over-length strings in {table}.{column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Referential integrity (orphan detection)
# ---------------------------------------------------------------------------

def orphan_check(
    child_table: str,
    child_column: str,
    parent_table: str,
    parent_column: str,
    dialect: str,
) -> tuple[str, str]:
    """Generate SQL to detect orphaned foreign key references."""
    ct = _qi(child_table, dialect)
    cc = _qi(child_column, dialect)
    pt = _qi(parent_table, dialect)
    pc = _qi(parent_column, dialect)
    sql = (
        f"SELECT {ct}.* FROM {ct} "
        f"LEFT JOIN {pt} ON {ct}.{cc} = {pt}.{pc} "
        f"WHERE {pt}.{pc} IS NULL AND {ct}.{cc} IS NOT NULL"
    )
    desc = f"Orphan rows: {child_table}.{child_column} → {parent_table}.{parent_column}"
    return sql, desc


def orphan_count(
    child_table: str,
    child_column: str,
    parent_table: str,
    parent_column: str,
    dialect: str,
) -> tuple[str, str]:
    """Generate SQL to count orphaned foreign key references."""
    ct = _qi(child_table, dialect)
    cc = _qi(child_column, dialect)
    pt = _qi(parent_table, dialect)
    pc = _qi(parent_column, dialect)
    sql = (
        f"SELECT COUNT(*) AS cnt FROM {ct} "
        f"LEFT JOIN {pt} ON {ct}.{cc} = {pt}.{pc} "
        f"WHERE {pt}.{pc} IS NULL AND {ct}.{cc} IS NOT NULL"
    )
    desc = f"Count orphans: {child_table}.{child_column} → {parent_table}.{parent_column}"
    return sql, desc


# ---------------------------------------------------------------------------
# Cardinality check
# ---------------------------------------------------------------------------

def cardinality_check(
    parent_table: str,
    parent_column: str,
    child_table: str,
    child_column: str,
    min_children: int,
    dialect: str,
) -> tuple[str, str]:
    """Generate SQL to find parents with fewer than min_children."""
    pt = _qi(parent_table, dialect)
    pc = _qi(parent_column, dialect)
    ct = _qi(child_table, dialect)
    cc = _qi(child_column, dialect)
    sql = (
        f"SELECT {pt}.{pc}, COUNT({ct}.{cc}) AS child_count "
        f"FROM {pt} "
        f"LEFT JOIN {ct} ON {pt}.{pc} = {ct}.{cc} "
        f"GROUP BY {pt}.{pc} "
        f"HAVING COUNT({ct}.{cc}) < {min_children}"
    )
    desc = (
        f"Parents in {parent_table} with fewer than "
        f"{min_children} children in {child_table}"
    )
    return sql, desc


# ---------------------------------------------------------------------------
# Temporal consistency
# ---------------------------------------------------------------------------

def temporal_check(
    child_table: str,
    child_ts_column: str,
    parent_table: str,
    parent_ts_column: str,
    join_child_col: str,
    join_parent_col: str,
    dialect: str,
) -> tuple[str, str]:
    """Generate SQL to find rows where child timestamp < parent timestamp."""
    ct = _qi(child_table, dialect)
    ctc = _qi(child_ts_column, dialect)
    pt = _qi(parent_table, dialect)
    ptc = _qi(parent_ts_column, dialect)
    jcc = _qi(join_child_col, dialect)
    jpc = _qi(join_parent_col, dialect)
    sql = (
        f"SELECT {ct}.*, {pt}.{ptc} AS parent_ts "
        f"FROM {ct} "
        f"JOIN {pt} ON {ct}.{jcc} = {pt}.{jpc} "
        f"WHERE {ct}.{ctc} < {pt}.{ptc}"
    )
    desc = (
        f"Temporal anomaly: {child_table}.{child_ts_column} "
        f"< {parent_table}.{parent_ts_column}"
    )
    return sql, desc
