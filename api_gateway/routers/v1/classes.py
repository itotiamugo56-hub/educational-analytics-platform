"""Class analytics endpoints."""

import time
from typing import Optional, Union
from fastapi import APIRouter, Depends, Query

from ...core.dependencies.auth import get_current_tenant
from ...clients.analytics_client import AnalyticsClient
from ...schemas.response.envelope import Envelope, ResponseMeta
from ...schemas.response.class_ import ClassAnalyticsResponse, AdvancedClassAnalytics
from ...config.settings import get_settings


router = APIRouter(prefix="/v1/classes", tags=["classes"])
settings = get_settings()


@router.get("/{class_id}/analytics")
async def get_class_analytics(
    class_id: str,
    tenant: tuple = Depends(get_current_tenant),
    advanced: bool = Query(False, description="Include advanced metrics (clustering, anomalies)"),
):
    """Get class-level analytics.
    
    Args:
        class_id: Class identifier
        tenant: (tenant_id, claims) from auth
        advanced: Include advanced analytics (M3 features)
    
    Returns:
        Envelope containing class analytics
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    
    if advanced:
        analytics = await client.get_class_analytics_advanced(class_id, tenant_id)
        response_model = AdvancedClassAnalytics
    else:
        analytics = await client.get_class_analytics(class_id, tenant_id)
        response_model = ClassAnalyticsResponse
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=analytics,
        error=None,
        meta=meta,
    )


@router.get("/{class_id}/trajectory", response_model=Envelope[dict])
async def get_class_trajectory(
    class_id: str,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Get class-level learning trajectory.
    
    Aggregates student trends to show overall class direction.
    
    Args:
        class_id: Class identifier
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing class trajectory with trend analysis
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    trajectory = await client.get_class_trajectory(class_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=trajectory, error=None, meta=meta)


@router.get("/{class_id}/correlations", response_model=Envelope[dict])
async def get_class_correlations(
    class_id: str,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Get correlation matrix for all subjects in a class.
    
    Identifies interdependent subjects at the class level.
    
    Args:
        class_id: Class identifier
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing correlation matrix and insights
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    correlations = await client.get_class_correlations(class_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=correlations, error=None, meta=meta)


@router.get("/{class_id}/early-warning", response_model=Envelope[dict])
async def get_class_early_warning(
    class_id: str,
    tenant: tuple = Depends(get_current_tenant),
    risk_threshold: float = Query(0.5, ge=0, le=1, description="Risk probability threshold"),
) -> Envelope[dict]:
    """Get early warning alerts for all students in class.
    
    Returns at-risk students with severity levels and recommended interventions.
    
    Args:
        class_id: Class identifier
        tenant: (tenant_id, claims) from auth
        risk_threshold: Threshold for high-risk flag (0-1)
    
    Returns:
        Envelope containing alerts, severity breakdown, and action summary
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    alerts = await client.get_class_early_warning(class_id, tenant_id, risk_threshold)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=alerts, error=None, meta=meta)