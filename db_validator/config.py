"""YAML configuration loader with environment variable expansion and validation."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from db_validator.exceptions import ConfigError

logger = logging.getLogger(__name__)

_ENV_VAR_RE = re.compile(r"\$\{(\w+)\}")


# ---------------------------------------------------------------------------
# Dataclass definitions
# ---------------------------------------------------------------------------

@dataclass
class ColumnConfig:
    """Expected column definition."""

    name: str
    type: str
    nullable: bool = True


@dataclass
class SchemaTableConfig:
    """Expected schema for a single table."""

    name: str
    columns: list[ColumnConfig] = field(default_factory=list)
    primary_key: list[str] = field(default_factory=list)
    foreign_keys: list[dict[str, str]] = field(default_factory=list)
    indexes: list[dict[str, Any]] = field(default_factory=list)
    unique_constraints: list[list[str]] = field(default_factory=list)


@dataclass
class DataQualityRule:
    """A single data quality rule for a table."""

    type: str  # not_null, unique, range, regex, row_count, freshness, allowed_values, string_length, custom_sql
    column: str | None = None
    min: float | None = None
    max: float | None = None
    pattern: str | None = None
    max_age_hours: float | None = None
    values: list[str] | None = None
    max_length: int | None = None
    sql: str | None = None
    description: str | None = None
    severity: str = "critical"


@dataclass
class DataQualityTableConfig:
    """Data quality rules for a single table."""

    table: str
    rules: list[DataQualityRule] = field(default_factory=list)


@dataclass
class IntegrityCheck:
    """A single referential integrity check."""

    type: str  # referential, row_count_match, cardinality, temporal
    # referential / cardinality
    child_table: str | None = None
    child_column: str | None = None
    parent_table: str | None = None
    parent_column: str | None = None
    # row_count_match
    table_a: str | None = None
    table_b: str | None = None
    tolerance_percent: float = 0.0
    # cardinality
    min_children: int = 1
    # temporal
    child_ts_column: str | None = None
    parent_ts_column: str | None = None
    join_child_col: str | None = None
    join_parent_col: str | None = None
    severity: str = "critical"
    description: str | None = None


@dataclass
class DatabaseConfig:
    """Database connection configuration."""

    type: str  # postgresql, mysql, sqlite
    connection_string: str


@dataclass
class SettingsConfig:
    """Global settings for the validation run."""

    max_sample_failures: int = 5
    query_timeout_seconds: int = 30
    continue_on_error: bool = True
    categories: list[str] = field(
        default_factory=lambda: ["schema", "data_quality", "integrity"]
    )


@dataclass
class ValidatorConfig:
    """Top-level configuration object."""

    database: DatabaseConfig
    settings: SettingsConfig = field(default_factory=SettingsConfig)
    schema_tables: list[SchemaTableConfig] = field(default_factory=list)
    data_quality: list[DataQualityTableConfig] = field(default_factory=list)
    integrity: list[IntegrityCheck] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _expand_env_vars(value: Any) -> Any:
    """Recursively expand ${VAR_NAME} references in string values."""
    if isinstance(value, str):
        def _replace(match: re.Match[str]) -> str:
            var_name = match.group(1)
            env_val = os.environ.get(var_name)
            if env_val is None:
                raise ConfigError(
                    f"Environment variable '{var_name}' is not set. "
                    f"Set it or replace ${{{{var_name}}}} in your config.",
                    field=var_name,
                )
            return env_val

        return _ENV_VAR_RE.sub(_replace, value)
    elif isinstance(value, dict):
        return {k: _expand_env_vars(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [_expand_env_vars(item) for item in value]
    return value


def _parse_column(raw: dict[str, Any]) -> ColumnConfig:
    """Parse a column definition from raw YAML dict."""
    if "name" not in raw:
        raise ConfigError("Column definition missing 'name'", field="columns")
    return ColumnConfig(
        name=raw["name"],
        type=raw.get("type", "text"),
        nullable=raw.get("nullable", True),
    )


def _parse_schema_table(raw: dict[str, Any]) -> SchemaTableConfig:
    """Parse a schema table definition."""
    if "name" not in raw:
        raise ConfigError("Schema table missing 'name'", field="schema")
    columns = [_parse_column(c) for c in raw.get("columns", [])]
    return SchemaTableConfig(
        name=raw["name"],
        columns=columns,
        primary_key=raw.get("primary_key", []),
        foreign_keys=raw.get("foreign_keys", []),
        indexes=raw.get("indexes", []),
        unique_constraints=raw.get("unique_constraints", []),
    )


def _parse_dq_rule(raw: dict[str, Any]) -> DataQualityRule:
    """Parse a data quality rule."""
    if "type" not in raw:
        raise ConfigError("Data quality rule missing 'type'", field="data_quality")
    return DataQualityRule(
        type=raw["type"],
        column=raw.get("column"),
        min=raw.get("min"),
        max=raw.get("max"),
        pattern=raw.get("pattern"),
        max_age_hours=raw.get("max_age_hours"),
        values=raw.get("values"),
        max_length=raw.get("max_length"),
        sql=raw.get("sql"),
        description=raw.get("description"),
        severity=raw.get("severity", "critical"),
    )


def _parse_dq_table(raw: dict[str, Any]) -> DataQualityTableConfig:
    """Parse a data quality table config."""
    if "table" not in raw:
        raise ConfigError("Data quality config missing 'table'", field="data_quality")
    rules = [_parse_dq_rule(r) for r in raw.get("rules", [])]
    return DataQualityTableConfig(table=raw["table"], rules=rules)


def _parse_integrity_check(raw: dict[str, Any]) -> IntegrityCheck:
    """Parse an integrity check."""
    if "type" not in raw:
        raise ConfigError("Integrity check missing 'type'", field="integrity")
    return IntegrityCheck(
        type=raw["type"],
        child_table=raw.get("child_table"),
        child_column=raw.get("child_column"),
        parent_table=raw.get("parent_table"),
        parent_column=raw.get("parent_column"),
        table_a=raw.get("table_a"),
        table_b=raw.get("table_b"),
        tolerance_percent=raw.get("tolerance_percent", 0.0),
        min_children=raw.get("min_children", 1),
        child_ts_column=raw.get("child_ts_column"),
        parent_ts_column=raw.get("parent_ts_column"),
        join_child_col=raw.get("join_child_col"),
        join_parent_col=raw.get("join_parent_col"),
        severity=raw.get("severity", "critical"),
        description=raw.get("description"),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_config(path: str | Path) -> ValidatorConfig:
    """Load and validate a YAML configuration file.

    Args:
        path: Path to the YAML configuration file.

    Returns:
        A fully validated ValidatorConfig object.

    Raises:
        ConfigError: If the file cannot be read, parsed, or fails validation.
    """
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")

    logger.info("Loading config from %s", path)
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Malformed YAML: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError("Config file must contain a YAML mapping at the top level")

    # Expand environment variables in all string values
    raw = _expand_env_vars(raw)

    # Database section (required)
    db_raw = raw.get("database")
    if not db_raw:
        raise ConfigError("Missing required 'database' section", field="database")
    if "type" not in db_raw:
        raise ConfigError("Missing 'database.type'", field="database.type")
    if "connection_string" not in db_raw:
        raise ConfigError(
            "Missing 'database.connection_string'",
            field="database.connection_string",
        )
    database = DatabaseConfig(
        type=db_raw["type"],
        connection_string=db_raw["connection_string"],
    )

    # Settings (optional)
    settings_raw = raw.get("settings", {})
    settings = SettingsConfig(
        max_sample_failures=settings_raw.get("max_sample_failures", 5),
        query_timeout_seconds=settings_raw.get("query_timeout_seconds", 30),
        continue_on_error=settings_raw.get("continue_on_error", True),
        categories=settings_raw.get(
            "categories", ["schema", "data_quality", "integrity"]
        ),
    )

    # Schema tables (optional)
    schema_tables = [
        _parse_schema_table(t) for t in raw.get("schema", [])
    ]

    # Data quality (optional)
    data_quality = [
        _parse_dq_table(t) for t in raw.get("data_quality", [])
    ]

    # Integrity checks (optional)
    integrity = [
        _parse_integrity_check(c) for c in raw.get("integrity", [])
    ]

    config = ValidatorConfig(
        database=database,
        settings=settings,
        schema_tables=schema_tables,
        data_quality=data_quality,
        integrity=integrity,
    )
    logger.info(
        "Config loaded: %d schema tables, %d DQ tables, %d integrity checks",
        len(config.schema_tables),
        len(config.data_quality),
        len(config.integrity),
    )
    return config
