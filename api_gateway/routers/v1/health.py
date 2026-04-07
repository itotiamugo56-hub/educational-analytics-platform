"""Health check endpoints."""

import time
from fastapi import APIRouter, Depends
from typing import Dict, Any

from ...clients.analytics_client import AnalyticsClient
from ...clients.ingestion_client import IngestionClient
from ...config.settings import get_settings


router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/v1/health")
async def health_check() -> Dict[str, Any]:
    """Basic health check."""
    return {
        "status": "healthy",
        "version": settings.version,
        "timestamp": time.time(),
    }


@router.get("/v1/health/ready")
async def readiness_check() -> Dict[str, Any]:
    """Readiness check - verifies downstream services."""
    status = {
        "status": "ready",
        "version": settings.version,
        "timestamp": time.time(),
        "services": {},
    }
    
    # Check analytics service
    try:
        analytics_client = AnalyticsClient(settings.services.analytics_url)
        await analytics_client.health_check()
        status["services"]["analytics"] = "healthy"
    except Exception as e:
        status["services"]["analytics"] = f"unhealthy: {str(e)}"
        status["status"] = "degraded"
    
    # Check ingestion service
    try:
        ingestion_client = IngestionClient(settings.services.ingestion_url)
        await ingestion_client.health_check()
        status["services"]["ingestion"] = "healthy"
    except Exception as e:
        status["services"]["ingestion"] = f"unhealthy: {str(e)}"
        status["status"] = "degraded"
    
    return status