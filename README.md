# db_validator

[![CI](https://github.com/Pratyusha108/db-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/Pratyusha108/db-validator/actions)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Coverage: 95%](https://img.shields.io/badge/coverage-95%25-brightgreen.svg)]()

CLI tool for validating database schemas and data quality against YAML config. Works with PostgreSQL, MySQL, and SQLite.

I built this because I got tired of writing ad-hoc SQL scripts every time I needed to check if a migration broke something or if bad data snuck into production. Define your expectations once in YAML, run it anywhere.

---

## What it does

- **Schema checks** — tables exist, columns match expected types/nullability, PKs, FKs, indexes, unique constraints. Also catches schema drift (stuff in the DB that's not in your config).
- **Data quality** — not-null, uniqueness, range, regex, row counts, freshness, allowed values, string length, custom SQL.
- **Integrity** — orphan FK detection, row count matching between related tables, cardinality, temporal consistency.
- **Reports** — rich console output, JSON, or standalone HTML with charts. Pick what works for your pipeline.

## Install

```bash
pip install -e .

# with dev tools
pip install -e ".[dev]"
```

Needs Python 3.10+.

## Quick start

```bash
# generate a starter config
db-validate init

# edit db_validator_config.yaml with your connection string...

# test the connection first
db-validate dry-run -c db_validator_config.yaml

# run validation
db-validate run -c db_validator_config.yaml

# save an html report
db-validate report -c db_validator_config.yaml -f html -o report.html
```

Exit codes: `0` pass, `1` failures, `2` config error, `3` connection error. Plays nice with CI.

## Config

Minimal example:

```yaml
database:
  type: postgresql
  connection_string: "postgresql://${DB_USER}:${DB_PASS}@localhost:5432/mydb"

settings:
  max_sample_failures: 5
  categories: [schema, data_quality, integrity]

schema:
  - name: users
    columns:
      - name: id
        type: integer
        nullable: false
      - name: email
        type: varchar
        nullable: false
    primary_key: [id]
    unique_constraints:
      - [email]

data_quality:
  - table: users
    rules:
      - type: not_null
        column: email
        severity: critical
      - type: regex
        column: email
        pattern: "^[^@]+@[^@]+\\.[^@]+$"
        severity: warning
      - type: row_count
        min: 1
        severity: warning

integrity:
  - type: referential
    child_table: orders
    child_column: user_id
    parent_table: users
    parent_column: id
    severity: critical
```

Environment variables work anywhere in the config via `${VAR_NAME}` syntax.

### Data quality rules

| Rule | Required fields | What it checks |
|------|----------------|----------------|
| `not_null` | `column` | No NULLs |
| `unique` | `column` | No duplicates |
| `range` | `column`, `min`/`max` | Values in range |
| `regex` | `column`, `pattern` | Values match pattern |
| `row_count` | `min`/`max` | Table size in bounds |
| `freshness` | `column`, `max_age_hours` | Data is recent |
| `allowed_values` | `column`, `values` | Values in whitelist |
| `string_length` | `column`, `max_length` | String not too long |
| `custom_sql` | `sql` | Query returns 0 rows = pass |

Every rule takes an optional `severity` (`critical`/`warning`/`info`) and `description`.

### Integrity checks

| Check | Fields | Purpose |
|-------|--------|---------|
| `referential` | `child_table/column`, `parent_table/column` | Find orphaned FKs |
| `row_count_match` | `table_a`, `table_b`, `tolerance_percent` | Tables should have similar row counts |
| `cardinality` | parent/child tables + `min_children` | Every parent has enough children |
| `temporal` | timestamps + join columns | Child timestamps >= parent timestamps |

### Type normalization

Types get normalized across dialects so you don't have to worry about `INT(11)` vs `INTEGER` vs `SERIAL`. They all become `integer`. Full mapping:

```
varchar, character varying  → varchar
int, int4, serial           → integer
int8, bigserial             → bigint
numeric, decimal            → numeric
real, float4                → float
double precision, float8    → double
bool, tinyint(1)            → boolean
timestamptz                 → timestamptz
```

## CLI reference

```
db-validate run -c CONFIG [-f console|json|html] [-o FILE] [--categories schema,data_quality] [-v]
db-validate dry-run -c CONFIG [-v]
db-validate init [-o FILE]
db-validate report -c CONFIG -f json|html -o FILE [--categories ...] [-v]
db-validate --version
```

## Project structure

```
db_validator/
├── cli.py               # typer commands
├── config.py            # yaml parsing + validation
├── runner.py            # orchestration
├── type_normalizer.py   # dialect-aware type normalization
├── sql_generator.py     # parameterized sql generation
├── exceptions.py        # ConfigError, ConnectionError, ValidationError
├── connectors/
│   ├── base.py          # abstract base
│   ├── postgresql.py    # psycopg2
│   ├── mysql.py         # mysql-connector
│   └── sqlite.py        # stdlib sqlite3
├── validators/
│   ├── base.py          # result/summary dataclasses
│   ├── schema.py        # 10 schema checks
│   ├── data_quality.py  # 9 rule types
│   └── integrity.py     # 4 check types
└── reporters/
    ├── console.py       # rich
    ├── json_reporter.py
    └── html_reporter.py # self-contained, works offline
```

## Development

```bash
make dev-install    # install with dev deps
make test           # pytest
make test-cov       # pytest + coverage
make lint           # ruff + mypy
make format         # ruff format
```

Current test coverage sits at **95%** (229 tests).

## Using in CI

```yaml
# GitHub Actions
- name: Validate database
  env:
    DB_CONNECTION_STRING: ${{ secrets.DB_CONNECTION_STRING }}
  run: |
    pip install db-validator
    db-validate run -c config.yaml -f json -o report.json
```

The exit code tells your pipeline whether to pass or fail. Pair with `actions/upload-artifact` if you want to keep reports.

## License

MIT
