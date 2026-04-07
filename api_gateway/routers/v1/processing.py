"""Processing service proxy endpoints."""

import time
from fastapi import APIRouter, Depends, Request
from typing import Optional

from ...core.dependencies.auth import get_current_tenant
from ...clients.processing_client import ProcessingClient
from ...schemas.response.envelope import Envelope, ResponseMeta
from ...config.settings import get_settings


router = APIRouter(prefix="/v1/processing", tags=["processing"])
settings = get_settings()


@router.post("/run", response_model=Envelope[dict])
async def run_processing(
    request: Request,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Trigger analytics processing for a tenant.
    
    This endpoint processes raw ingestion data to compute:
    - Student and subject aggregates
    - M1 analytics (z-scores, percentiles)
    - Predictive analytics (risk probability, forecasts)
    
    Args:
        request: FastAPI request object containing the JSON body
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing processing results with records processed count
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    # Parse request body
    body = await request.json()
    mode = body.get("mode", "batch")
    
    # Ensure tenant consistency
    if body.get("tenant_id") != tenant_id:
        body["tenant_id"] = tenant_id
    
    # Call processing service
    client = ProcessingClient(settings.services.processing_url)
    result = await client.run_processing(
        tenant_id=tenant_id,
        mode=mode,
    )
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=result,
        error=None,
        meta=meta,
    )


@router.get("/status", response_model=Envelope[dict])
async def get_processing_status(
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Get processing service status and last run information.
    
    Args:
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope containing processing status and metrics
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = ProcessingClient(settings.services.processing_url)
    status = await client.get_status(tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=status,
        error=None,
        meta=meta,
    )


@router.post("/reset", response_model=Envelope[dict])
async def reset_processing(
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Reset processing state for a tenant (clear aggregates and analytics).
    
    Args:
        tenant: (tenant_id, claims) from auth
    
    Returns:
        Envelope confirming reset operation
    """
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = ProcessingClient(settings.services.processing_url)
    result = await client.reset_processing(tenant_id)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=result,
        error=None,
        meta=meta,
    )