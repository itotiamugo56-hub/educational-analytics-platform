from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from ingestion.db import get_db
from analytics.engine import compute_student_metrics
from analytics.aggregation import compute_class_metrics
from analytics.predictive import PredictiveAnalytics
from analytics.aggregation_advanced import compute_class_advanced
from analytics.trajectory import compute_student_trajectory, compute_class_trajectory
from analytics.advanced import compute_subject_correlations, compute_class_correlation_matrix
from analytics.early_warning import EarlyWarningSystem
from analytics.teacher_analytics import compute_teacher_effectiveness, compare_teachers

from ingestion.repository import fetch_student_features, fetch_class_student_features, fetch_model_params

router = APIRouter(prefix="/v1/analytics", tags=["analytics"])


@router.get("/debug/aggregates")
def debug_aggregates(tenant_id: str, class_id: str = None, db: Session = Depends(get_db)):
    """
    Debug endpoint to check aggregates table data.
    """
    query = """
        SELECT student_id, subject_id, class_id, mean, variance, attendance_count, trend_slope
        FROM aggregates 
        WHERE tenant_id = :tenant_id
    """
    params = {"tenant_id": tenant_id}
    if class_id:
        query += " AND class_id = :class_id"
        params["class_id"] = class_id
    query += " ORDER BY student_id, subject_id"
    
    result = db.execute(text(query), params)
    rows = result.fetchall()
    return {
        "count": len(rows),
        "rows": [dict(row._mapping) for row in rows]
    }


@router.get("/debug/raw_ingestion")
def debug_raw_ingestion(tenant_id: str, db: Session = Depends(get_db)):
    """
    Debug endpoint to check raw_ingestion table data.
    """
    result = db.execute(text("""
        SELECT id, student_id, class_id, subject_id, score, timestamp
        FROM raw_ingestion
        WHERE tenant_id = :tenant_id
        ORDER BY timestamp DESC
        LIMIT 20
    """), {"tenant_id": tenant_id})
    rows = result.fetchall()
    return {
        "count": len(rows),
        "rows": [dict(row._mapping) for row in rows]
    }


