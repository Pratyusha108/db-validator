"""Console reporter using Rich for colorful terminal output."""

from __future__ import annotations

import logging
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

logger = logging.getLogger(__name__)

_STATUS_STYLE = {
    "PASS": ("bold green", "[check]"),
    "FAIL": ("bold red", "[X]"),
    "WARN": ("bold yellow", "[!]"),
    "SKIP": ("dim", "[-]"),
}


class ConsoleReporter:
    """Render validation results to the terminal using Rich.

    Features:
        - Color-coded status indicators
        - Summary table with pass/fail/warn/skip counts
        - Expanded failure detail with expected/actual/samples
    """

    def __init__(self, console: Console | None = None) -> None:
        self.console = console or Console()

    def render(self, report_data: dict[str, Any]) -> None:
        """Render the full report to the console.

        Args:
            report_data: Structured report dict from ValidationRunner.get_report_data().
        """
        self._render_header(report_data)
        self._render_results_table(report_data)
        self._render_failure_details(report_data)
        self._render_summary(report_data)

    def _render_header(self, data: dict[str, Any]) -> None:
        """Render the report header."""
        db_info = data.get("database", {})
        header = (
            f"[bold]db_validator[/bold] v{data.get('validator_version', '?')}\n"
            f"Database: {db_info.get('type', '?')} | "
            f"Timestamp: {data.get('timestamp', '?')}\n"
            f"Run ID: {data.get('run_id', '?')}"
        )
        self.console.print(Panel(header, title="Database Validator", border_style="blue"))

    def _render_results_table(self, data: dict[str, Any]) -> None:
        """Render the main results table."""
        table = Table(show_header=True, header_style="bold cyan")
        table.add_column("STATUS", width=8)
        table.add_column("CATEGORY", width=14)
        table.add_column("TABLE", width=20)
        table.add_column("CHECK", width=22)
        table.add_column("MESSAGE")

        for result in data.get("results", []):
            status = result.get("status", "SKIP")
            style, icon = _STATUS_STYLE.get(status, ("dim", "[-]"))
            status_text = Text(f"{icon} {status}", style=style)
            table.add_row(
                status_text,
                result.get("category", ""),
                result.get("table", ""),
                result.get("check", ""),
                result.get("message", ""),
            )

        self.console.print(table)

    def _render_failure_details(self, data: dict[str, Any]) -> None:
        """Render expanded details for failed checks."""
        failures = [
            r for r in data.get("results", [])
            if r.get("status") in ("FAIL", "WARN")
        ]
        if not failures:
            return

        self.console.print("\n[bold red]Failure Details:[/bold red]")
        for f in failures:
            style = "red" if f["status"] == "FAIL" else "yellow"
            self.console.print(
                f"\n[{style}]{f['status']}[/{style}] "
                f"[bold]{f.get('category', '')}[/bold] > "
                f"{f.get('table', '')} > {f.get('check', '')}"
            )
            if f.get("column"):
                self.console.print(f"  Column: {f['column']}")
            self.console.print(f"  Message: {f.get('message', '')}")
            if f.get("expected"):
                self.console.print(f"  Expected: {f['expected']}")
            if f.get("actual"):
                self.console.print(f"  Actual:   {f['actual']}")
            samples = f.get("sample_failures", [])
            if samples:
                self.console.print(f"  Samples ({len(samples)}):")
                sample_table = Table(show_header=True, header_style="dim")
                if samples:
                    for key in samples[0]:
                        sample_table.add_column(str(key))
                    for row in samples:
                        sample_table.add_row(*[str(v) for v in row.values()])
                self.console.print(sample_table)

    def _render_summary(self, data: dict[str, Any]) -> None:
        """Render the summary footer."""
        summary = data.get("summary", {})
        total = summary.get("total", 0)
        passed = summary.get("passed", 0)
        failed = summary.get("failed", 0)
        warnings = summary.get("warnings", 0)
        skipped = summary.get("skipped", 0)
        status = summary.get("status", "UNKNOWN")
        duration = data.get("duration_seconds", 0)

        status_style = {
            "PASS": "bold green",
            "FAIL": "bold red",
            "WARN": "bold yellow",
        }.get(status, "bold")

        summary_text = (
            f"[bold]Total:[/bold] {total} | "
            f"[green]Passed:[/green] {passed} | "
            f"[red]Failed:[/red] {failed} | "
            f"[yellow]Warnings:[/yellow] {warnings} | "
            f"[dim]Skipped:[/dim] {skipped}\n"
            f"Duration: {duration:.2f}s | "
            f"Status: [{status_style}]{status}[/{status_style}]"
        )

        self.console.print(Panel(
            summary_text,
            title="Summary",
            border_style="green" if status == "PASS" else "red",
        ))
