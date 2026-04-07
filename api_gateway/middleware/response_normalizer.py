"""Response normalization middleware - wraps all responses in envelope."""

import time
import json
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from ..schemas.response.envelope import Envelope, ResponseMeta


class ResponseNormalizerMiddleware(BaseHTTPMiddleware):
    """Wrap all successful responses in standard envelope."""
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Skip if already error response (handled by exception handlers)
        if response.status_code >= 400:
            return response
        
        # Skip for health endpoints to avoid protocol errors
        if "/health" in request.url.path:
            return response
        
        # Parse response body
        try:
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            
            if not body:
                return response
            
            data = json.loads(body)
            
            # If already envelope, skip
            if "status" in data and "meta" in data:
                # Reconstruct response with original body
                return Response(
                    content=json.dumps(data),
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type="application/json",
                )
            
            # Wrap in envelope
            trace_id = getattr(request.state, "trace_id", "unknown")
            start_time = getattr(request.state, "start_time", time.time())
            latency_ms = int((time.time() - start_time) * 1000)
            
            envelope = Envelope(
                status="success",
                data=data,
                error=None,
                meta=ResponseMeta(
                    trace_id=trace_id,
                    latency_ms=latency_ms,
                ),
            )
            
            envelope_json = json.dumps(envelope.model_dump())
            response.headers["content-length"] = str(len(envelope_json))
            
            return Response(
                content=envelope_json,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type="application/json",
            )
        except Exception as e:
            # If wrapping fails, return original
            print(f"Response normalization error: {e}")
            # Reconstruct original response
            if body:
                return Response(
                    content=body,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type="application/json",
                )
            return response