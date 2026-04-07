"""Authentication dependencies for FastAPI routes."""

from typing import Dict, Any, Tuple, Optional
from fastapi import Header, Request
from jose import jwt, JWTError

from ...config.settings import get_settings
from ...core.exceptions.api_exceptions import UnauthorizedError, ForbiddenError, TenantIsolationError


settings = get_settings()


def verify_jwt(
    token: str,
    secret: str,
    algorithm: str = "HS256",
    audience: Optional[str] = None,
    issuer: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate JWT and return claims.
    
    Args:
        token: JWT token string
        secret: Secret key for HS256 or public key for RS256
        algorithm: JWT algorithm (HS256, RS256, etc.)
        audience: Expected audience claim
        issuer: Expected issuer claim
    
    Returns:
        Decoded JWT claims
    
    Raises:
        UnauthorizedError: Invalid token
    """
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            audience=audience,
            issuer=issuer,
        )
        return payload
    except JWTError as e:
        raise UnauthorizedError(f"Invalid token: {str(e)}")


async def get_current_tenant(
    request: Request,
    authorization: str = Header(...),
    x_tenant_id: str = Header(...),
) -> Tuple[str, Dict[str, Any]]:
    """Extract and validate tenant from token and header.
    
    Returns:
        Tuple of (tenant_id, token_claims)
    
    Raises:
        UnauthorizedError: Invalid token
        ForbiddenError: Token expired or invalid scopes
        TenantIsolationError: Tenant mismatch
    """
    # Extract token
    if not authorization.startswith("Bearer "):
        raise UnauthorizedError("Invalid authorization header format")
    
    token = authorization.replace("Bearer ", "")
    claims = verify_jwt(
        token,
        secret=settings.auth.jwt_public_key,
        algorithm=settings.auth.jwt_algorithm,
        audience=settings.auth.jwt_audience,
        issuer=settings.auth.jwt_issuer,
    )
    
    # Validate tenant isolation
    token_tenant = claims.get("tenant_id")
    if not token_tenant:
        raise ForbiddenError("Token missing tenant_id claim")
    
    if token_tenant != x_tenant_id:
        raise TenantIsolationError(x_tenant_id)
    
    # Validate scopes based on request method/path
    required_scope = _get_required_scope(request)
    if required_scope and required_scope not in claims.get("scopes", []):
        raise ForbiddenError(f"Missing required scope: {required_scope}")
    
    return x_tenant_id, claims


def _get_required_scope(request: Request) -> str:
    """Determine required scope based on endpoint."""
    path = request.url.path
    method = request.method
    
    if "/ingestion" in path and method == "POST":
        return "write:ingestion"
    elif "/analytics" in path and method == "GET":
        return "read:analytics"
    elif "/students" in path and method == "GET":
        return "read:analytics"
    elif "/classes" in path and method == "GET":
        return "read:analytics"
    
    return ""