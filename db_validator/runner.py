"""Validation runner — orchestrates config loading, connection, validation, reporting."""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path
from typing import Any

from db_validator.config import ValidatorConfig, load_config
from db_validator.connectors import get_connector
from db_validator.connectors.base import BaseConnector
from db_validator.exceptions import ConnectionError
from db_validator.validators.base import ValidationResult, ValidationSummary
from db_validator.validators.data_quality import DataQualityValidator
from db_validator.validators.integrity import IntegrityValidator
from db_validator.validators.schema import SchemaValidator

logger = logging.getLogger(__name__)


class ValidationRunner:
    """Orchestrate the full validation pipeline.

    Steps:
        1. Load and validate configuration
        2. Create database connector via factory
        3. Test the connection (with one retry)
        4. Run each enabled validator category
        5. Build summary from all results
        6. Output via selected reporter(s)
        7. Return appropriate exit code
    """

    def __init__(self, config_path: str | Path | None = None,
                 config: ValidatorConfig | None = None) -> None:
        """Initialize the runner.

        Args:
            config_path: Path to YAML config file (used if config is None).
            config: Pre-loaded config object (takes precedence).
        """
        self._config_path = config_path
        self._config = config
        self._run_id = str(uuid.uuid4())
        self._results: list[ValidationResult] = []
        self._summary: ValidationSummary | None = None
        self._start_time: float = 0.0
        self._duration_seconds: float = 0.0

    @property
    def run_id(self) -> str:
        """Return the unique run identifier."""
        return self._run_id

    @property
    def results(self) -> list[ValidationResult]:
        """Return all validation results."""
        return self._results

    @property
    def summary(self) -> ValidationSummary | None:
        """Return the validation summary."""
        return self._summary

    @property
    def duration_seconds(self) -> float:
        """Return the total run duration in seconds."""
        return self._duration_seconds

    @property
    def config(self) -> ValidatorConfig | None:
        """Return the loaded configuration."""
        return self._config

    def run(
        self,
        categories: list[str] | None = None,
        dry_run: bool = False,
    ) -> int:
        """Execute the full validation pipeline.

        Args:
            categories: Override which categories to run. If None, uses config.
            dry_run: If True, load config and test connection only.

        Returns:
            Exit code: 0=all passed, 1=failures found, 2=config error, 3=connection error.
        """
        self._start_time = time.perf_counter()

        # Step 1: Load config
        if self._config is None:
            try:
                self._config = load_config(self._config_path)
            except Exception as exc:
                logger.error("Config error: %s", exc)
                return 2

        config = self._config
        active_categories = categories or config.settings.categories

        # Step 2: Create connector
        try:
            connector = get_connector(
                config.database.type, config.database.connection_string
            )
        except Exception as exc:
            logger.error("Connection error: %s", exc)
            return 3

        # Step 3: Connect + test
        try:
            connector.connect()
        except Exception as exc:
            logger.error("Connection failed: %s", exc)
            return 3

        try:
            if not connector.test_connection():
                # Retry once
                logger.warning("Connection test failed, retrying in 5s...")
                import time as _time
                _time.sleep(5)
                if not connector.test_connection():
                    logger.error("Connection test failed after retry")
                    connector.disconnect()
                    return 3
        except Exception as exc:
            logger.error("Connection test error: %s", exc)
            connector.disconnect()
            return 3

        if dry_run:
            logger.info("Dry run: connection successful, skipping validation")
            connector.disconnect()
            self._duration_seconds = time.perf_counter() - self._start_time
            return 0

        # Step 4: Run validators
        try:
            self._results = []

            if "schema" in active_categories:
                logger.info("Running schema validation...")
                sv = SchemaValidator()
                self._results.extend(sv.validate(config, connector))

            if "data_quality" in active_categories:
                logger.info("Running data quality validation...")
                dqv = DataQualityValidator()
                self._results.extend(dqv.validate(config, connector))

            if "integrity" in active_categories:
                logger.info("Running integrity validation...")
                iv = IntegrityValidator()
                self._results.extend(iv.validate(config, connector))

        finally:
            connector.disconnect()

        # Step 5: Build summary
        self._summary = ValidationSummary.from_results(self._results)
        self._duration_seconds = time.perf_counter() - self._start_time

        logger.info(
            "Validation complete: %d total, %d passed, %d failed, "
            "%d warnings, %d skipped (%.2fs)",
            self._summary.total, self._summary.passed,
            self._summary.failed, self._summary.warnings,
            self._summary.skipped, self._duration_seconds,
        )

        # Step 7: Return exit code
        if self._summary.failed > 0:
            return 1
        return 0

    def get_report_data(self) -> dict[str, Any]:
        """Return structured data for reporters.

        Returns:
            Dict with run metadata, summary, and results.
        """
        config = self._config
        return {
            "run_id": self._run_id,
            "validator_version": "1.0.0",
            "database": {
                "type": config.database.type if config else "unknown",
                "connection_string": (
                    config.database.connection_string if config else ""
                ),
            },
            "config_file": str(self._config_path or "inline"),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "duration_seconds": round(self._duration_seconds, 3),
            "summary": {
                "total": self._summary.total if self._summary else 0,
                "passed": self._summary.passed if self._summary else 0,
                "failed": self._summary.failed if self._summary else 0,
                "warnings": self._summary.warnings if self._summary else 0,
                "skipped": self._summary.skipped if self._summary else 0,
                "status": self._summary.overall_status if self._summary else "UNKNOWN",
                "by_category": self._summary.by_category if self._summary else {},
            },
            "results": [
                {
                    "category": r.category,
                    "table": r.table,
                    "check": r.check,
                    "column": r.column,
                    "status": r.status,
                    "severity": r.severity,
                    "message": r.message,
                    "expected": r.expected,
                    "actual": r.actual,
                    "sample_failures": r.sample_failures,
                    "duration_ms": round(r.duration_ms, 3),
                }
                for r in self._results
            ],
        }
