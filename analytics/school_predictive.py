from typing import List, Dict
from analytics.class_predictive import compute_class_predictive
from analytics.db_writer import insert_analytics_result
from datetime import datetime
import numpy as np

def compute_school_predictive(
    tenant_id: str,
    school_id: str,
    classes: List[Dict],
    model_params: Dict[str, float]
) -> Dict:
    """
    Compute predictive analytics at the school level.
    
    classes: list of dicts, each containing:
        - class_id
        - student_features: list of student dicts
    """
    timestamp = int(datetime.utcnow().timestamp())
    school_risks = []
    school_forecasts = []
    
    for c in classes:
        class_metrics = compute_class_predictive(
            tenant_id=tenant_id,
            class_id=c["class_id"],
            student_features=c["student_features"],
            model_params=model_params
        )
        school_risks.append(class_metrics["mean_risk_probability"])
        school_forecasts.append(class_metrics["mean_expected_score"])
    
    # Aggregate to school-level metrics
    school_metrics = {
        "school_id": school_id,
        "mean_risk_probability": float(np.mean(school_risks)),
        "mean_expected_score": float(np.mean(school_forecasts)),
        "max_risk_probability": float(np.max(school_risks)),
        "min_expected_score": float(np.min(school_forecasts)),
        "timestamp": timestamp
    }
    
    # Insert school-level predictive metrics
    insert_analytics_result(
        tenant_id=tenant_id,
        entity_type="school_predictive",
        entity_id=school_id,
        subject_id=None,
        metrics=school_metrics,
        timestamp=timestamp
    )
    
    return school_metrics
