"""Domain-specific API exceptions."""

from typing import Any, Dict, Optional


class APIException(Exception):
    """Base exception for all API errors."""
    
    def __init__(
        self,
        code: str,
        message: str,
        retryable: bool = False,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class InvalidInputError(APIException):
    """Request validation failed."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            code="INVALID_INPUT",
            message=message,
            retryable=False,
            status_code=422,
            details=details,
        )


class UnauthorizedError(APIException):
    """Authentication failed."""
    
    def __init__(self, message: str = "Invalid or missing authentication"):
        super().__init__(
            code="UNAUTHORIZED",
            message=message,
            retryable=False,
            status_code=401,
        )


class ForbiddenError(APIException):
    """Authorization failed."""
    
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(
            code="FORBIDDEN",
            message=message,
            retryable=False,
            status_code=403,
        )


class RateLimitError(APIException):
    """Rate limit exceeded."""
    
    def __init__(self, message: str = "Rate limit exceeded", retry_after: int = 60):
        super().__init__(
            code="RATE_LIMITED",
            message=message,
            retryable=True,
            status_code=429,
            details={"retry_after": retry_after},
        )


class TenantIsolationError(ForbiddenError):
    """Cross-tenant access attempt."""
    
    def __init__(self, tenant_id: str):
        super().__init__(f"Access denied for tenant {tenant_id}")
        self.code = "TENANT_ISOLATION_VIOLATION"


class DownstreamServiceError(APIException):
    """Service dependency failure."""
    
    def __init__(self, service: str, original_error: str):
        super().__init__(
            code="DOWNSTREAM_ERROR",
            message=f"{service} service unavailable",
            retryable=True,
            status_code=503,
            details={"service": service, "error": original_error},
        )