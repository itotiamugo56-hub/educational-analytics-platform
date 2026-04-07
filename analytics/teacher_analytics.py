"""Teacher effectiveness analytics."""

from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import text
import numpy as np
import math


def compute_teacher_effectiveness(
    teacher_id: str,
    subject_id: str,
    tenant_id: str,
    db: Session,
    timeframe: str = "all"
) -> Dict[str, Any]:
    """
    Analyze teacher effectiveness across classes.
    
    Metrics:
        - Student improvement rate
        - Risk reduction
        - Class performance vs school average
    """
    # Handle 'overall' subject - query for overall aggregates
    if subject_id == 'overall':
        result = db.execute(text("""
            SELECT DISTINCT class_id
            FROM aggregates
            WHERE tenant_id = :tenant_id
              AND teacher_id = :teacher_id
              AND class_id IS NOT NULL
              AND student_id != 'aggregate'
        """), {"tenant_id": tenant_id, "teacher_id": teacher_id})
    else:
        result = db.execute(text("""
            SELECT DISTINCT class_id
            FROM aggregates
            WHERE tenant_id = :tenant_id
              AND subject_id = :subject_id
              AND teacher_id = :teacher_id
              AND class_id IS NOT NULL
              AND student_id != 'aggregate'
        """), {"tenant_id": tenant_id, "subject_id": subject_id, "teacher_id": teacher_id})
    
    classes = [row[0] for row in result.fetchall()]
    
    if not classes:
        return {"teacher_id": teacher_id, "message": "No data available for this teacher"}
    
    # Calculate metrics per class
    class_metrics = []
    all_scores = []
    
    for class_id in classes:
        # Get student scores for this class taught by this teacher
        if subject_id == 'overall':
            scores_result = db.execute(text("""
                SELECT mean, trend_slope, risk_probability
                FROM (
                    SELECT 
                        a.mean,
                        a.trend_slope,
                        ar.metric_value as risk_probability
                    FROM aggregates a
                    LEFT JOIN analytics_results ar ON 
                        ar.tenant_id = a.tenant_id 
                        AND ar.entity_type = 'student'
                        AND ar.entity_id = a.student_id
                        AND ar.subject_id = 'overall'
                        AND ar.metric_name = 'risk_probability'
                    WHERE a.tenant_id = :tenant_id
                      AND a.class_id = :class_id
                      AND a.teacher_id = :teacher_id
                      AND a.subject_id = 'overall'
                      AND a.student_id != 'aggregate'
                ) subquery
            """), {"tenant_id": tenant_id, "class_id": class_id, "teacher_id": teacher_id})
        else:
            scores_result = db.execute(text("""
                SELECT mean, trend_slope, risk_probability
                FROM (
                    SELECT 
                        a.mean,
                        a.trend_slope,
                        ar.metric_value as risk_probability
                    FROM aggregates a
                    LEFT JOIN analytics_results ar ON 
                        ar.tenant_id = a.tenant_id 
                        AND ar.entity_type = 'student'
                        AND ar.entity_id = a.student_id
                        AND ar.subject_id = a.subject_id
                        AND ar.metric_name = 'risk_probability'
                    WHERE a.tenant_id = :tenant_id
                      AND a.class_id = :class_id
                      AND a.subject_id = :subject_id
                      AND a.teacher_id = :teacher_id
                      AND a.student_id != 'aggregate'
                ) subquery
            """), {"tenant_id": tenant_id, "class_id": class_id, "subject_id": subject_id, "teacher_id": teacher_id})
        
        scores = []
        slopes = []
        risks = []
        
        for mean, slope, risk in scores_result.fetchall():
            if mean is not None:
                scores.append(float(mean))
                if slope is not None:
                    slopes.append(float(slope))
                if risk is not None:
                    risks.append(float(risk))
        
        if scores:
            class_metrics.append({
                "class_id": class_id,
                "avg_score": round(np.mean(scores), 2),
                "avg_improvement": round(np.mean(slopes), 2) if slopes else 0.0,
                "avg_risk": round(np.mean(risks), 2) if risks else 0.0,
                "student_count": len(scores)
            })
            all_scores.extend(scores)
    
    if not class_metrics:
        return {"teacher_id": teacher_id, "message": "Insufficient data for analysis"}
    
    # Calculate overall metrics - handle empty lists with nan checks
    overall_avg = np.mean(all_scores) if all_scores else 0.0
    improvement_values = [m["avg_improvement"] for m in class_metrics if m["avg_improvement"] != 0]
    improvement_rate = np.mean(improvement_values) if improvement_values else 0.0
    risk_values = [1 - m["avg_risk"] for m in class_metrics if m["avg_risk"] > 0]
    risk_reduction = np.mean(risk_values) if risk_values else 0.0
    
    # Handle nan values - replace with 0.0
    if math.isnan(overall_avg):
        overall_avg = 0.0
    if math.isnan(improvement_rate):
        improvement_rate = 0.0
    if math.isnan(risk_reduction):
        risk_reduction = 0.0
    
    # Identify best and worst performing classes
    best_class = max(class_metrics, key=lambda x: x["avg_score"])
    worst_class = min(class_metrics, key=lambda x: x["avg_score"])
    
    # Calculate effectiveness rating
    if improvement_rate > 2:
        rating = "excellent"
        rating_desc = "Students showing strong improvement"
    elif improvement_rate > 0:
        rating = "good"
        rating_desc = "Students showing positive growth"
    elif improvement_rate > -1:
        rating = "satisfactory"
        rating_desc = "Stable performance"
    else:
        rating = "needs_attention"
        rating_desc = "Student performance declining"
    
    return {
        "teacher_id": teacher_id,
        "subject": subject_id,
        "classes_taught": len(class_metrics),
        "overall_average": round(overall_avg, 2),
        "improvement_rate": round(improvement_rate, 2),
        "risk_reduction_rate": round(risk_reduction, 2),
        "effectiveness_rating": rating,
        "rating_description": rating_desc,
        "best_performing_class": best_class,
        "needs_improvement_class": worst_class,
        "class_breakdown": class_metrics
    }


