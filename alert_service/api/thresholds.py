# alert_service/api/thresholds.py
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.db import get_db_connection
from utils.tracing import get_trace_id
import time

router = APIRouter(prefix="/v1/alerts/thresholds", tags=["thresholds"])

async def get_current_tenant(x_tenant_id: str = Header(...)):
    """Extract tenant ID from header"""
    return x_tenant_id

class ThresholdUpdate(BaseModel):
    metric: str
    low_threshold: Optional[float] = None
    medium_threshold: Optional[float] = None
    high_threshold: Optional[float] = None
    enabled: Optional[bool] = None

@router.get("")
async def get_thresholds(
    tenant_id: str = Depends(get_current_tenant)
):
    """Get current alert thresholds for tenant"""
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT metric, low_threshold, medium_threshold, high_threshold, enabled
                FROM alert_thresholds
                WHERE tenant_id = %s
                ORDER BY metric
            """, (tenant_id,))
            
            thresholds = {}
            for row in cur.fetchall():
                thresholds[row['metric']] = {
                    "low": row['low_threshold'],
                    "medium": row['medium_threshold'],
                    "high": row['high_threshold'],
                    "enabled": row['enabled']
                }
            
            return {
                "status": "success",
                "data": thresholds,
                "error": None,
                "meta": {"trace_id": get_trace_id(), "latency_ms": 0}
            }
    finally:
        conn.close()

@router.post("/update")
async def update_thresholds(
    updates: list[ThresholdUpdate],
    tenant_id: str = Depends(get_current_tenant)
):
    """Update alert thresholds (admin only)"""
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            for update in updates:
                cur.execute("""
                    UPDATE alert_thresholds
                    SET low_threshold = COALESCE(%s, low_threshold),
                        medium_threshold = COALESCE(%s, medium_threshold),
                        high_threshold = COALESCE(%s, high_threshold),
                        enabled = COALESCE(%s, enabled),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tenant_id = %s AND metric = %s
                """, (
                    update.low_threshold, update.medium_threshold, update.high_threshold,
                    update.enabled, tenant_id, update.metric
                ))
            
            conn.commit()
            
            return {
                "status": "success",
                "data": {"updated": len(updates)},
                "error": None,
                "meta": {"trace_id": get_trace_id(), "latency_ms": 0}
            }
    finally:
        conn.close()