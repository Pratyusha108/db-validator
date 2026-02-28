"""Custom exception classes for db_validator."""


class ConfigError(Exception):
    """Raised when the YAML configuration is invalid or incomplete.

    Attributes:
        field: The configuration field that caused the error.
        detail: A human-readable explanation of what went wrong.
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        self.field = field
        self.detail = message
        if field:
            super().__init__(f"Configuration error in '{field}': {message}")
        else:
            super().__init__(f"Configuration error: {message}")


class ConnectionError(Exception):
    """Raised when a database connection cannot be established.

    Attributes:
        db_type: The database dialect (postgresql, mysql, sqlite).
        detail: A human-readable explanation.
    """

    def __init__(self, message: str, db_type: str | None = None) -> None:
        self.db_type = db_type
        self.detail = message
        if db_type:
            super().__init__(f"Connection error ({db_type}): {message}")
        else:
            super().__init__(f"Connection error: {message}")


class ValidationError(Exception):
    """Raised when an unrecoverable error occurs during validation.

    Attributes:
        check: The name of the validation check that failed.
        detail: A human-readable explanation.
    """

    def __init__(self, message: str, check: str | None = None) -> None:
        self.check = check
        self.detail = message
        if check:
            super().__init__(f"Validation error in '{check}': {message}")
        else:
            super().__init__(f"Validation error: {message}")
