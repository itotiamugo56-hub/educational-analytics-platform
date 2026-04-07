"""Trace ID injection middleware."""

import uuid
import time
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response


class TraceMiddleware(BaseHTTPMiddleware):
    """Inject trace ID into request and response headers."""
    
    async def dispatch(self, request: Request, call_next):
        # Extract or generate trace ID
        trace_id = request.headers.get("X-Trace-ID")
        if not trace_id:
            trace_id = str(uuid.uuid4())
        
        # Store in request state
        request.state.trace_id = trace_id
        request.state.start_time = time.time()
        
        # Process request
        response = await call_next(request)
        
        # Add trace ID to response
        response.headers["X-Trace-ID"] = trace_id
        
        # Calculate latency
        latency_ms = int((time.time() - request.state.start_time) * 1000)
        response.headers["X-Latency-Ms"] = str(latency_ms)
        
        # Log request (structured)
        self._log_request(request, response, latency_ms, trace_id)
        
        return response
    
    def _log_request(self, request: Request, response: Response, latency_ms: int, trace_id: str):
        """Structured logging."""
        # In production, use structlog or similar
        print(
            f"trace_id={trace_id} "
            f"method={request.method} "
            f"path={request.url.path} "
            f"status={response.status_code} "
            f"latency_ms={latency_ms}"
        )