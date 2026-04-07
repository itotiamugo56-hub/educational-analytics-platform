"""Student analytics endpoints."""

import time
from typing import Optional
from fastapi import APIRouter, Depends, Query

from ...core.dependencies.auth import get_current_tenant
from ...clients.analytics_client import AnalyticsClient
from ...schemas.response.envelope import Envelope, ResponseMeta
from ...schemas.response.student import StudentAnalyticsResponse
from ...core.exceptions.api_exceptions import InvalidInputError
from ...config.settings import get_settings


router = APIRouter(prefix="/v1/students", tags=["students"])
settings = get_settings()


@router.get("/{student_id}/analytics", response_model=Envelope[StudentAnalyticsResponse])
async def get_student_analytics(
    student_id: str,
    tenant: tuple = Depends(get_current_tenant),
    min_score: Optional[float] = Query(None, ge=0, le=100),
    max_score: Optional[float] = Query(None, ge=0, le=100),
    limit: int = Query(50, ge=1, le=100),
) -> Envelope[StudentAnalyticsResponse]:
    """Get student-level analytics with optional filtering.
    
    Args:
        student_id: Student identifier
        tenant: (tenant_id, claims) from auth
        min_score: Filter subjects by minimum mean score
        max_score: Filter subjects by maximum mean score
        limit: Maximum number of subjects to return
    
    Returns:
        Envelope containing student analytics data
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    # Validate score range
    if min_score is not None and max_score is not None and min_score > max_score:
        raise InvalidInputError("min_score cannot exceed max_score")
    
    # Fetch analytics from Person C's service
    client = AnalyticsClient(settings.services.analytics_url)
    analytics = await client.get_student_analytics(
        student_id=student_id,
        tenant_id=tenant_id,
        min_score=min_score,
        max_score=max_score,
        limit=limit,
    )
    
    # Build response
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


@router.get("/{student_id}/trajectory", response_model=Envelope[dict])
async def get_student_trajectory(
    student_id: str,
    tenant: tuple = Depends(get_current_tenant),
    subject_id: Optional[str] = Query(None),
) -> Envelope[dict]:
    """Get student's learning trajectory over time.
    
    Shows trend, improvement rate, and predictions for future assessments.
    
    Args:
        student_id: Student identifier
        tenant: (tenant_id, claims) from auth
        subject_id: Optional subject filter (defaults to overall)
    
    Returns:
        Envelope containing trajectory data with trend analysis and predictions
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    trajectory = await client.get_student_trajectory(student_id, tenant_id, subject_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=trajectory, error=None, meta=meta)


@router.get("/{student_id}/correlations", response_model=Envelope[dict])
async def get_student_correlations(
    student_id: str,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Get subject correlations for a student.
    
    Reveals which subjects influence each other and identifies learning patterns.
    
    Args:
        student_id: Student identifier
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing correlation matrix and actionable insights
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    correlations = await client.get_student_correlations(student_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=correlations, error=None, meta=meta)


@router.get("/{student_id}/alert", response_model=Envelope[dict])
async def get_student_alert(
    student_id: str,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Get early warning alert for a specific student.
    
    Returns personalized risk assessment with intervention recommendations.
    
    Args:
        student_id: Student identifier
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing alert level, message, and recommended actions
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = AnalyticsClient(settings.services.analytics_url)
    alert = await client.get_student_alert(student_id, tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(status="success", data=alert, error=None, meta=meta)