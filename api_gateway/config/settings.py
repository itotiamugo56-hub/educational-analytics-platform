"""Pydantic settings with validation."""

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


class AuthSettings(BaseSettings):
    """Authentication configuration."""
    
    jwt_public_key: str = Field("test-key-123")
    jwt_algorithm: str = Field("HS256")
    jwt_issuer: str = Field("analytics")
    jwt_audience: str = Field("gateway")
    
    class Config:
        # Only load from env vars with AUTH_ prefix
        env_prefix = "AUTH_"
        extra = "ignore"


class RateLimitSettings(BaseSettings):
    """Rate limiting configuration."""
    
    user_limit: int = Field(120)
    tenant_limit: int = Field(1000)
    window_seconds: int = Field(60)
    
    class Config:
        env_prefix = "RATE_"
        extra = "ignore"


class ServiceSettings(BaseSettings):
    """Downstream service URLs."""
    
    analytics_url: str = Field("http://localhost:8001")
    ingestion_url: str = Field("http://localhost:8002")
    processing_url: str = Field("http://localhost:8003")
    alert_url: str = Field("http://localhost:8004")
    timeout_seconds: int = Field(30)
    
    class Config:
        env_prefix = "SERVICE_"
        extra = "ignore"


class Settings(BaseSettings):
    """Master settings."""
    
    app_name: str = "API Gateway"
    debug: bool = True
    version: str = "1.0.0"
    allowed_hosts: List[str] = Field(["*"])
    allowed_origins: List[str] = Field(["http://localhost:5173", "http://127.0.0.1:5173"])
    
    auth: AuthSettings = AuthSettings()
    rate_limit: RateLimitSettings = RateLimitSettings()
    services: ServiceSettings = ServiceSettings()
    
    class Config:
        env_file = ".env"
        env_nested_delimiter = "__"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Cache settings for performance."""
    return Settings()