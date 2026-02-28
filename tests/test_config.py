"""Tests for the configuration loader."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from db_validator.config import load_config
from db_validator.exceptions import ConfigError


class TestConfigLoader:
    """Configuration loading test suite."""

    def test_valid_yaml_loads(self, tmp_path):
        """A valid YAML config should load without errors."""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("""
database:
  type: sqlite
  connection_string: "sqlite:///test.db"

settings:
  max_sample_failures: 3
  categories:
    - schema

schema:
  - name: test_table
    columns:
      - name: id
        type: integer
        nullable: false
    primary_key: [id]
""", encoding="utf-8")

        config = load_config(config_file)
        assert config.database.type == "sqlite"
        assert config.database.connection_string == "sqlite:///test.db"
        assert len(config.schema_tables) == 1
        assert config.schema_tables[0].name == "test_table"
        assert config.settings.max_sample_failures == 3

    def test_env_var_expansion(self, tmp_path, monkeypatch):
        """Environment variables in ${VAR} form should be expanded."""
        monkeypatch.setenv("TEST_DB_CONN", "sqlite:///expanded.db")
        config_file = tmp_path / "config.yaml"
        config_file.write_text("""
database:
  type: sqlite
  connection_string: "${TEST_DB_CONN}"
""", encoding="utf-8")

        config = load_config(config_file)
        assert config.database.connection_string == "sqlite:///expanded.db"

    def test_missing_env_var_raises(self, tmp_path, monkeypatch):
        """References to undefined env vars should raise ConfigError."""
        monkeypatch.delenv("DEFINITELY_NOT_SET_12345", raising=False)
        config_file = tmp_path / "config.yaml"
        config_file.write_text("""
database:
  type: sqlite
  connection_string: "${DEFINITELY_NOT_SET_12345}"
""", encoding="utf-8")

        with pytest.raises(ConfigError, match="DEFINITELY_NOT_SET_12345"):
            load_config(config_file)

    def test_malformed_yaml_raises(self, tmp_path):
        """Malformed YAML should raise ConfigError."""
        config_file = tmp_path / "bad.yaml"
        config_file.write_text("""
database:
  type: sqlite
  connection_string: "test"
  broken: [
    unclosed bracket
""", encoding="utf-8")

        with pytest.raises(ConfigError, match="Malformed YAML"):
            load_config(config_file)

    def test_missing_required_fields(self, tmp_path):
        """Missing required fields should raise ConfigError."""
        # Missing database section
        config_file = tmp_path / "config.yaml"
        config_file.write_text("""
settings:
  max_sample_failures: 5
""", encoding="utf-8")

        with pytest.raises(ConfigError, match="database"):
            load_config(config_file)

        # Missing connection_string
        config_file.write_text("""
database:
  type: sqlite
""", encoding="utf-8")

        with pytest.raises(ConfigError, match="connection_string"):
            load_config(config_file)
