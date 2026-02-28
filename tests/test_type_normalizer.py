"""Tests for the type normalizer."""

from __future__ import annotations

import pytest

from db_validator.type_normalizer import normalize_type


class TestTypeNormalizer:
    """Type normalization test suite."""

    @pytest.mark.parametrize("raw,expected", [
        ("INTEGER", "integer"),
        ("INT", "integer"),
        ("int(11)", "integer"),
        ("INT4", "integer"),
        ("SMALLINT", "smallint"),
        ("INT2", "smallint"),
        ("BIGINT", "bigint"),
        ("INT8", "bigint"),
        ("SERIAL", "integer"),
        ("BIGSERIAL", "bigint"),
        ("VARCHAR", "varchar"),
        ("VARCHAR(255)", "varchar"),
        ("character varying", "varchar"),
        ("character varying(100)", "varchar"),
        ("CHAR", "char"),
        ("CHARACTER", "char"),
        ("TEXT", "text"),
        ("NUMERIC", "numeric"),
        ("DECIMAL", "numeric"),
        ("DECIMAL(10,2)", "numeric"),
        ("REAL", "float"),
        ("FLOAT", "float"),
        ("FLOAT4", "float"),
        ("FLOAT8", "double"),
        ("DOUBLE PRECISION", "double"),
        ("DOUBLE", "double"),
        ("BOOLEAN", "boolean"),
        ("BOOL", "boolean"),
        ("TIMESTAMP", "timestamp"),
        ("timestamp without time zone", "timestamp"),
        ("timestamp with time zone", "timestamptz"),
        ("TIMESTAMPTZ", "timestamptz"),
        ("DATE", "date"),
        ("TIME", "time"),
        ("JSON", "json"),
        ("JSONB", "jsonb"),
        ("UUID", "uuid"),
        ("BYTEA", "bytea"),
        ("BLOB", "blob"),
    ])
    def test_all_known_aliases_normalize_correctly(self, raw, expected):
        """All known type aliases should normalize to canonical forms."""
        assert normalize_type(raw) == expected

    def test_mysql_tinyint1_is_boolean(self):
        """MySQL TINYINT(1) should normalize to boolean."""
        assert normalize_type("tinyint(1)", dialect="mysql") == "boolean"

    def test_unknown_type_returns_lowered(self):
        """Unknown types should return lowered, stripped version."""
        assert normalize_type("CUSTOMTYPE") == "customtype"
        assert normalize_type("CUSTOMTYPE(100)") == "customtype"