@router.get("/student/{student_id}")
def get_student_analytics(student_id: str, tenant_id: str = None, db: Session = Depends(get_db)):
    """
    Returns student analytics with separated layers:
    - descriptive: mean, variance
    - comparative: z_score, percentile
    - predictive: risk_probability, predicted_score, confidence_interval_lower, confidence_interval_upper
    """
    if not tenant_id:
        raise HTTPException(status_code=400, detail="tenant_id query parameter is required")

    # Check minimum data requirement from aggregates (where data is actually stored)
    count_result = db.execute(text("""
        SELECT COUNT(*) as record_count
        FROM aggregates
        WHERE tenant_id = :tenant_id AND student_id = :student_id AND student_id != 'aggregate'
    """), {"tenant_id": tenant_id, "student_id": student_id})
    record_count = count_result.fetchone().record_count
    
    if record_count < 2:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient data for student {student_id} (tenant {tenant_id}). "
                   f"Found {record_count} aggregate record(s). Minimum 2 records required for meaningful analytics."
        )

    # Query the M1 analytics persisted by persist_m1_analytics()
    result = db.execute(text("""
        SELECT subject_id, metric_name, metric_value, timestamp
        FROM analytics_results
        WHERE tenant_id = :tenant_id
          AND entity_type = 'student'
          AND entity_id = :student_id
        ORDER BY subject_id, metric_name
    """), {"tenant_id": tenant_id, "student_id": student_id})

    rows = result.fetchall()

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No analytics computed yet for student {student_id} (tenant {tenant_id}). "
                   f"Call POST /v1/processing/run first with some records."
        )

    # Group by subject and separate by layer
    analytics: Dict[str, Dict[str, Any]] = {}
    for subject_id, metric_name, metric_value, ts in rows:
        subj_key = subject_id or "overall"
        if subj_key not in analytics:
            analytics[subj_key] = {
                "subject_id": subj_key,
                "timestamp": ts,
                "descriptive": {},
                "comparative": {},
                "predictive": {}
            }
        
        # Separate metrics into layers with standardized naming
        if metric_name in ["mean", "variance"]:
            analytics[subj_key]["descriptive"][metric_name] = float(metric_value)
        elif metric_name in ["z_score", "percentile"]:
            analytics[subj_key]["comparative"][metric_name] = float(metric_value)
        elif metric_name in ["risk_probability", "forecast_score", "forecast_ci_lower", "forecast_ci_upper"]:
            # Standardize naming: forecast_score → predicted_score
            if metric_name == "forecast_score":
                analytics[subj_key]["predictive"]["predicted_score"] = float(metric_value)
            elif metric_name == "forecast_ci_lower":
                analytics[subj_key]["predictive"]["confidence_interval_lower"] = float(metric_value)
            elif metric_name == "forecast_ci_upper":
                analytics[subj_key]["predictive"]["confidence_interval_upper"] = float(metric_value)
            else:
                analytics[subj_key]["predictive"][metric_name] = float(metric_value)

    # Get predictive metrics from analytics_results if not already present
    for subj_key in analytics:
        if not analytics[subj_key]["predictive"]:
            pred_result = db.execute(text("""
                SELECT metric_name, metric_value
                FROM analytics_results
                WHERE tenant_id = :tenant_id
                  AND entity_type = 'student'
                  AND entity_id = :student_id
                  AND subject_id = :subject_id
                  AND metric_name IN ('risk_probability', 'forecast_score', 'forecast_ci_lower', 'forecast_ci_upper')
            """), {"tenant_id": tenant_id, "student_id": student_id, "subject_id": subj_key})
            for pred_metric_name, pred_metric_value in pred_result.fetchall():
                if pred_metric_name == "forecast_score":
                    analytics[subj_key]["predictive"]["predicted_score"] = float(pred_metric_value)
                elif pred_metric_name == "forecast_ci_lower":
                    analytics[subj_key]["predictive"]["confidence_interval_lower"] = float(pred_metric_value)
                elif pred_metric_name == "forecast_ci_upper":
                    analytics[subj_key]["predictive"]["confidence_interval_upper"] = float(pred_metric_value)
                else:
                    analytics[subj_key]["predictive"][pred_metric_name] = float(pred_metric_value)

    # Add data quality warning if needed
    warnings = []
    if record_count < 5:
        warnings.append({
            "code": "LOW_DATA_POINTS",
            "message": f"Only {record_count} aggregate record(s) available. Analytics may be less reliable."
        })

    response = {
        "student_id": student_id,
        "tenant_id": tenant_id,
        "analytics": list(analytics.values())
    }
    
    if warnings:
        response["warnings"] = warnings
    
    return response


@router.get("/class/{class_id}")
def get_class_analytics(class_id: str, tenant_id: str):
    """
    Returns aggregated metrics for a class with complete analytics:
    - mean_score, standard_deviation (descriptive)
    - risk_ratio, mean_risk_probability (predictive aggregates)
    """
    student_scores = fetch_class_student_features(tenant_id, class_id)
    if not student_scores:
        raise HTTPException(status_code=404, detail="Class not found or no student data")
    
    # Check minimum data requirement
    if len(student_scores) < 2:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient data for class {class_id} (tenant {tenant_id}). "
                   f"Found {len(student_scores)} student(s). Minimum 2 students required for meaningful class analytics."
        )
    
    # Get base class metrics
    class_metrics = compute_class_metrics(tenant_id, class_id, student_scores)
    
    # Standardize naming: std_dev → standard_deviation
    if "std_dev" in class_metrics:
        class_metrics["standard_deviation"] = class_metrics.pop("std_dev")
    
    # Calculate additional predictive aggregates
    db = next(get_db())
    try:
        # Get all risk probabilities for students in this class
        risk_result = db.execute(text("""
            SELECT metric_value
            FROM analytics_results
            WHERE tenant_id = :tenant_id
              AND entity_type = 'student'
              AND entity_id IN (
                  SELECT student_id FROM aggregates 
                  WHERE tenant_id = :tenant_id AND class_id = :class_id AND student_id != 'aggregate'
              )
              AND subject_id = 'overall'
              AND metric_name = 'risk_probability'
        """), {"tenant_id": tenant_id, "class_id": class_id})
        
        risk_values = [row[0] for row in risk_result.fetchall()]
        
        if risk_values:
            mean_risk = sum(risk_values) / len(risk_values)
            # risk_ratio = high_risk_students / total_students (threshold 0.5)
            high_risk_count = sum(1 for r in risk_values if r > 0.5)
            risk_ratio = high_risk_count / len(risk_values)
        else:
            mean_risk = 0.0
            risk_ratio = 0.0
        
        class_metrics["mean_risk_probability"] = mean_risk
        class_metrics["risk_ratio"] = risk_ratio
        
    finally:
        db.close()
    
    # Add data quality warning if needed
    if len(student_scores) < 5:
        class_metrics["warning"] = {
            "code": "LOW_STUDENT_COUNT",
            "message": f"Only {len(student_scores)} student(s) in class. Aggregates may be less reliable."
        }
    
    return class_metrics


