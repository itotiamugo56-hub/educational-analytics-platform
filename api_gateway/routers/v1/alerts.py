from fastapi import APIRouter, Depends, HTTPException, Header, Query
from typing import Optional, List
import httpx
from pydantic import BaseModel
from ...config.settings import get_settings

router = APIRouter(prefix="/v1/alerts", tags=["alerts"])
settings = get_settings()
ALERT_SERVICE_URL = "http://localhost:8004"

# Define request model for threshold updates
class ThresholdUpdate(BaseModel):
    metric: str
    low_threshold: Optional[float] = None
    medium_threshold: Optional[float] = None
    high_threshold: Optional[float] = None
    enabled: Optional[bool] = None

@router.get("/student/{student_id}")
async def get_student_alerts(
    student_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    severity: Optional[str] = Query(None),
    resolved: Optional[bool] = Query(None)
):
    """Proxy to alert service - get student alerts"""
    async with httpx.AsyncClient() as client:
        params = {}
        if severity:
            params["severity"] = severity
        if resolved is not None:
            params["resolved"] = str(resolved).lower()
        
        response = await client.get(
            f"{ALERT_SERVICE_URL}/v1/alerts/student/{student_id}",
            params=params,
            headers={"X-Tenant-ID": tenant_id}
        )
        return response.json()

@router.get("/class/{class_id}")
async def get_class_alerts(
    class_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to alert service - get class alert summary"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ALERT_SERVICE_URL}/v1/alerts/class/{class_id}",
            headers={"X-Tenant-ID": tenant_id}
        )
        return response.json()

@router.get("/thresholds")
async def get_alert_thresholds(
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to alert service - get thresholds"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ALERT_SERVICE_URL}/v1/alerts/thresholds",
            headers={"X-Tenant-ID": tenant_id}
        )
        return response.json()

@router.post("/thresholds/update")
async def update_alert_thresholds(
    updates: List[ThresholdUpdate],
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to alert service - update thresholds"""
    async with httpx.AsyncClient() as client:
        # Convert to dict for JSON serialization
        updates_dict = [u.dict() for u in updates]
        response = await client.post(
            f"{ALERT_SERVICE_URL}/v1/alerts/thresholds/update",
            json=updates_dict,
            headers={"X-Tenant-ID": tenant_id}
        )
        return response.json()

@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    resolution_note: Optional[str] = None,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to alert service - resolve an alert"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{ALERT_SERVICE_URL}/v1/alerts/{alert_id}/resolve",
            json={"resolution_note": resolution_note},
            headers={"X-Tenant-ID": tenant_id}
        )
        return response.json()