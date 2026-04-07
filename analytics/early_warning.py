"""Early warning system for at-risk students."""

from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text
import numpy as np


class EarlyWarningSystem:
    """Detect students at risk of academic decline."""
    
    def __init__(self, db: Session, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
    
    def scan_class(self, class_id: str, risk_threshold: float = 0.5) -> Dict[str, Any]:
        """
        Scan entire class for at-risk students.
        
        Returns:
            - List of students needing immediate attention
            - Severity levels
            - Recommended interventions
        """
        # Get all students in class with their latest risk scores
        result = self.db.execute(text("""
            SELECT 
                a.student_id,
                ar.metric_value as risk_probability,
                a.mean as current_score,
                a.trend_slope,
                COUNT(*) as assessment_count
            FROM aggregates a
            LEFT JOIN analytics_results ar ON 
                ar.tenant_id = a.tenant_id 
                AND ar.entity_type = 'student'
                AND ar.entity_id = a.student_id
                AND ar.subject_id = 'overall'
                AND ar.metric_name = 'risk_probability'
            WHERE a.tenant_id = :tenant_id
              AND a.class_id = :class_id
              AND a.student_id != 'aggregate'
            GROUP BY a.student_id, ar.metric_value, a.mean, a.trend_slope
            ORDER BY ar.metric_value DESC
        """), {"tenant_id": self.tenant_id, "class_id": class_id})
        
        rows = result.fetchall()
        
        alerts = []
        for student_id, risk, score, trend, count in rows:
            risk = float(risk) if risk else 0.5
            score = float(score) if score else 0
            
            # Determine severity
            if risk > 0.8:
                severity = "critical"
                urgency = "Immediate intervention required"
            elif risk > risk_threshold:
                severity = "high"
                urgency = "Schedule parent meeting this week"
            elif risk > 0.3:
                severity = "moderate"
                urgency = "Monitor closely in next assessment"
            else:
                severity = "low"
                urgency = "Routine monitoring"
            
            # Generate recommendations
            recommendations = []
            if trend and trend < -2:
                recommendations.append("Declining trend detected - review recent performance")
            if score < 50:
                recommendations.append("Score below passing threshold - consider tutoring")
            if count < 3:
                recommendations.append("Limited assessment data - increase monitoring frequency")
            
            if risk > risk_threshold or (trend and trend < -2):
                alerts.append({
                    "student_id": student_id,
                    "severity": severity,
                    "risk_probability": risk,
                    "current_score": score,
                    "trend": float(trend) if trend else 0,
                    "assessments_completed": count,
                    "urgency": urgency,
                    "recommendations": recommendations
                })
        
        # Class summary
        critical_count = len([a for a in alerts if a["severity"] == "critical"])
        high_count = len([a for a in alerts if a["severity"] == "high"])
        
        return {
            "class_id": class_id,
            "total_students": len(rows),
            "at_risk_students": len(alerts),
            "severity_breakdown": {
                "critical": critical_count,
                "high": high_count,
                "moderate": len([a for a in alerts if a["severity"] == "moderate"])
            },
            "alerts": alerts,
            "action_needed": critical_count > 0 or high_count > 0,
            "summary": f"{critical_count} students need immediate intervention. {high_count} need urgent attention."
        }
    
    def get_student_alert(self, student_id: str) -> Dict[str, Any]:
        """
        Get detailed alert for a specific student with intervention history.
        """
        # Get student's recent scores from raw_ingestion (has timestamp)
        trajectory = self.db.execute(text("""
            SELECT timestamp, score
            FROM raw_ingestion
            WHERE tenant_id = :tenant_id
              AND student_id = :student_id
              AND subject_id = 'overall'
            ORDER BY timestamp DESC
            LIMIT 5
        """), {"tenant_id": self.tenant_id, "student_id": student_id})
        
        scores = [float(row.score) for row in trajectory.fetchall()]
        
        # Get latest risk metrics
        risk_result = self.db.execute(text("""
            SELECT metric_name, metric_value
            FROM analytics_results
            WHERE tenant_id = :tenant_id
              AND entity_type = 'student'
              AND entity_id = :student_id
              AND subject_id = 'overall'
              AND metric_name IN ('risk_probability', 'z_score', 'percentile')
        """), {"tenant_id": self.tenant_id, "student_id": student_id})
        
        metrics = {row[0]: float(row[1]) for row in risk_result.fetchall()}
        
        # Determine alert level
        risk = metrics.get("risk_probability", 0.5)
        
        if risk > 0.8:
            level = "critical"
            message = "Student is at high risk of academic failure"
        elif risk > 0.5:
            level = "warning"
            message = "Student showing signs of decline"
        else:
            level = "info"
            message = "Student is performing within expected range"
        
        # Check trend
        if len(scores) >= 3:
            if all(scores[i] < scores[i-1] for i in range(1, len(scores))):
                message += " - Declining trend detected across last 3 assessments"
        
        return {
            "student_id": student_id,
            "alert_level": level,
            "message": message,
            "metrics": metrics,
            "recent_scores": scores,
            "recommendations": self._get_recommendations(level, risk, scores)
        }
    
    def _get_recommendations(self, level: str, risk: float, scores: List[float]) -> List[str]:
        """Generate intervention recommendations based on risk level."""
        recommendations = []
        
        if level == "critical":
            recommendations = [
                "Schedule immediate parent-teacher conference",
                "Develop personalized learning plan",
                "Assign peer tutoring support",
                "Weekly progress monitoring required"
            ]
        elif level == "warning":
            recommendations = [
                "Notify parents of declining trend",
                "Increase classroom engagement monitoring",
                "Provide additional practice materials"
            ]
        else:
            recommendations = [
                "Continue regular monitoring",
                "Maintain current support level"
            ]
        
        if scores and scores[0] < 50:
            recommendations.append("Consider after-school tutoring program")
        
        return recommendations