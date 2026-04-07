"""HTTP client for Person A's ingestion service."""

import httpx
from typing import Optional
from fastapi import BackgroundTasks

from ..core.exceptions.api_exceptions import DownstreamServiceError
from ..schemas.request.ingestion import IngestionRecord, IngestionBatch, IngestionResponse


class IngestionClient:
    """Client for ingestion service (Person A)."""
    
    def __init__(self, base_url: str, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
    
    async def health_check(self) -> bool:
        """Check if ingestion service is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/health")
                response.raise_for_status()
                return True
        except Exception:
            return False
    
    async def ingest_record(
        self,
        record: IngestionRecord,
        background_tasks: BackgroundTasks,
    ) -> IngestionResponse:
        """Proxy single record to ingestion service."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/ingestion/record",
                    json=record.model_dump(),
                )
                response.raise_for_status()
                data = response.json()
                return IngestionResponse(**data)
        except httpx.HTTPError as e:
            raise DownstreamServiceError("ingestion", str(e))
    
    async def ingest_batch(
        self,
        batch: IngestionBatch,
        background_tasks: BackgroundTasks,
    ) -> dict:
        """Proxy batch to ingestion service."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/ingestion/batch",
                    json=batch.model_dump(),
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            raise DownstreamServiceError("ingestion", str(e))