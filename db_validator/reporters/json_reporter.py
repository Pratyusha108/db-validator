"""JSON reporter — outputs complete validation results as structured JSON."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class JSONReporter:
    """Generate a JSON report from validation results.

    Output structure:
        {
            run_id, validator_version, database, config_file,
            timestamp, duration_seconds,
            summary: {total, passed, failed, warnings, skipped, status, by_category},
            results: [{category, table, check, column, status, severity,
                       message, expected, actual, sample_failures, duration_ms}]
        }
    """

    def render(self, report_data: dict[str, Any], output_path: str | Path | None = None) -> str:
        """Render the report as a JSON string.

        Args:
            report_data: Structured report dict from ValidationRunner.get_report_data().
            output_path: Optional file path to write the JSON to.

        Returns:
            The JSON string.
        """
        # Sanitize sample_failures to be JSON-serializable
        sanitized = self._sanitize(report_data)
        json_str = json.dumps(sanitized, indent=2, default=str)

        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json_str, encoding="utf-8")
            logger.info("JSON report written to %s", path)

        return json_str

    def _sanitize(self, obj: Any) -> Any:
        """Recursively convert non-serializable types to strings."""
        if isinstance(obj, dict):
            return {k: self._sanitize(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._sanitize(item) for item in obj]
        elif isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        else:
            return str(obj)
