"""Processing service client."""

import httpx
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class ProcessingClient:
    """Client for the Processing Service (Person C)."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.timeout = 60.0  # Processing can take time
    
    async def run_processing(
        self,
        tenant_id: str,
        mode: str = "batch",
    ) -> Dict[str, Any]:
        """Trigger processing for a tenant.
        
        Args:
            tenant_id: Tenant identifier
            mode: Processing mode ("batch" or "incremental")
        
        Returns:
            Processing results with records_processed and aggregates
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/v1/processing/run",
                    json={
                        "mode": mode,
                        "tenant_id": tenant_id,
                    },
                    headers={
                        "X-Tenant-ID": tenant_id,
                    }
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Processing service error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Processing client error: {e}")
                raise
    
    async def get_status(self, tenant_id: str) -> Dict[str, Any]:
        """Get processing status for a tenant.
        
        Args:
            tenant_id: Tenant identifier
        
        Returns:
            Status information including last run timestamp and record counts
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/v1/processing/status",
                    params={"tenant_id": tenant_id},
                    headers={
                        "X-Tenant-ID": tenant_id,
                    }
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Processing status error: {e.response.status_code}")
                return {"status": "unknown", "error": str(e)}
            except Exception as e:
                logger.error(f"Processing status client error: {e}")
                return {"status": "unknown", "error": str(e)}
    
    async def reset_processing(self, tenant_id: str) -> Dict[str, Any]:
        """Reset processing state for a tenant.
        
        Args:
            tenant_id: Tenant identifier
        
        Returns:
            Confirmation of reset operation
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/v1/processing/reset",
                    json={"tenant_id": tenant_id},
                    headers={
                        "X-Tenant-ID": tenant_id,
                    }
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Processing reset error: {e.response.status_code}")
                raise
            except Exception as e:
                logger.error(f"Processing reset client error: {e}")
                raise
    
    async def health_check(self) -> bool:
        """Check if processing service is healthy."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/v1/health")
                return response.status_code == 200
        except Exception:
            return False