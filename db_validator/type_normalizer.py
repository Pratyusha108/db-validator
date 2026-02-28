"""Normalize database type strings to canonical forms across dialects."""

from __future__ import annotations

import re

# Canonical type mapping — keys are lowercased, stripped of parenthetical info.
_TYPE_MAP: dict[str, str] = {
    "character varying": "varchar",
    "varchar": "varchar",
    "character": "char",
    "char": "char",
    "text": "text",
    "integer": "integer",
    "int": "integer",
    "int4": "integer",
    "int2": "smallint",
    "int8": "bigint",
    "smallint": "smallint",
    "bigint": "bigint",
    "serial": "integer",
    "bigserial": "bigint",
    "numeric": "numeric",
    "decimal": "numeric",
    "real": "float",
    "float": "float",
    "float4": "float",
    "float8": "double",
    "double precision": "double",
    "double": "double",
    "boolean": "boolean",
    "bool": "boolean",
    "tinyint(1)": "boolean",
    "timestamp": "timestamp",
    "timestamp without time zone": "timestamp",
    "timestamp with time zone": "timestamptz",
    "timestamptz": "timestamptz",
    "date": "date",
    "time": "time",
    "json": "json",
    "jsonb": "jsonb",
    "uuid": "uuid",
    "bytea": "bytea",
    "blob": "blob",
    "mediumtext": "text",
    "longtext": "text",
    "tinytext": "text",
    "tinyint": "smallint",
    "mediumint": "integer",
}

# Pattern to strip parenthetical info, e.g. "varchar(255)" → "varchar"
_PAREN_RE = re.compile(r"\(.*\)")


def normalize_type(raw_type: str, dialect: str = "generic") -> str:
    """Normalize a raw database column type to a canonical string.

    Args:
        raw_type: The raw type string from the database (e.g. "INT(11)",
            "character varying(255)", "TIMESTAMP WITH TIME ZONE").
        dialect: The database dialect ("postgresql", "mysql", "sqlite", "generic").

    Returns:
        A canonical lowercase type string (e.g. "integer", "varchar", "timestamptz").
        If the type is not recognized, the lowered/stripped version is returned as-is.
    """
    cleaned = raw_type.strip().lower()

    # Special case: tinyint(1) in MySQL means boolean — check before stripping parens
    if cleaned == "tinyint(1)" and dialect in ("mysql", "generic"):
        return "boolean"

    # Try the full string first (handles multi-word types like "double precision")
    if cleaned in _TYPE_MAP:
        return _TYPE_MAP[cleaned]

    # Strip parenthetical info and try again
    stripped = _PAREN_RE.sub("", cleaned).strip()
    if stripped in _TYPE_MAP:
        return _TYPE_MAP[stripped]

    # Return cleaned form as-is when unrecognized
    return stripped
