"""JWT utility functions."""

from typing import Dict, Any, Optional
from jose import jwt, JWTError
from datetime import datetime, timedelta


def decode_token(
    token: str,
    public_key: str,
    algorithm: str = "RS256",
    audience: Optional[str] = None,
    issuer: Optional[str] = None,
) -> Dict[str, Any]:
    """Decode and validate JWT token."""
    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=[algorithm],
            audience=audience,
            issuer=issuer,
        )
        return payload
    except JWTError as e:
        raise ValueError(f"Invalid token: {str(e)}")


def encode_token(
    claims: Dict[str, Any],
    private_key: str,
    algorithm: str = "RS256",
    expires_in_seconds: int = 3600,
) -> str:
    """Encode JWT token (for testing only - not used in production)."""
    claims["exp"] = datetime.utcnow() + timedelta(seconds=expires_in_seconds)
    return jwt.encode(claims, private_key, algorithm=algorithm)


def extract_tenant(token_payload: Dict[str, Any]) -> str:
    """Extract tenant ID from token payload."""
    tenant_id = token_payload.get("tenant_id")
    if not tenant_id:
        raise ValueError("Token missing tenant_id claim")
    return tenant_id


def has_scope(token_payload: Dict[str, Any], required_scope: str) -> bool:
    """Check if token has required scope."""
    scopes = token_payload.get("scopes", [])
    return required_scope in scopes