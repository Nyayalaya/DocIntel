"""Domain and application exception hierarchy mapped to API error codes."""

from fastapi import status


class DocIntelError(Exception):
    """Base exception for all DocIntel™ domain and application errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class UnauthorizedError(DocIntelError):
    def __init__(self, message: str = "Authentication required.", code: str = "UNAUTHORIZED") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_401_UNAUTHORIZED)


class ForbiddenError(DocIntelError):
    def __init__(
        self,
        message: str = "Insufficient permissions or tenant access denied.",
        code: str = "TENANT_ACCESS_DENIED",
    ) -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_403_FORBIDDEN)


class NotFoundError(DocIntelError):
    def __init__(self, code: str = "RESOURCE_NOT_FOUND", message: str = "Resource not found.") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_404_NOT_FOUND)


class ConflictError(DocIntelError):
    def __init__(self, code: str = "IDEMPOTENCY_CONFLICT", message: str = "Resource conflict.") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_409_CONFLICT)


class ValidationDomainError(DocIntelError):
    def __init__(self, code: str = "VALIDATION_FAILED", message: str = "Validation failed.") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


class ProviderError(DocIntelError):
    def __init__(
        self,
        code: str = "PROVIDER_TIMEOUT",
        message: str = "External provider error.",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code)


class RateLimitError(ProviderError):
    def __init__(
        self,
        code: str = "PROVIDER_RATE_LIMITED",
        message: str = "External provider rate limit exceeded.",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
