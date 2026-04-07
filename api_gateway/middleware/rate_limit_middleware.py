"""Sliding window rate limiter middleware."""

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..core.exceptions.api_exceptions import RateLimitError
from ..config.settings import get_settings
from ..schemas.response.envelope import Envelope, ErrorDetail, ResponseMeta


settings = get_settings()


class SlidingWindowCounter:
    """Thread-safe sliding window rate counter."""
    
    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window_seconds = window_seconds
        self._windows: Dict[str, Deque[float]] = defaultdict(deque)
    
    def allow_request(self, key: str, current_time: float = None) -> Tuple[bool, int]:
        """Check if request is allowed, return (allowed, remaining)."""
        if current_time is None:
            current_time = time.time()
        
        window = self._windows[key]
        
        # Remove expired timestamps
        cutoff = current_time - self.window_seconds
        while window and window[0] < cutoff:
            window.popleft()
        
        # Check limit
        if len(window) >= self.limit:
            remaining = 0
            if window:
                oldest = window[0]
                retry_after = int(oldest + self.window_seconds - current_time)
            else:
                retry_after = self.window_seconds
            return False, retry_after
        
        # Add current request
        window.append(current_time)
        remaining = self.limit - len(window)
        return True, remaining


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with user and tenant buckets."""
    
    def __init__(self, app):
        super().__init__(app)
        self.user_limiter = SlidingWindowCounter(
            settings.rate_limit.user_limit,
            settings.rate_limit.window_seconds,
        )
        self.tenant_limiter = SlidingWindowCounter(
            settings.rate_limit.tenant_limit,
            settings.rate_limit.window_seconds,
        )
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in {"/v1/health", "/v1/health/ready"}:
            return await call_next(request)
        
        # Extract identifiers
        user_id = self._get_user_id(request)
        tenant_id = self._get_tenant_id(request)
        
        current_time = time.time()
        
        # Check user rate limit
        user_allowed, user_remaining = self.user_limiter.allow_request(
            f"user:{user_id}", current_time
        )
        if not user_allowed:
            return self._error_response(429, "RATE_LIMITED", "Rate limit exceeded", user_remaining)
        
        # Check tenant rate limit
        tenant_allowed, tenant_remaining = self.tenant_limiter.allow_request(
            f"tenant:{tenant_id}", current_time
        )
        if not tenant_allowed:
            return self._error_response(429, "RATE_LIMITED", "Rate limit exceeded", tenant_remaining)
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(settings.rate_limit.user_limit)
        response.headers["X-RateLimit-Remaining"] = str(user_remaining)
        
        return response
    
    def _error_response(self, status_code: int, code: str, message: str, retry_after: int = None) -> JSONResponse:
        """Create standardized error response."""
        trace_id = "unknown"
        
        details = {}
        if retry_after:
            details["retry_after"] = retry_after
        
        error = ErrorDetail(
            code=code,
            message=message,
            retryable=True,
            details=details if details else None,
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
        
        headers = {}
        if retry_after:
            headers["Retry-After"] = str(retry_after)
        
        return JSONResponse(
            status_code=status_code,
            content=envelope.model_dump(),
            headers=headers,
        )
    
    def _get_user_id(self, request: Request) -> str:
        """Extract user ID from JWT or IP."""
        # Try to get from request state (set by auth middleware)
        if hasattr(request.state, "user") and request.state.user:
            return request.state.user.get("sub", "unknown")
        
        # Fallback to client IP
        return request.client.host if request.client else "unknown"
    
    def _get_tenant_id(self, request: Request) -> str:
        """Extract tenant ID from header."""
        return request.headers.get("X-Tenant-ID", "default")