"""Advanced analytics for correlation and clustering."""

from typing import List, Dict, Any
import numpy as np
from sklearn.cluster import KMeans
from sqlalchemy.orm import Session
from sqlalchemy import text


class AdvancedAnalytics:
    """Advanced analytics: clustering, anomaly detection, correlation."""

    @staticmethod
    def cluster_students(student_features: List[Dict], n_clusters: int = 3) -> Dict[str, int]:
        """
        Cluster students based on z_score, percentile, and risk_probability.
        Returns mapping student_id → cluster_id
        """
        X = []
        student_ids = []
        for s in student_features:
            features = [
                s.get("z_score", 0.0),
                s.get("percentile", 0.0),
                s.get("risk_probability", 0.0)
            ]
            X.append(features)
            student_ids.append(s["student_id"])
        
        X = np.array(X)
        
        # Handle insufficient data
        if len(X) < 2:
            return {sid: 0 for sid in student_ids}
        
        # Adjust n_clusters if needed
        if n_clusters > len(X):
            n_clusters = len(X)
        if n_clusters < 1:
            n_clusters = 1
        
        # Add small noise to break ties if all points are identical
        if np.all(X == X[0]):
            X = X + np.random.normal(0, 0.01, X.shape)
        
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X)
        return {student_ids[i]: int(labels[i]) for i in range(len(student_ids))}
    
    @staticmethod
    def detect_anomalies(student_features: List[Dict], threshold: float = 3.0) -> Dict[str, float]:
        """
        Detect anomalies based on deviation from group mean (z-score style).
        Returns mapping student_id → anomaly_score
        """
        if not student_features:
            return {}
        
        # Use multiple features for more meaningful anomaly detection
        feature_keys = ["z_score", "percentile", "risk_probability", "mean"]
        X = []
        student_ids = []
        
        for s in student_features:
            features = [s.get(k, 0.0) for k in feature_keys]
            X.append(features)
            student_ids.append(s["student_id"])
        
        X = np.array(X)
        
        # Handle single student case
        if len(X) == 1:
            return {student_ids[0]: 0.0}
        
        # Compute mean and standard deviation for each feature
        mean_vals = np.mean(X, axis=0)
        std_vals = np.std(X, axis=0)
        
        # Avoid division by zero
        std_vals = np.where(std_vals == 0, 1.0, std_vals)
        
        # Calculate Mahalanobis-like distance for each student
        anomalies = {}
        for i, student_id in enumerate(student_ids):
            diff = X[i] - mean_vals
            z_scores = diff / std_vals
            # Euclidean distance of z-scores (multi-dimensional anomaly score)
            anomaly_score = np.sqrt(np.sum(z_scores ** 2))
            anomalies[student_id] = round(float(anomaly_score), 4)
        
        return anomalies
    
    @staticmethod
    def correlation_matrix(student_features: List[Dict], keys: List[str]) -> np.ndarray:
        """
        Compute correlation matrix among selected features (z_score, percentile, risk_probability)
        """
        if not student_features or len(student_features) < 2:
            # Return identity matrix (1.0 on diagonal, 0.0 elsewhere) for insufficient data
            n = len(keys)
            return np.eye(n)
        
        X = np.array([[s.get(k, 0.0) for k in keys] for s in student_features])
        
        # Check if all values are identical (no variance)
        if np.all(X == X[0]):
            n = len(keys)
            corr = np.eye(n)
            # Set off-diagonal to 0.0 instead of NaN
            return corr
        
        corr_matrix = np.corrcoef(X, rowvar=False)
        
        # Replace any remaining NaN with 0.0
        corr_matrix = np.nan_to_num(corr_matrix, nan=0.0)
        
        return corr_matrix


# ============================================================================
# NEW FUNCTIONS ADDED BELOW - Enhanced Correlation Analytics
# ============================================================================

