"""Typer CLI for db_validator — run, dry-run, init, report commands."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from db_validator import __version__

app = typer.Typer(
    name="db-validate",
    help="Database schema and data quality validation tool.",
    add_completion=False,
)
console = Console()


def _setup_logging(verbose: bool) -> None:
    """Configure logging based on verbosity."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


@app.command()
def run(
    config: str = typer.Option(
        ..., "--config", "-c", help="Path to YAML configuration file."
    ),
    categories: Optional[str] = typer.Option(
        None, "--categories",
        help="Comma-separated list of categories to run (schema,data_quality,integrity).",
    ),
    output_format: str = typer.Option(
        "console", "--format", "-f",
        help="Output format: console, json, html.",
    ),
    output_file: Optional[str] = typer.Option(
        None, "--output", "-o", help="Output file path (for json/html formats)."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose/debug logging."
    ),
) -> None:
    """Run database validation checks.

    Loads the YAML config, connects to the database, runs all configured
    validation checks, and outputs the results in the chosen format.
    """
    _setup_logging(verbose)
    logger = logging.getLogger(__name__)

    from db_validator.runner import ValidationRunner

    cat_list = [c.strip() for c in categories.split(",")] if categories else None

    runner = ValidationRunner(config_path=config)
    exit_code = runner.run(categories=cat_list)

    report_data = runner.get_report_data()

    if output_format == "console":
        from db_validator.reporters.console import ConsoleReporter
        reporter = ConsoleReporter(console=console)
        reporter.render(report_data)
    elif output_format == "json":
        from db_validator.reporters.json_reporter import JSONReporter
        reporter = JSONReporter()
        result = reporter.render(report_data, output_path=output_file)
        if not output_file:
            console.print(result)
    elif output_format == "html":
        from db_validator.reporters.html_reporter import HTMLReporter
        reporter = HTMLReporter()
        result = reporter.render(report_data, output_path=output_file)
        if output_file:
            console.print(f"HTML report written to {output_file}")
        else:
            console.print(result)
    else:
        console.print(f"[red]Unknown format: {output_format}[/red]")
        raise typer.Exit(code=2)

    raise typer.Exit(code=exit_code)


@app.command(name="dry-run")
def dry_run(
    config: str = typer.Option(
        ..., "--config", "-c", help="Path to YAML configuration file."
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose/debug logging."
    ),
) -> None:
    """Dry-run: validate config and test database connection only.

    No validation checks are executed. Useful for verifying that
    the config file is correct and the database is reachable.
    """
    _setup_logging(verbose)

    from db_validator.runner import ValidationRunner

    runner = ValidationRunner(config_path=config)
    exit_code = runner.run(dry_run=True)

    if exit_code == 0:
        console.print("[green]Dry run successful: config valid, connection OK.[/green]")
    else:
        console.print(f"[red]Dry run failed (exit code {exit_code}).[/red]")

    raise typer.Exit(code=exit_code)


@app.command()
def init(
    output: str = typer.Option(
        "db_validator_config.yaml", "--output", "-o",
        help="Output path for the generated config file.",
    ),
) -> None:
    """Generate a starter YAML configuration file.

    Creates a well-commented example config that you can customize
    for your database.
    """
    template = '''# db_validator configuration file
# See README.md for full config reference

database:
  type: sqlite  # postgresql, mysql, sqlite
  connection_string: "sqlite:///my_database.db"

settings:
  max_sample_failures: 5
  query_timeout_seconds: 30
  continue_on_error: true
  categories:
    - schema
    - data_quality
    - integrity

# Schema validation
schema:
  - name: users
    columns:
      - name: id
        type: integer
        nullable: false
      - name: email
        type: varchar
        nullable: false
      - name: created_at
        type: timestamp
        nullable: false
    primary_key: [id]
    unique_constraints:
      - [email]

# Data quality rules
data_quality:
  - table: users
    rules:
      - type: not_null
        column: email
        severity: critical
      - type: unique
        column: email
        severity: critical
      - type: row_count
        min: 1
        severity: warning

# Integrity checks
integrity:
  - type: referential
    child_table: orders
    child_column: user_id
    parent_table: users
    parent_column: id
    severity: critical
'''
    path = Path(output)
    path.write_text(template, encoding="utf-8")
    console.print(f"[green]Config template written to {path}[/green]")


@app.command()
def report(
    config: str = typer.Option(
        ..., "--config", "-c", help="Path to YAML configuration file."
    ),
    output_format: str = typer.Option(
        "html", "--format", "-f", help="Report format: json, html."
    ),
    output_file: str = typer.Option(
        ..., "--output", "-o", help="Output file path."
    ),
    categories: Optional[str] = typer.Option(
        None, "--categories",
        help="Comma-separated list of categories to run.",
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose/debug logging."
    ),
) -> None:
    """Run validation and save a report file (JSON or HTML).

    This is a convenience command that runs validation and writes
    the report to a file in one step.
    """
    _setup_logging(verbose)

    from db_validator.runner import ValidationRunner

    cat_list = [c.strip() for c in categories.split(",")] if categories else None

    runner = ValidationRunner(config_path=config)
    exit_code = runner.run(categories=cat_list)
    report_data = runner.get_report_data()

    if output_format == "json":
        from db_validator.reporters.json_reporter import JSONReporter
        JSONReporter().render(report_data, output_path=output_file)
    elif output_format == "html":
        from db_validator.reporters.html_reporter import HTMLReporter
        HTMLReporter().render(report_data, output_path=output_file)
    else:
        console.print(f"[red]Unknown format: {output_format}[/red]")
        raise typer.Exit(code=2)

    console.print(f"[green]Report written to {output_file}[/green]")
    raise typer.Exit(code=exit_code)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"db_validator {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-V", help="Show version and exit.",
        callback=_version_callback, is_eager=True,
    ),
) -> None:
    """Database Validator CLI."""


if __name__ == "__main__":
    app()
