"""Teacher analytics endpoints."""

import time
from typing import Optional
from fastapi import APIRouter, Depends, Query

from ...core.dependencies.auth import get_current_tenant
from ...clients.analytics_client import AnalyticsClient
from ...schemas.response.envelope import Envelope, ResponseMeta
from ...config.settings import get_settings


router = APIRouter(prefix="/v1/teachers", tags=["teachers"])
settings = get_settings()


@router.get("/{teacher_id}/effectiveness", response_model=Envelope[dict])
async def get_teacher_effectiveness(
    teacher_id: str,
    tenant: tuple = Depends(get_current_tenant),
    subject_id: str = Query(..., description="Subject to analyze"),
) -> Envelope[dict]:
    """Analyze teacher effectiveness across classes.
    
    Shows improvement rates, risk reduction, and class performance.
    
    Args:
        teacher_id: Teacher identifier
        tenant: (tenant_id, claims) from auth
        subject_id: Subject to analyze effectiveness for
    
    Returns:
        Envelope containing effectiveness metrics and class breakdown
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    effectiveness = await client.get_teacher_effectiveness(teacher_id, subject_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=effectiveness, error=None, meta=meta)


@router.get("/compare", response_model=Envelope[dict])
async def compare_teachers_by_subject(
    tenant: tuple = Depends(get_current_tenant),
    subject_id: str = Query(..., description="Subject to compare teachers for"),
) -> Envelope[dict]:
    """Compare effectiveness across teachers for the same subject.
    
    Args:
        tenant: (tenant_id, claims) from auth
        subject_id: Subject to compare across teachers
    
    Returns:
        Envelope containing teacher comparison and insights
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    comparison = await client.compare_teachers(subject_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=comparison, error=None, meta=meta)