def compute_subject_correlations(
    student_id: str,
    tenant_id: str,
    db: Session
) -> Dict[str, Any]:
    """
    Compute correlations between different subjects for a student.
    
    Reveals which subjects influence each other and identifies learning patterns.
    """
    # Get all subject scores for this student
    result = db.execute(text("""
        SELECT subject_id, mean
        FROM aggregates
        WHERE tenant_id = :tenant_id
          AND student_id = :student_id
          AND student_id != 'aggregate'
          AND subject_id != 'overall'
        ORDER BY subject_id
    """), {"tenant_id": tenant_id, "student_id": student_id})
    
    rows = result.fetchall()
    
    if len(rows) < 2:
        return {
            "student_id": student_id,
            "message": "Need at least 2 subjects for correlation analysis"
        }
    
    # Build subject scores matrix
    subjects = list(set([row[0] for row in rows]))
    subject_scores = {subj: [] for subj in subjects}
    
    # Group by subject (in case of multiple assessments)
    for subject_id, mean in rows:
        subject_scores[subject_id].append(float(mean))
    
    # Calculate average per subject
    subject_avgs = {subj: np.mean(scores) for subj, scores in subject_scores.items() if scores}
    
    # Calculate correlations (simplified - based on performance patterns)
    correlations = {}
    insights = []
    
    for i, subj1 in enumerate(subjects):
        for subj2 in subjects[i+1:]:
            # Get aligned data points (if multiple assessments exist)
            scores1 = subject_scores.get(subj1, [])
            scores2 = subject_scores.get(subj2, [])
            
            if len(scores1) > 1 and len(scores2) > 1:
                # Calculate correlation if multiple points
                min_len = min(len(scores1), len(scores2))
                corr = np.corrcoef(scores1[:min_len], scores2[:min_len])[0, 1]
                corr = round(corr, 2) if not np.isnan(corr) else 0
            else:
                # Use average comparison
                diff = abs(subject_avgs.get(subj1, 0) - subject_avgs.get(subj2, 0))
                corr = round(1 - (diff / 100), 2)
            
            correlations[f"{subj1}_vs_{subj2}"] = corr
            
            # Generate insights
            if corr > 0.7:
                insights.append({
                    "type": "positive_correlation",
                    "subjects": [subj1, subj2],
                    "message": f"Strong connection: Performance in {subj1} strongly correlates with {subj2}",
                    "recommendation": f"Support in {subj1} will likely improve {subj2} as well"
                })
            elif corr < -0.5:
                insights.append({
                    "type": "negative_correlation",
                    "subjects": [subj1, subj2],
                    "message": f"Unusual pattern: Student excels in {subj1} but struggles in {subj2}",
                    "recommendation": "Consider different learning approaches for these subjects"
                })
    
    # Identify strongest and weakest subjects
    if subject_avgs:
        strongest = max(subject_avgs, key=subject_avgs.get)
        weakest = min(subject_avgs, key=subject_avgs.get)
        avg_all = np.mean(list(subject_avgs.values()))
        
        insights.append({
            "type": "strength_weakness",
            "strongest": strongest,
            "weakest": weakest,
            "strength_gap": round(subject_avgs[strongest] - subject_avgs[weakest], 1),
            "recommendation": f"Build confidence by linking {weakest} concepts to {strongest} strengths"
        })
    
    return {
        "student_id": student_id,
        "subjects_analyzed": subjects,
        "correlations": correlations,
        "insights": insights,
        "subject_averages": subject_avgs,
        "strongest_subject": strongest if subject_avgs else None,
        "weakest_subject": weakest if subject_avgs else None
    }


def compute_class_correlation_matrix(
    class_id: str,
    tenant_id: str,
    db: Session
) -> Dict[str, Any]:
    """
    Compute correlation matrix across all subjects for a class.
    
    Identifies which subjects are interdependent at the class level.
    """
    # Get all student-subject averages
    result = db.execute(text("""
        SELECT student_id, subject_id, mean
        FROM aggregates
        WHERE tenant_id = :tenant_id
          AND class_id = :class_id
          AND student_id != 'aggregate'
          AND subject_id != 'overall'
        ORDER BY student_id, subject_id
    """), {"tenant_id": tenant_id, "class_id": class_id})
    
    rows = result.fetchall()
    
    if not rows:
        return {"class_id": class_id, "message": "No data available"}
    
    # Build student-subject matrix
    students = {}
    for student_id, subject_id, mean in rows:
        if student_id not in students:
            students[student_id] = {}
        students[student_id][subject_id] = float(mean)
    
    # Get all subjects
    subjects = sorted(set([row[1] for row in rows]))
    
    if len(subjects) < 2:
        return {"class_id": class_id, "message": "Need at least 2 subjects for correlation analysis"}
    
    # Build correlation matrix
    correlation_matrix = {}
    for i, subj1 in enumerate(subjects):
        for subj2 in subjects[i:]:
            # Collect paired scores
            scores1 = []
            scores2 = []
            for student in students.values():
                if subj1 in student and subj2 in student:
                    scores1.append(student[subj1])
                    scores2.append(student[subj2])
            
            if len(scores1) > 1:
                corr = np.corrcoef(scores1, scores2)[0, 1]
                corr = round(corr, 2) if not np.isnan(corr) else 0
            else:
                corr = 0
            
            correlation_matrix[f"{subj1}_vs_{subj2}"] = corr
            if subj1 != subj2:
                correlation_matrix[f"{subj2}_vs_{subj1}"] = corr
    
    # Identify strongest subject pair
    max_corr = -1
    strongest_pair = None
    for pair, corr in correlation_matrix.items():
        if corr > max_corr and "vs" in pair and corr < 1:
            max_corr = corr
            strongest_pair = pair
    
    return {
        "class_id": class_id,
        "subjects": subjects,
        "correlation_matrix": correlation_matrix,
        "strongest_correlation": {
            "pair": strongest_pair,
            "value": max_corr if max_corr > -1 else None
        },
        "insight": f"Strongest relationship: {strongest_pair} ({max_corr})" if strongest_pair else None
    }