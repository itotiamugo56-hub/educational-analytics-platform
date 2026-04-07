"""Authentication middleware - enforces JWT and tenant isolation."""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..core.exceptions.api_exceptions import UnauthorizedError, ForbiddenError
from ..core.dependencies.auth import verify_jwt
from ..config.settings import get_settings
from ..schemas.response.envelope import Envelope, ErrorDetail, ResponseMeta


class AuthMiddleware(BaseHTTPMiddleware):
    """Enforce authentication on all protected routes."""
    
    EXEMPT_PATHS = {"/v1/health", "/v1/health/ready", "/docs", "/redoc", "/openapi.json"}
    
    def __init__(self, app):
        super().__init__(app)
        self.settings = get_settings()
    
    async def dispatch(self, request: Request, call_next):
        # Handle OPTIONS preflight requests without authentication (for CORS)
        if request.method == "OPTIONS":
            return await call_next(request)
        
        # Skip auth for exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)
        
        try:
            # Extract token
            auth_header = request.headers.get("Authorization")
            if not auth_header:
                return self._error_response(401, "UNAUTHORIZED", "Missing Authorization header")
            
            if not auth_header.startswith("Bearer "):
                return self._error_response(401, "UNAUTHORIZED", "Invalid Authorization header format")
            
            token = auth_header.replace("Bearer ", "")
            
            # Validate token with settings
            try:
                claims = verify_jwt(
                    token,
                    secret=self.settings.auth.jwt_public_key,
                    algorithm=self.settings.auth.jwt_algorithm,
                    audience=self.settings.auth.jwt_audience,
                    issuer=self.settings.auth.jwt_issuer,
                )
            except Exception as e:
                return self._error_response(401, "UNAUTHORIZED", str(e))
            
            # Validate tenant header presence
            tenant_id = request.headers.get("X-Tenant-ID")
            if not tenant_id:
                return self._error_response(401, "UNAUTHORIZED", "Missing X-Tenant-ID header")
            
            # Enforce tenant isolation
            token_tenant = claims.get("tenant_id")
            if not token_tenant:
                return self._error_response(403, "FORBIDDEN", "Token missing tenant_id claim")
            
            if token_tenant != tenant_id:
                return self._error_response(403, "FORBIDDEN", f"Tenant mismatch: token={token_tenant}, request={tenant_id}")
            
            # Attach claims to request state
            request.state.user = claims
            request.state.tenant_id = tenant_id
            
            # Check scopes based on endpoint
            required_scope = self._get_required_scope(request)
            if required_scope and required_scope not in claims.get("scopes", []):
                return self._error_response(403, "FORBIDDEN", f"Missing required scope: {required_scope}")
            
            response = await call_next(request)
            return response
            
        except Exception as e:
            # Catch any unexpected errors
            return self._error_response(500, "INTERNAL_ERROR", str(e))
    
    def _error_response(self, status_code: int, code: str, message: str) -> JSONResponse:
        """Create standardized error response."""
        trace_id = "unknown"
        
        error = ErrorDetail(
            code=code,
            message=message,
            retryable=False,
            details=None,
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
            status_code=status_code,
            content=envelope.model_dump(),
        )
    
    def _get_required_scope(self, request: Request) -> str:
        """Determine required scope from endpoint."""
        path = request.url.path
        method = request.method
        
        # Ingestion endpoints
        if "/ingestion" in path and method in {"POST", "PUT"}:
            return "write:ingestion"
        
        # Analytics endpoints
        if "/analytics" in path and method == "GET":
            return "read:analytics"
        
        # Student endpoints
        if "/students" in path and method == "GET":
            return "read:analytics"
        
        # Class endpoints
        if "/classes" in path and method == "GET":
            return "read:analytics"
        
        # No scope required for other endpoints
        return ""