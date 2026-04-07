from analytics.advanced import AdvancedAnalytics
from analytics.db_writer import insert_analytics_record
from typing import List, Dict
from datetime import datetime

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
            "cluster_id": cluster_mapping[s["student_id"]],
            "anomaly_score": anomalies[s["student_id"]]
        }
        insert_analytics_record(
            tenant_id=tenant_id,
            entity_type="student_advanced",
            entity_id=s["student_id"],
            subject_id=s["subject_id"],
            metrics=metrics,
            timestamp=timestamp
        )
    
    # Insert class-level correlation metrics
    corr_dict = {}
    for i, k1 in enumerate(["z_score", "percentile", "risk_probability"]):
        for j, k2 in enumerate(["z_score", "percentile", "risk_probability"]):
            corr_dict[f"{k1}_vs_{k2}"] = float(corr_matrix[i, j])
    
    insert_analytics_record(
        tenant_id=tenant_id,
        entity_type="class_advanced",
        entity_id=class_id,
        subject_id="overall",  # Changed from None
        metrics=corr_dict,
        timestamp=timestamp
    )
    
    return {
        "class_id": class_id,
        "clusters": cluster_mapping,
        "anomalies": anomalies,
        "correlation_matrix": corr_dict,
        "timestamp": timestamp
    }


from typing import List, Dict
from analytics.engine import DescriptiveAnalytics, ComparativeAnalytics
from analytics.db_writer import insert_analytics_record
from datetime import datetime

def compute_class_metrics(tenant_id: str, class_id: str, student_scores: List[Dict]):
    """
    Aggregate metrics for a class.
    student_scores: List of dicts, each containing 'student_id', 'subject_id', 'mean'
    """
    descriptive = DescriptiveAnalytics()
    comparative = ComparativeAnalytics()
    
    results = []
    timestamp = int(datetime.utcnow().timestamp())
    
    # Compute descriptive metrics
    scores = [s["mean"] for s in student_scores]
    class_mean = descriptive.mean(scores)
    class_std = descriptive.std_dev(scores)
    
    # Compute z-score and percentile per student
    for s in student_scores:
        z = comparative.z_score(s["mean"], class_mean, class_std)
        p = comparative.percentile(s["mean"], scores)
        metrics = {
            "mean": s["mean"],
            "z_score": z,
            "percentile": p
        }
        results.append({
            "entity_id": s["student_id"],
            "subject_id": s["subject_id"],
            "metrics": metrics
        })
    
    # Insert student-level metrics
    for r in results:
        insert_analytics_record(
            tenant_id=tenant_id,
            entity_type="student",
            entity_id=r["entity_id"],
            subject_id=r["subject_id"],
            metrics=r["metrics"],
            timestamp=timestamp
        )
    
    # Insert class-level summary metrics
    class_metrics = {
        "mean_score": class_mean,
        "std_dev": class_std
    }
    insert_analytics_record(
        tenant_id=tenant_id,
        entity_type="class",
        entity_id=class_id,
        subject_id="overall",  # Changed from None
        metrics=class_metrics,
        timestamp=timestamp
    )
    
    return {
        "class_id": class_id,
        "mean_score": class_mean,
        "std_dev": class_std,
        "timestamp": timestamp
    }