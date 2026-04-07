"""Request/response validation middleware."""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import json

from ..core.exceptions.api_exceptions import InvalidInputError
from ..schemas.request.query import QueryParams
from ..schemas.response.envelope import Envelope


class ValidationMiddleware(BaseHTTPMiddleware):
    """Validate request query params and response structure."""
    
    async def dispatch(self, request: Request, call_next):
        # Validate query params for GET requests
        if request.method == "GET" and request.query_params:
            try:
                # Validate against query schema
                QueryParams(**request.query_params)
            except Exception as e:
                raise InvalidInputError(f"Invalid query parameters: {str(e)}")
        
        response = await call_next(request)
        
        # Validate response body for success responses
        if response.status_code < 400:
            try:
                body = b""
                async for chunk in response.body_iterator:
                    body += chunk
                
                if body:
                    data = json.loads(body)
                    # Ensure response follows envelope structure
                    if "status" not in data or "meta" not in data:
                        raise ValueError("Response missing envelope fields")
                    
                    # Reconstruct response with validated body
                    return Response(
                        content=json.dumps(data),
                        status_code=response.status_code,
                        headers=dict(response.headers),
                        media_type="application/json",
                    )
            except (json.JSONDecodeError, ValueError) as e:
                # Don't fail for validation errors - just log
                print(f"Response validation warning: {e}")
        
        return response