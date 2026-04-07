from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request
from fastapi.responses import JSONResponse
from typing import Optional
import httpx
from ...config.settings import get_settings

router = APIRouter(prefix="/v1/analytics", tags=["analytics"])
settings = get_settings()
ANALYTICS_SERVICE_URL = "http://localhost:8001"

@router.get("/classes")
async def list_classes(
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to analytics service - list classes"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/classes",
            headers={"X-Tenant-ID": tenant_id}
        )
        # Return with proper CORS headers
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/class/{class_id}")
async def get_class_analytics(
    class_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    advanced: bool = Query(False)
):
    """Proxy to analytics service - class analytics"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/class/{class_id}",
            params={"advanced": advanced},
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/class/{class_id}/trajectory")
async def get_class_trajectory(
    class_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to analytics service - class trajectory"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/class/{class_id}/trajectory",
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/class/{class_id}/correlations")
async def get_class_correlations(
    class_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to analytics service - class correlations"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/class/{class_id}/correlations",
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/class/{class_id}/early-warning")
async def get_class_early_warning(
    class_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    risk_threshold: float = Query(0.5, ge=0, le=1)
):
    """Proxy to analytics service - early warning"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/class/{class_id}/early-warning",
            params={"risk_threshold": risk_threshold},
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

# Add similar changes to all other endpoints...

@router.get("/student/{student_id}")
async def get_student_analytics(
    student_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    min_score: Optional[float] = Query(None),
    max_score: Optional[float] = Query(None),
    limit: int = Query(50, ge=1, le=100)
):
    """Proxy to analytics service - student analytics"""
    async with httpx.AsyncClient() as client:
        params = {}
        if min_score is not None:
            params["min_score"] = min_score
        if max_score is not None:
            params["max_score"] = max_score
        if limit:
            params["limit"] = limit
        
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/student/{student_id}",
            params=params,
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/student/{student_id}/trajectory")
async def get_student_trajectory(
    student_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    subject_id: Optional[str] = Query(None)
):
    """Proxy to analytics service - student trajectory"""
    async with httpx.AsyncClient() as client:
        params = {}
        if subject_id:
            params["subject_id"] = subject_id
        
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/student/{student_id}/trajectory",
            params=params,
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/student/{student_id}/correlations")
async def get_student_correlations(
    student_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to analytics service - student correlations"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/student/{student_id}/correlations",
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/student/{student_id}/alert")
async def get_student_alert(
    student_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID")
):
    """Proxy to analytics service - student alert"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/student/{student_id}/alert",
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/teacher/{teacher_id}/effectiveness")
async def get_teacher_effectiveness(
    teacher_id: str,
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    subject_id: str = Query(..., description="Subject to analyze")
):
    """Proxy to analytics service - teacher effectiveness"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/teacher/{teacher_id}/effectiveness",
            params={"subject_id": subject_id},
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )

@router.get("/teachers/compare")
async def compare_teachers(
    tenant_id: str = Header(..., alias="X-Tenant-ID"),
    subject_id: str = Query(..., description="Subject to compare across teachers")
):
    """Proxy to analytics service - compare teachers"""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{ANALYTICS_SERVICE_URL}/v1/analytics/teachers/compare",
            params={"subject_id": subject_id},
            headers={"X-Tenant-ID": tenant_id}
        )
        return JSONResponse(
            content=response.json(),
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Credentials": "true",
            }
        )