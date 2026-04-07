"""Global exception handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette import status

from .api_exceptions import APIException, RateLimitError, UnauthorizedError, ForbiddenError, TenantIsolationError
from ...schemas.response.envelope import Envelope, ErrorDetail, ResponseMeta


def register_exception_handlers(app: FastAPI):
    """Register all exception handlers."""
    
    @app.exception_handler(UnauthorizedError)
    async def unauthorized_exception_handler(request: Request, exc: UnauthorizedError):
        """Handle unauthorized errors - 401."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=envelope.model_dump(),
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    @app.exception_handler(ForbiddenError)
    async def forbidden_exception_handler(request: Request, exc: ForbiddenError):
        """Handle forbidden errors - 403."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=envelope.model_dump(),
        )
    
    @app.exception_handler(TenantIsolationError)
    async def tenant_isolation_exception_handler(request: Request, exc: TenantIsolationError):
        """Handle tenant isolation errors - 403."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=envelope.model_dump(),
        )
    
    @app.exception_handler(RateLimitError)
    async def rate_limit_exception_handler(request: Request, exc: RateLimitError):
        """Handle rate limit errors - 429."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )
        
        headers = {}
        if exc.details.get("retry_after"):
            headers = {"Retry-After": str(exc.details["retry_after"])}
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=envelope.model_dump(),
            headers=headers,
        )
    
    @app.exception_handler(APIException)
    async def api_exception_handler(request: Request, exc: APIException):
        """Handle domain-specific exceptions."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=exc.status_code,
            content=envelope.model_dump(),
        )
    
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions - 500."""
        trace_id = getattr(request.state, "trace_id", "unknown")
        
        error = ErrorDetail(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred",
            retryable=True,
            details={"error_type": type(exc).__name__} if app.debug else None,
        )
        
        envelope = Envelope(
            status="error",
            data=None,
            error=error,
            meta=ResponseMeta(
                trace_id=trace_id,
                latency_ms=0,
            ),
        )
        
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=envelope.model_dump(),
        )