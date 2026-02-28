"""HTML reporter — self-contained HTML report with inline CSS and SVG charts."""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class HTMLReporter:
    """Generate a self-contained HTML report.

    Features:
        - Inline CSS (no external dependencies)
        - SVG donut chart showing pass/fail/warn proportions
        - Collapsible category sections via <details> tags
        - Color-coded status badges
        - Sample failure data in formatted tables
        - Print-friendly CSS media query
        - Dark header bar with database info
    """

    def render(
        self, report_data: dict[str, Any], output_path: str | Path | None = None
    ) -> str:
        """Render the report as an HTML string.

        Args:
            report_data: Structured report dict from ValidationRunner.get_report_data().
            output_path: Optional file path to write the HTML to.

        Returns:
            The HTML string.
        """
        html_str = self._build_html(report_data)

        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(html_str, encoding="utf-8")
            logger.info("HTML report written to %s", path)

        return html_str

    def _build_html(self, data: dict[str, Any]) -> str:
        """Build the complete HTML document."""
        summary = data.get("summary", {})
        results = data.get("results", [])
        db_info = data.get("database", {})

        # Donut chart
        donut_svg = self._build_donut(summary)

        # Group results by category
        categories: dict[str, list[dict[str, Any]]] = {}
        for r in results:
            cat = r.get("category", "other")
            categories.setdefault(cat, []).append(r)

        # Build category sections
        sections_html = ""
        for cat_name, cat_results in categories.items():
            sections_html += self._build_category_section(cat_name, cat_results)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Database Validation Report</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f5f5; color: #333; line-height: 1.6; }}
  .header {{ background: #1a1a2e; color: #fff; padding: 24px 32px; }}
  .header h1 {{ font-size: 24px; margin-bottom: 8px; }}
  .header .meta {{ font-size: 14px; opacity: 0.8; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 24px; }}
  .summary-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-bottom: 24px; }}
  .summary-card {{ background: #fff; border-radius: 8px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .stat {{ display: inline-block; margin-right: 24px; text-align: center; }}
  .stat .number {{ font-size: 32px; font-weight: 700; }}
  .stat .label {{ font-size: 12px; text-transform: uppercase; color: #666; }}
  .stat.pass .number {{ color: #22c55e; }}
  .stat.fail .number {{ color: #ef4444; }}
  .stat.warn .number {{ color: #f59e0b; }}
  .stat.skip .number {{ color: #9ca3af; }}
  .donut-container {{ display: flex; justify-content: center; align-items: center; }}
  details {{ background: #fff; border-radius: 8px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  summary {{ padding: 16px 24px; cursor: pointer; font-weight: 600; font-size: 16px; border-bottom: 1px solid #eee; }}
  summary:hover {{ background: #f9f9f9; }}
  .results-table {{ width: 100%; border-collapse: collapse; }}
  .results-table th {{ text-align: left; padding: 10px 16px; background: #f9f9f9; font-size: 12px; text-transform: uppercase; color: #666; border-bottom: 2px solid #eee; }}
  .results-table td {{ padding: 10px 16px; border-bottom: 1px solid #f0f0f0; font-size: 14px; }}
  .badge {{ display: inline-block; padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }}
  .badge-pass {{ background: #dcfce7; color: #166534; }}
  .badge-fail {{ background: #fee2e2; color: #991b1b; }}
  .badge-warn {{ background: #fef3c7; color: #92400e; }}
  .badge-skip {{ background: #f3f4f6; color: #6b7280; }}
  .sample-table {{ width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 12px; }}
  .sample-table th {{ background: #f0f0f0; padding: 6px 10px; text-align: left; }}
  .sample-table td {{ padding: 6px 10px; border-bottom: 1px solid #eee; }}
  .detail-row {{ background: #fafafa; }}
  .detail-cell {{ padding: 12px 16px; }}
  .detail-cell .item {{ margin-bottom: 4px; }}
  .detail-cell .item strong {{ display: inline-block; width: 80px; }}
  @media print {{
    .header {{ background: #333 !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    details {{ break-inside: avoid; }}
    details[open] summary {{ border-bottom: 1px solid #ccc; }}
  }}
</style>
</head>
<body>
<div class="header">
  <h1>Database Validation Report</h1>
  <div class="meta">
    Database: {_esc(db_info.get('type', '?'))} |
    Run ID: {_esc(data.get('run_id', '?'))} |
    Timestamp: {_esc(data.get('timestamp', '?'))} |
    Duration: {data.get('duration_seconds', 0):.2f}s
  </div>
</div>
<div class="container">
  <div class="summary-grid">
    <div class="summary-card">
      <h2 style="margin-bottom:16px;">Summary</h2>
      <div class="stat pass"><div class="number">{summary.get('passed', 0)}</div><div class="label">Passed</div></div>
      <div class="stat fail"><div class="number">{summary.get('failed', 0)}</div><div class="label">Failed</div></div>
      <div class="stat warn"><div class="number">{summary.get('warnings', 0)}</div><div class="label">Warnings</div></div>
      <div class="stat skip"><div class="number">{summary.get('skipped', 0)}</div><div class="label">Skipped</div></div>
    </div>
    <div class="summary-card donut-container">
      {donut_svg}
    </div>
  </div>
  {sections_html}
</div>
</body>
</html>"""

    def _build_donut(self, summary: dict[str, Any]) -> str:
        """Build an SVG donut chart."""
        passed = summary.get("passed", 0)
        failed = summary.get("failed", 0)
        warnings = summary.get("warnings", 0)
        skipped = summary.get("skipped", 0)
        total = passed + failed + warnings + skipped

        if total == 0:
            return '<svg width="160" height="160"><text x="80" y="80" text-anchor="middle" dominant-baseline="middle" fill="#999">No data</text></svg>'

        # Calculate stroke-dasharray values for each segment
        circumference = 2 * 3.14159 * 52
        segments = [
            (passed, "#22c55e", "Passed"),
            (failed, "#ef4444", "Failed"),
            (warnings, "#f59e0b", "Warnings"),
            (skipped, "#d1d5db", "Skipped"),
        ]

        arcs = ""
        offset = 0
        for count, color, _label in segments:
            if count > 0:
                length = (count / total) * circumference
                arcs += (
                    f'<circle cx="80" cy="80" r="52" fill="none" '
                    f'stroke="{color}" stroke-width="24" '
                    f'stroke-dasharray="{length:.2f} {circumference:.2f}" '
                    f'stroke-dashoffset="{-offset:.2f}" '
                    f'transform="rotate(-90 80 80)"/>\n'
                )
                offset += length

        status = summary.get("status", "?")
        status_color = {"PASS": "#22c55e", "FAIL": "#ef4444", "WARN": "#f59e0b"}.get(status, "#666")

        return f"""<svg width="160" height="160" viewBox="0 0 160 160">
  {arcs}
  <text x="80" y="74" text-anchor="middle" font-size="28" font-weight="700" fill="{status_color}">{status}</text>
  <text x="80" y="96" text-anchor="middle" font-size="13" fill="#666">{total} checks</text>
</svg>"""

    def _build_category_section(
        self, cat_name: str, results: list[dict[str, Any]]
    ) -> str:
        """Build a collapsible <details> section for a category."""
        passed = sum(1 for r in results if r.get("status") == "PASS")
        failed = sum(1 for r in results if r.get("status") == "FAIL")
        total = len(results)
        badge_class = "badge-pass" if failed == 0 else "badge-fail"

        rows_html = ""
        for r in results:
            status = r.get("status", "SKIP")
            badge = f'badge-{status.lower()}'
            rows_html += f"""<tr>
  <td><span class="badge {badge}">{_esc(status)}</span></td>
  <td>{_esc(r.get('table', ''))}</td>
  <td>{_esc(r.get('check', ''))}</td>
  <td>{_esc(r.get('column', ''))}</td>
  <td>{_esc(r.get('message', ''))}</td>
</tr>\n"""
            # Expand detail row for failures
            if status in ("FAIL", "WARN"):
                detail = '<div class="detail-cell">'
                if r.get("expected"):
                    detail += f'<div class="item"><strong>Expected:</strong> {_esc(r["expected"])}</div>'
                if r.get("actual"):
                    detail += f'<div class="item"><strong>Actual:</strong> {_esc(r["actual"])}</div>'
                samples = r.get("sample_failures", [])
                if samples:
                    detail += '<div class="item"><strong>Samples:</strong></div>'
                    detail += self._build_sample_table(samples)
                detail += "</div>"
                rows_html += f'<tr class="detail-row"><td colspan="5">{detail}</td></tr>\n'

        return f"""<details open>
  <summary>{_esc(cat_name.replace('_', ' ').title())} <span class="badge {badge_class}">{passed}/{total} passed</span></summary>
  <table class="results-table">
    <thead><tr><th>Status</th><th>Table</th><th>Check</th><th>Column</th><th>Message</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
</details>\n"""

    def _build_sample_table(self, samples: list[dict[str, Any]]) -> str:
        """Build an HTML table from sample failure rows."""
        if not samples:
            return ""
        headers = list(samples[0].keys())
        header_html = "".join(f"<th>{_esc(str(h))}</th>" for h in headers)
        rows_html = ""
        for row in samples:
            cells = "".join(f"<td>{_esc(str(row.get(h, '')))}</td>" for h in headers)
            rows_html += f"<tr>{cells}</tr>"
        return f'<table class="sample-table"><thead><tr>{header_html}</tr></thead><tbody>{rows_html}</tbody></table>'


def _esc(value: str) -> str:
    """HTML-escape a string."""
    return html.escape(str(value))
