# alert_service/api/alerts.py
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from typing import Optional, List
import sys
import os
import uuid

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.db import get_db_connection
from utils.tracing import get_trace_id
import time

router = APIRouter(prefix="/v1/alerts", tags=["alerts"])

async def get_current_tenant(x_tenant_id: str = Header(...)):
    """Extract tenant ID from header"""
    return x_tenant_id

@router.get("/student/{student_id}")
async def get_student_alerts(
    student_id: str,
    severity: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    resolved: Optional[bool] = Query(None, description="Filter by resolved status. If not provided, returns all alerts."),
    tenant_id: str = Depends(get_current_tenant)
):
    """Get alerts for a specific student. If resolved parameter is not provided, returns all alerts (both resolved and unresolved)."""
    
    start_time = time.time()
    conn = get_db_connection()
    
    try:
        with conn.cursor() as cur:
            query = """
                SELECT alert_id, alert_type, severity, metric_used, metric_value,
                       recommendation, timestamp, resolved, created_at, subject_id
                FROM alerts
                WHERE tenant_id = %s AND entity_type = 'student' AND entity_id = %s
            """
            params = [tenant_id, student_id]
            
            # Only add resolved filter if explicitly provided
            if resolved is not None:
                query += " AND resolved = %s"
                params.append(resolved)
            
            if severity:
                query += " AND severity = %s"
                params.append(severity)
            
            query += " ORDER BY timestamp DESC LIMIT 100"
            
            cur.execute(query, params)
            
            alerts = []
            for row in cur.fetchall():
                alerts.append({
                    "alert_id": row['alert_id'],
                    "alert_type": row['alert_type'],
                    "severity": row['severity'],
                    "metric_used": row['metric_used'],
                    "metric_value": row['metric_value'],
                    "recommendation": row['recommendation'],
                    "timestamp": row['timestamp'],
                    "resolved": row['resolved'],
                    "created_at": row['created_at'].isoformat() if row['created_at'] else None,
                    "subject_id": row['subject_id']
                })
            
            return {
                "status": "success",
                "data": {
                    "student_id": student_id,
                    "alerts": alerts,
                    "count": len(alerts)
                },
                "meta": {
                    "trace_id": get_trace_id(),
                    "latency_ms": int((time.time() - start_time) * 1000)
                },
                "error": None
            }
    finally:
        conn.close()

@router.get("/class/{class_id}")
async def get_class_alerts(
    class_id: str,
    severity: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    tenant_id: str = Depends(get_current_tenant)
):
    """Get class-level alert summary"""
    
    start_time = time.time()
    conn = get_db_connection()
    
    try:
        with conn.cursor() as cur:
            # Get alert summary by student
            cur.execute("""
                SELECT 
                    entity_id as student_id,
                    COUNT(*) as total_alerts,
                    COUNT(CASE WHEN severity = 'high' THEN 1 END) as high,
                    COUNT(CASE WHEN severity = 'medium' THEN 1 END) as medium,
                    COUNT(CASE WHEN severity = 'low' THEN 1 END) as low,
                    array_agg(DISTINCT alert_type) as alert_types
                FROM alerts
                WHERE tenant_id = %s AND entity_type = 'student' 
                AND entity_id IN (
                    SELECT student_id FROM aggregates 
                    WHERE class_id = %s AND tenant_id = %s
                )
                AND resolved = FALSE
                GROUP BY entity_id
                ORDER BY high DESC, medium DESC
                LIMIT 50
            """, (tenant_id, class_id, tenant_id))
            
            student_summary = []
            for row in cur.fetchall():
                student_summary.append({
                    "student_id": row['student_id'],
                    "total_alerts": row['total_alerts'],
                    "high": row['high'],
                    "medium": row['medium'],
                    "low": row['low'],
                    "alert_types": row['alert_types']
                })
            
            # Get overall class stats
            cur.execute("""
                SELECT 
                    COUNT(DISTINCT entity_id) as students_with_alerts,
                    COUNT(*) as total_active_alerts,
                    COUNT(CASE WHEN severity = 'high' THEN 1 END) as high_priority,
                    COUNT(CASE WHEN severity = 'medium' THEN 1 END) as medium_priority
                FROM alerts
                WHERE tenant_id = %s AND entity_type = 'student'
                AND entity_id IN (
                    SELECT student_id FROM aggregates 
                    WHERE class_id = %s AND tenant_id = %s
                )
                AND resolved = FALSE
            """, (tenant_id, class_id, tenant_id))
            
            stats = cur.fetchone()
            
            return {
                "status": "success",
                "data": {
                    "class_id": class_id,
                    "summary": {
                        "students_with_alerts": stats['students_with_alerts'],
                        "total_active_alerts": stats['total_active_alerts'],
                        "high_priority": stats['high_priority'],
                        "medium_priority": stats['medium_priority']
                    },
                    "student_alerts": student_summary
                },
                "meta": {
                    "trace_id": get_trace_id(),
                    "latency_ms": int((time.time() - start_time) * 1000)
                },
                "error": None
            }
    finally:
        conn.close()

@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    resolution_note: Optional[str] = None,
    tenant_id: str = Depends(get_current_tenant)
):
    """Mark alert as resolved"""
    
    # Validate alert_id is not "undefined" or empty
    if not alert_id or alert_id == "undefined" or alert_id == "null" or alert_id.strip() == "":
        raise HTTPException(
            status_code=400, 
            detail="Invalid alert_id: must be a valid UUID"
        )
    
    # Validate UUID format (optional but helpful)
    try:
        uuid.UUID(alert_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid alert_id format: {alert_id} must be a valid UUID"
        )
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE alerts
                SET resolved = TRUE, resolved_at = %s, resolution_note = %s
                WHERE alert_id = %s AND tenant_id = %s AND resolved = FALSE
                RETURNING alert_id
            """, (int(time.time()), resolution_note, alert_id, tenant_id))
            
            result = cur.fetchone()
            if result:
                conn.commit()
                return {
                    "status": "success",
                    "data": {"alert_id": alert_id, "resolved": True},
                    "error": None,
                    "meta": {"trace_id": get_trace_id(), "latency_ms": 0}
                }
            else:
                raise HTTPException(status_code=404, detail="Alert not found or already resolved")
    finally:
        conn.close()