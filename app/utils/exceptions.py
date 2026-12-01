from typing import Any


class AppException(Exception):
    """Base application exception rendered into a consistent JSON error payload."""

    def __init__(
        self,
        status_code: int,
        error: str,
        message: str,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        self.status_code = status_code
        self.error = error
        self.message = message
        self.details = details or []
        super().__init__(message)


class BadRequestError(AppException):
    def __init__(
        self,
        message: str,
        error: str = "BAD_REQUEST",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(status_code=400, error=error, message=message, details=details)


class NotFoundError(AppException):
    def __init__(
        self,
        message: str,
        error: str = "NOT_FOUND",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(status_code=404, error=error, message=message, details=details)


class ConflictError(AppException):
    def __init__(
        self,
        message: str,
        error: str = "CONFLICT",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(status_code=409, error=error, message=message, details=details)
