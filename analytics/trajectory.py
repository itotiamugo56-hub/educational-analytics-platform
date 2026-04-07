"""Student trajectory analytics for time-series tracking."""

import numpy as np
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text


def compute_student_trajectory(
    student_id: str,
    tenant_id: str,
    db: Session,
    subject_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Compute student's learning trajectory over time.
    
    Uses raw_ingestion table for historical scores with timestamps.
    
    Returns:
        - Trend (improving/declining/stable)
        - Improvement rate
        - Predictions for future terms
    """
    # Fetch historical scores from raw_ingestion table (has timestamp)
    query = """
        SELECT 
            timestamp,
            score
        FROM raw_ingestion
        WHERE tenant_id = :tenant_id
          AND student_id = :student_id
    """
    params = {"tenant_id": tenant_id, "student_id": student_id}
    
    if subject_id and subject_id != "overall":
        query += " AND subject_id = :subject_id"
        params["subject_id"] = subject_id
    
    query += " ORDER BY timestamp ASC"
    
    result = db.execute(text(query), params)
    rows = result.fetchall()
    
    if len(rows) < 2:
        return {
            "student_id": student_id,
            "subject_id": subject_id or "overall",
            "insufficient_data": True,
            "message": f"Need at least 2 data points from raw_ingestion, found {len(rows)}"
        }
    
    scores = [float(row.score) for row in rows]
    timestamps = [row.timestamp for row in rows]
    
    # Convert timestamps to readable format if needed
    timeline = []
    for ts, score in zip(timestamps, scores):
        if isinstance(ts, (int, float)):
            timeline.append({"timestamp": ts, "score": score})
        else:
            timeline.append({"timestamp": str(ts), "score": score})
    
    # Calculate trend using linear regression
    x = np.arange(len(scores))
    slope, intercept = np.polyfit(x, scores, 1)
    
    # Determine trend direction
    if slope > 0.5:
        trend = "improving"
    elif slope < -0.5:
        trend = "declining"
    else:
        trend = "stable"
    
    # Calculate improvement rate (per assessment)
    improvement_rate = slope
    
    # Predict next 3 assessments
    predictions = []
    for i in range(1, 4):
        next_score = intercept + slope * (len(scores) + i - 1)
        predictions.append({
            "assessment_offset": i,
            "predicted_score": round(next_score, 2),
            "confidence": 0.9 - (i * 0.1)
        })
    
    return {
        "student_id": student_id,
        "subject_id": subject_id or "overall",
        "data_points": len(scores),
        "trajectory": {
            "trend": trend,
            "slope": round(slope, 2),
            "improvement_rate": f"{improvement_rate:+.1f} points per assessment",
            "first_score": scores[0],
            "latest_score": scores[-1],
            "change": scores[-1] - scores[0]
        },
        "predictions": predictions,
        "timeline": timeline
    }


def compute_class_trajectory(
    class_id: str,
    tenant_id: str,
    db: Session
) -> Dict[str, Any]:
    """
    Compute class-level learning trajectory using raw_ingestion data.
    
    Returns aggregated trends across all students in the class.
    """
    # Get all students in class from aggregates (has class_id)
    students_result = db.execute(text("""
        SELECT DISTINCT student_id
        FROM aggregates
        WHERE tenant_id = :tenant_id
          AND class_id = :class_id
          AND student_id != 'aggregate'
    """), {"tenant_id": tenant_id, "class_id": class_id})
    
    students = [row[0] for row in students_result.fetchall()]
    
    if not students:
        return {"class_id": class_id, "message": "No students found"}
    
    # Get trajectories for each student
    trajectories = []
    improving = 0
    declining = 0
    stable = 0
    
    for student in students:
        traj = compute_student_trajectory(student, tenant_id, db)
        if not traj.get("insufficient_data"):
            trajectories.append(traj)
            trend = traj["trajectory"]["trend"]
            if trend == "improving":
                improving += 1
            elif trend == "declining":
                declining += 1
            else:
                stable += 1
    
    # Calculate class average slope
    avg_slope = np.mean([t["trajectory"]["slope"] for t in trajectories]) if trajectories else 0
    
    # Predict class average
    class_scores = []
    for t in trajectories:
        if t.get("timeline"):
            class_scores.extend([point["score"] for point in t["timeline"]])
    
    class_avg_score = np.mean(class_scores) if class_scores else 0
    predicted_next = class_avg_score + avg_slope
    
    return {
        "class_id": class_id,
        "total_students": len(students),
        "analyzed_students": len(trajectories),
        "distribution": {
            "improving": improving,
            "declining": declining,
            "stable": stable,
            "improving_percentage": round(improving / len(trajectories) * 100, 1) if trajectories else 0
        },
        "class_trend": {
            "average_slope": round(avg_slope, 2),
            "direction": "improving" if avg_slope > 0 else "declining" if avg_slope < 0 else "stable",
            "class_average": round(class_avg_score, 2),
            "predicted_next_assessment": round(predicted_next, 2)
        }
    }