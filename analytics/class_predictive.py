from typing import List, Dict
from analytics.predictive import PredictiveAnalytics
from analytics.db_writer import insert_analytics_result
from datetime import datetime
import numpy as np

def compute_class_predictive(
    tenant_id: str,
    class_id: str,
    student_features: List[Dict],
    model_params: Dict[str, float]
) -> Dict:
    """
    Compute predictive analytics at the class level.
    
    student_features: list of dicts containing:
        - student_id
        - subject_id
        - mean
        - trend_slope
        - attendance_count
        - z_score (from M1)
    """
    predictive = PredictiveAnalytics(model_params)
    timestamp = int(datetime.utcnow().timestamp())
    
    class_risks = []
    class_forecasts = []
    
    # Compute student-level predictive metrics
    for s in student_features:
        risk = predictive.risk_probability(
            z_score=s.get("z_score", 0.0),
            trend_slope=s.get("trend_slope", 0.0),
            attendance=s.get("attendance_count", 0.0)
        )
        forecast = predictive.score_forecast(
            current_score=s["mean"],
            trend_slope=s.get("trend_slope", 0.0)
        )
        ci = predictive.confidence_interval(forecast, std_dev=s.get("std_dev", 5.0))
        
        s_metrics = {
            "risk_probability": risk,
            "expected_score_next": forecast,
            "forecast_ci_lower": ci[0],
            "forecast_ci_upper": ci[1]
        }
        
        # Insert student-level predictive metrics
        insert_analytics_result(
            tenant_id=tenant_id,
            entity_type="student_predictive",
            entity_id=s["student_id"],
            subject_id=s["subject_id"],
            metrics=s_metrics,
            timestamp=timestamp
        )
        
        class_risks.append(risk)
        class_forecasts.append(forecast)
    
    # Aggregate to class-level metrics
    class_metrics = {
        "mean_risk_probability": float(np.mean(class_risks)),
        "mean_expected_score": float(np.mean(class_forecasts)),
        "max_risk_probability": float(np.max(class_risks)),
        "min_expected_score": float(np.min(class_forecasts))
    }
    
    # Insert class-level predictive metrics
    insert_analytics_result(
        tenant_id=tenant_id,
        entity_type="class_predictive",
        entity_id=class_id,
        subject_id=None,
        metrics=class_metrics,
        timestamp=timestamp
    )
    
    return class_metrics