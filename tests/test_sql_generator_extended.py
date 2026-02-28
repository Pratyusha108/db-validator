"""Extended tests for the SQL generator module."""

from __future__ import annotations

import pytest

from db_validator.sql_generator import (
    allowed_values_check,
    allowed_values_sample,
    freshness_check,
    not_null_check,
    not_null_sample,
    orphan_check,
    orphan_count,
    cardinality_check,
    temporal_check,
    quote_identifier,
    range_check,
    range_sample,
    regex_check,
    regex_sample,
    row_count_check,
    string_length_check,
    string_length_sample,
    uniqueness_check,
    validate_identifiers,
)


class TestQuoteIdentifier:
    """Test dialect-specific identifier quoting."""

    def test_mysql_backticks(self):
        assert quote_identifier("users", "mysql") == "`users`"

    def test_postgresql_double_quotes(self):
        assert quote_identifier("users", "postgresql") == '"users"'

    def test_sqlite_double_quotes(self):
        assert quote_identifier("users", "sqlite") == '"users"'

    def test_unknown_dialect_uses_double_quotes(self):
        assert quote_identifier("col", "oracle") == '"col"'


class TestValidateIdentifiers:
    """Test identifier validation."""

    def test_valid_identifiers(self):
        validate_identifiers(["id", "email"], {"id", "email", "name"})

    def test_invalid_identifier_raises(self):
        with pytest.raises(ValueError, match="not_real"):
            validate_identifiers(["id", "not_real"], {"id", "email"})

    def test_empty_identifiers(self):
        validate_identifiers([], {"id", "email"})


class TestRegexDialects:
    """Test regex SQL generation across dialects."""

    def test_postgresql_regex_operator(self):
        sql, _ = regex_check("users", "email", r"^[a-z]", "postgresql")
        assert "~" in sql
        assert "REGEXP" not in sql

    def test_mysql_regexp_operator(self):
        sql, _ = regex_check("users", "email", r"^[a-z]", "mysql")
        assert "REGEXP" in sql
        assert "`users`" in sql
        assert "`email`" in sql

    def test_sqlite_regexp_function(self):
        sql, _ = regex_check("users", "email", r"^[a-z]", "sqlite")
        assert "regexp(" in sql

    def test_postgresql_regex_sample(self):
        sql, _ = regex_sample("users", "email", r"^[a-z]", "postgresql", limit=3)
        assert "~" in sql
        assert "LIMIT 3" in sql

    def test_mysql_regex_sample(self):
        sql, _ = regex_sample("users", "email", r"^[a-z]", "mysql", limit=3)
        assert "REGEXP" in sql
        assert "LIMIT 3" in sql


class TestRangeEdgeCases:
    """Test range check edge cases."""

    def test_min_only(self):
        sql, _ = range_check("t", "c", "sqlite", min_val=0)
        assert '"c" < 0' in sql
        assert ">" not in sql

    def test_max_only(self):
        sql, _ = range_check("t", "c", "sqlite", max_val=100)
        assert '"c" > 100' in sql
        assert "<" not in sql

    def test_both_none(self):
        sql, _ = range_check("t", "c", "sqlite")
        assert "1=0" in sql

    def test_both_provided(self):
        sql, _ = range_check("t", "c", "sqlite", min_val=0, max_val=100)
        assert '"c" < 0' in sql
        assert '"c" > 100' in sql

    def test_range_sample_min_only(self):
        sql, _ = range_sample("t", "c", "sqlite", min_val=0, limit=3)
        assert "LIMIT 3" in sql


class TestMySQLQuoting:
    """Test MySQL-specific SQL quoting in various generators."""

    def test_not_null_mysql(self):
        sql, _ = not_null_check("users", "email", "mysql")
        assert "`users`" in sql
        assert "`email`" in sql

    def test_uniqueness_mysql(self):
        sql, _ = uniqueness_check("users", "email", "mysql")
        assert "`users`" in sql

    def test_row_count_mysql(self):
        sql, _ = row_count_check("users", "mysql")
        assert "`users`" in sql

    def test_freshness_mysql(self):
        sql, _ = freshness_check("users", "created_at", "mysql")
        assert "`users`" in sql
        assert "`created_at`" in sql

    def test_allowed_values_mysql(self):
        sql, _ = allowed_values_check("users", "status", ["a", "b"], "mysql")
        assert "`users`" in sql
        assert "'a'" in sql

    def test_string_length_mysql(self):
        sql, _ = string_length_check("users", "name", 255, "mysql")
        assert "`users`" in sql
        assert "LENGTH" in sql


class TestIntegritySQLGenerators:
    """Test integrity-related SQL generators."""

    def test_orphan_check_mysql(self):
        sql, _ = orphan_check("orders", "user_id", "users", "id", "mysql")
        assert "`orders`" in sql
        assert "`users`" in sql
        assert "LEFT JOIN" in sql

    def test_orphan_count_mysql(self):
        sql, _ = orphan_count("orders", "user_id", "users", "id", "mysql")
        assert "COUNT(*)" in sql

    def test_cardinality_mysql(self):
        sql, _ = cardinality_check("users", "id", "orders", "user_id", 2, "mysql")
        assert "`users`" in sql
        assert "HAVING COUNT" in sql

    def test_temporal_check_mysql(self):
        sql, _ = temporal_check(
            "orders", "created_at", "users", "created_at",
            "user_id", "id", "mysql"
        )
        assert "`orders`" in sql
        assert "JOIN" in sql

    def test_not_null_sample_postgresql(self):
        sql, _ = not_null_sample("users", "email", "postgresql", limit=10)
        assert '"users"' in sql
        assert "LIMIT 10" in sql

    def test_allowed_values_sample_postgresql(self):
        sql, _ = allowed_values_sample("t", "c", ["x", "y"], "postgresql", limit=2)
        assert "LIMIT 2" in sql

    def test_string_length_sample_postgresql(self):
        sql, _ = string_length_sample("t", "c", 50, "postgresql", limit=3)
        assert "LIMIT 3" in sql
        assert "LENGTH" in sql