@router.get("/class/{class_id}/advanced")
def get_class_advanced(class_id: str, tenant_id: str, n_clusters: int = 3):
    """
    Returns advanced analytics for a class:
    - Student clusters
    - Anomaly scores
    - Correlation matrix
    """
    student_features = fetch_class_student_features(tenant_id, class_id)
    if not student_features:
        raise HTTPException(status_code=404, detail="Class not found or no data")
    
    # Check minimum data requirement for clustering
    if len(student_features) < n_clusters:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient data for clustering. Found {len(student_features)} student(s), "
                   f"but n_clusters={n_clusters}. Minimum {n_clusters} students required."
        )
    
    adv_metrics = compute_class_advanced(tenant_id, class_id, student_features, n_clusters)
    
    # Standardize naming in correlation matrix
    if "correlation_matrix" in adv_metrics:
        standardized_corr = {}
        for key, value in adv_metrics["correlation_matrix"].items():
            # Rename keys to be more readable
            new_key = key.replace("risk_probability", "risk")
            standardized_corr[new_key] = value
        adv_metrics["correlation_matrix"] = standardized_corr
    
    return adv_metrics


@router.get("/student/{student_id}/trajectory")
def get_student_trajectory(
    student_id: str,
    tenant_id: str,
    subject_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get student's learning trajectory over time.
    
    Shows trend, improvement rate, and predictions for future assessments.
    """
    return compute_student_trajectory(student_id, tenant_id, db, subject_id)


@router.get("/class/{class_id}/trajectory")
def get_class_trajectory(
    class_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Get class-level learning trajectory.
    
    Aggregates student trends to show overall class direction.
    """
    return compute_class_trajectory(class_id, tenant_id, db)


@router.get("/student/{student_id}/correlations")
def get_student_correlations(
    student_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Get subject correlations for a student.
    
    Reveals which subjects influence each other.
    """
    return compute_subject_correlations(student_id, tenant_id, db)


@router.get("/class/{class_id}/correlations")
def get_class_correlations(
    class_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Get correlation matrix for all subjects in a class.
    
    Identifies interdependent subjects at the class level.
    """
    return compute_class_correlation_matrix(class_id, tenant_id, db)


@router.get("/class/{class_id}/early-warning")
def get_early_warnings(
    class_id: str,
    tenant_id: str,
    risk_threshold: float = 0.5,
    db: Session = Depends(get_db)
):
    """
    Scan class for at-risk students.
    
    Returns alerts with severity levels and recommended interventions.
    """
    warning_system = EarlyWarningSystem(db, tenant_id)
    return warning_system.scan_class(class_id, risk_threshold)


@router.get("/student/{student_id}/alert")
def get_student_alert(
    student_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed alert for a specific student.
    """
    warning_system = EarlyWarningSystem(db, tenant_id)
    return warning_system.get_student_alert(student_id)


@router.get("/teacher/{teacher_id}/effectiveness")
def get_teacher_effectiveness(
    teacher_id: str,
    subject_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Analyze teacher effectiveness across classes.
    
    Shows improvement rates, risk reduction, and class performance.
    """
    return compute_teacher_effectiveness(teacher_id, subject_id, tenant_id, db)


@router.get("/teachers/compare")
def compare_teachers_by_subject(
    subject_id: str,
    tenant_id: str,
    db: Session = Depends(get_db)
):
    """
    Compare effectiveness across teachers for the same subject.
    """
    return compare_teachers(subject_id, tenant_id, db)