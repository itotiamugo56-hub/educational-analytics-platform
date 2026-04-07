from typing import List, Dict
import numpy as np
from datetime import datetime
from observability.aspect import trace

class DescriptiveAnalytics:
    """Compute basic descriptive statistics."""
    
    @staticmethod
    def mean(values: List[float]) -> float:
        return float(np.mean(values))
    
    @staticmethod
    def variance(values: List[float]) -> float:
        return float(np.var(values, ddof=0))  # population variance
    
    @staticmethod
    def std_dev(values: List[float]) -> float:
        return float(np.std(values, ddof=0))
    
    @staticmethod
    def min(values: List[float]) -> float:
        return float(np.min(values))
    
    @staticmethod
    def max(values: List[float]) -> float:
        return float(np.max(values))
    
    @staticmethod
    def count(values: List[float]) -> int:
        return len(values)


class ComparativeAnalytics:
    """Compute comparative metrics: z-score and percentile."""
    
    @staticmethod
    @trace("analytics")
    def z_score(value: float, mean: float, std_dev: float) -> float:
        if std_dev == 0:
            return 0.0
        return (value - mean) / std_dev
    
    @staticmethod
    @trace("analytics")
    def percentile(value: float, values: List[float]) -> float:
        arr = np.array(values)
        return float((arr <= value).sum() / len(arr) * 100)


def compute_student_metrics(student_features: Dict, group_features: List[float]) -> Dict:
    """Compute descriptive + comparative metrics for a single student."""
    descriptive = DescriptiveAnalytics()
    comparative = ComparativeAnalytics()
    
    x = student_features["mean"]  # e.g., student mean score
    mean_group = descriptive.mean(group_features)
    std_group = descriptive.std_dev(group_features)
    
    return {
        "mean": x,
        "z_score": comparative.z_score(x, mean_group, std_group),
        "percentile": comparative.percentile(x, group_features),
        "timestamp": int(datetime.utcnow().timestamp())
    }