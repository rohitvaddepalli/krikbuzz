from __future__ import annotations

from fastapi import HTTPException, status


class AppError(HTTPException):
    """Structured HTTP error with machine-readable code."""

    def __init__(self, status_code: int, detail: str, code: str) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


class NotFoundError(AppError):
    def __init__(self, detail: str = "Resource not found", code: str = "NOT_FOUND") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, detail, code)


class ConflictError(AppError):
    def __init__(self, detail: str = "Conflict", code: str = "CONFLICT") -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail, code)


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Unauthorized", code: str = "UNAUTHORIZED") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail, code)


class ForbiddenError(AppError):
    def __init__(self, detail: str = "Forbidden", code: str = "FORBIDDEN") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail, code)


class ValidationDomainError(AppError):
    def __init__(self, detail: str, code: str = "VALIDATION_ERROR") -> None:
        super().__init__(status.HTTP_422_UNPROCESSABLE_ENTITY, detail, code)


class RateLimitError(AppError):
    def __init__(
        self,
        detail: str = "Rate limit exceeded. Please try again shortly.",
        retry_after: int = 10,
    ) -> None:
        super().__init__(status.HTTP_429_TOO_MANY_REQUESTS, detail, "RATE_LIMITED")
        self.retry_after = retry_after
