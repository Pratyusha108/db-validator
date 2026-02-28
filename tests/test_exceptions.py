"""Tests for custom exception classes."""

from __future__ import annotations

from db_validator.exceptions import ConfigError, ConnectionError, ValidationError


class TestConfigError:
    """ConfigError test suite."""

    def test_with_field(self):
        err = ConfigError("bad value", field="database.type")
        assert err.field == "database.type"
        assert err.detail == "bad value"
        assert "database.type" in str(err)
        assert "bad value" in str(err)

    def test_without_field(self):
        err = ConfigError("something broke")
        assert err.field is None
        assert err.detail == "something broke"
        assert "Configuration error:" in str(err)


class TestConnectionError:
    """ConnectionError test suite."""

    def test_with_db_type(self):
        err = ConnectionError("timeout", db_type="postgresql")
        assert err.db_type == "postgresql"
        assert err.detail == "timeout"
        assert "postgresql" in str(err)
        assert "timeout" in str(err)

    def test_without_db_type(self):
        err = ConnectionError("refused")
        assert err.db_type is None
        assert err.detail == "refused"
        assert "Connection error:" in str(err)


class TestValidationError:
    """ValidationError test suite."""

    def test_with_check(self):
        err = ValidationError("not_null failed", check="not_null")
        assert err.check == "not_null"
        assert err.detail == "not_null failed"
        assert "not_null" in str(err)

    def test_without_check(self):
        err = ValidationError("general failure")
        assert err.check is None
        assert err.detail == "general failure"
        assert "Validation error:" in str(err)
