"""Ingestion proxy to Person A's service."""

import time
from typing import List, Optional
from fastapi import APIRouter, Depends, Request, BackgroundTasks

from ...core.dependencies.auth import get_current_tenant
from ...clients.ingestion_client import IngestionClient
from ...schemas.request.ingestion import IngestionRecord, IngestionBatch, IngestionResponse
from ...schemas.response.envelope import Envelope, ResponseMeta
from ...config.settings import get_settings


router = APIRouter(prefix="/v1/ingestion", tags=["ingestion"])
settings = get_settings()


@router.post("/record", response_model=Envelope[IngestionResponse])
async def ingest_record(
    record: IngestionRecord,
    background_tasks: BackgroundTasks,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[IngestionResponse]:
    """Proxy single record to ingestion service."""
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = IngestionClient(settings.services.ingestion_url)
    
    # Validate tenant consistency
    if record.tenant_id != tenant_id:
        record.tenant_id = tenant_id  # Override with authenticated tenant
    
    response = await client.ingest_record(record, background_tasks)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=response,
        error=None,
        meta=meta,
    )


@router.post("/batch", response_model=Envelope[dict])
async def ingest_batch(
    batch: IngestionBatch,
    background_tasks: BackgroundTasks,
    tenant: tuple = Depends(get_current_tenant),
) -> Envelope[dict]:
    """Proxy batch ingestion."""
    start_time = time.time()
    tenant_id, claims = tenant
    
    client = IngestionClient(settings.services.ingestion_url)
    
    # Override tenant for all records
    for record in batch.records:
        record.tenant_id = tenant_id
    
    response = await client.ingest_batch(batch, background_tasks)
    
    latency_ms = int((time.time() - start_time) * 1000)
    meta = ResponseMeta(
        trace_id=claims.get("trace_id", "unknown"),
        latency_ms=latency_ms,
    )
    
    return Envelope(
        status="success",
        data=response,
        error=None,
        meta=meta,
    )