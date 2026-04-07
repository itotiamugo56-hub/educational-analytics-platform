from analytics.advanced import AdvancedAnalytics
from analytics.db_writer import insert_analytics_record
from typing import List, Dict
from datetime import datetime
import math

def compute_class_advanced(tenant_id: str, class_id: str, student_features: List[Dict], n_clusters: int = 3) -> Dict:
    """
    Compute class-level advanced analytics:
    - Clusters
    - Anomaly scores
    - Correlation
    """
    timestamp = int(datetime.utcnow().timestamp())
    adv = AdvancedAnalytics()
    
    # Clustering
    cluster_mapping = adv.cluster_students(student_features, n_clusters=n_clusters)
    
    # Anomaly detection
    anomalies = adv.detect_anomalies(student_features)
    
    # Correlation matrix
    corr_matrix = adv.correlation_matrix(student_features, keys=["z_score", "percentile", "risk_probability"])
    
    # Insert student-level advanced metrics
    for s in student_features:
        metrics = {
            "cluster_id": cluster_mapping.get(s["student_id"], 0),
            "anomaly_score": anomalies.get(s["student_id"], 0.0)
        }
        insert_analytics_record(
            tenant_id=tenant_id,
            entity_type="student_advanced",
            entity_id=s["student_id"],
            subject_id=s["subject_id"],
            metrics=metrics,
            timestamp=timestamp
        )
    
    # Insert class-level correlation metrics - use 0.0 for self-correlations, skip NaN
    corr_dict = {}
    for i, k1 in enumerate(["z_score", "percentile", "risk_probability"]):
        for j, k2 in enumerate(["z_score", "percentile", "risk_probability"]):
            val = float(corr_matrix[i, j])
            # Self-correlation should be 1.0, not NaN
            if i == j:
                val = 1.0
            elif math.isnan(val):
                val = 0.0
            corr_dict[f"{k1}_vs_{k2}"] = val
    
    # Always insert correlation metrics (now with valid values)
    insert_analytics_record(
        tenant_id=tenant_id,
        entity_type="class_advanced",
        entity_id=class_id,
        subject_id=None,
        metrics=corr_dict,
        timestamp=timestamp
    )
    
    # Build return correlation dict with proper values (never None)
    return_corr_dict = {}
    for i, k1 in enumerate(["z_score", "percentile", "risk_probability"]):
        for j, k2 in enumerate(["z_score", "percentile", "risk_probability"]):
            val = float(corr_matrix[i, j])
            if i == j:
                val = 1.0
            elif math.isnan(val):
                val = 0.0
            return_corr_dict[f"{k1}_vs_{k2}"] = val
    
    return {
        "class_id": class_id,
        "clusters": cluster_mapping,
        "anomalies": anomalies,
        "correlation_matrix": return_corr_dict,
        "timestamp": timestamp
    }