def compare_teachers(
    subject_id: str,
    tenant_id: str,
    db: Session
) -> Dict[str, Any]:
    """
    Compare effectiveness across different teachers for the same subject.
    """
    # Get all teachers for this subject
    result = db.execute(text("""
        SELECT DISTINCT teacher_id
        FROM aggregates
        WHERE tenant_id = :tenant_id
          AND subject_id = :subject_id
          AND teacher_id IS NOT NULL
    """), {"tenant_id": tenant_id, "subject_id": subject_id})
    
    teachers = [row[0] for row in result.fetchall()]
    
    if not teachers:
        return {"message": "No teachers found for this subject"}
    
    if len(teachers) < 2:
        return {
            "message": f"Need at least 2 teachers for comparison. Found only {len(teachers)} teacher(s): {teachers}",
            "teachers_found": teachers
        }
    
    teacher_metrics = []
    for teacher in teachers:
        metrics = compute_teacher_effectiveness(teacher, subject_id, tenant_id, db)
        if "message" not in metrics:
            teacher_metrics.append(metrics)
    
    if len(teacher_metrics) < 2:
        return {
            "message": f"Insufficient data for comparison. Only {len(teacher_metrics)} teacher(s) have sufficient data.",
            "teachers_with_data": [t["teacher_id"] for t in teacher_metrics] if teacher_metrics else []
        }
    
    # Find best teacher
    best_teacher = max(teacher_metrics, key=lambda x: x["improvement_rate"])
    
    # Find teacher with lowest risk
    lowest_risk_teacher = min(teacher_metrics, key=lambda x: x.get("risk_reduction_rate", 0))
    
    return {
        "subject": subject_id,
        "teachers_analyzed": len(teacher_metrics),
        "total_teachers": len(teachers),
        "teachers": teacher_metrics,
        "best_teacher": {
            "teacher_id": best_teacher["teacher_id"],
            "improvement_rate": best_teacher["improvement_rate"],
            "overall_average": best_teacher["overall_average"],
            "effectiveness_rating": best_teacher["effectiveness_rating"]
        },
        "lowest_risk_teacher": {
            "teacher_id": lowest_risk_teacher["teacher_id"],
            "risk_reduction_rate": lowest_risk_teacher.get("risk_reduction_rate", 0),
            "overall_average": lowest_risk_teacher["overall_average"]
        },
        "insights": [
            f"Best improvement rate: {best_teacher['teacher_id']} at {best_teacher['improvement_rate']:+.1f} points",
            f"Lowest student risk: {lowest_risk_teacher['teacher_id']} with {lowest_risk_teacher.get('risk_reduction_rate', 0)*100:.0f}% risk reduction",
            f"Average class size: {np.mean([t['classes_taught'] for t in teacher_metrics]):.0f} students"
        ]
    }