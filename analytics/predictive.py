from typing import Dict, List
import math
from datetime import datetime
from analytics.db_writer import insert_analytics_record  # ensure this is your DB writer

class PredictiveAnalytics:
    """Compute risk probability and score forecast."""

    def __init__(self, model_params: Dict[str, float]):
        """
        model_params example:
        {
            "beta_0": 0.1,
            "beta_1": 0.5,
            "beta_2": 0.2,
            "beta_3": -0.1
        }
        """
        self.beta_0 = model_params.get("beta_0", 0.0)
        self.beta_1 = model_params.get("beta_1", 0.0)
        self.beta_2 = model_params.get("beta_2", 0.0)
        self.beta_3 = model_params.get("beta_3", 0.0)

    def risk_probability(self, z_score: float, trend_slope: float, attendance: float) -> float:
        """Logistic risk model P(fail)."""
        linear_combination = (
            self.beta_0 +
            self.beta_1 * z_score +
            self.beta_2 * trend_slope +
            self.beta_3 * attendance
        )
        # Logistic sigmoid
        prob = 1 / (1 + math.exp(-linear_combination))
        return min(max(prob, 0.0), 1.0)

    def score_forecast(self, current_score: float, trend_slope: float, delta_t: float = 1.0) -> float:
        """Simple linear forecast of next score."""
        return current_score + trend_slope * delta_t

    def confidence_interval(self, forecast: float, std_dev: float, z_alpha: float = 1.96):
        """Compute 95% CI by default."""
        lower = forecast - z_alpha * std_dev
        upper = forecast + z_alpha * std_dev
        return [lower, upper]

    def compute_and_store(self, student_metrics: Dict, model_params: Dict[str, float], trend_slope: float, attendance: float):
        """
        Compute student-level predictive metrics and store in analytics_results.
        student_metrics example: {"tenant_id": "t_001", "student_id": "s_101", "subject_id": "math", "mean": 85.0, "z_score": 0.5, "std_dev": 5.0}
        """
        risk = self.risk_probability(
            z_score=student_metrics["z_score"],
            trend_slope=trend_slope,
            attendance=attendance
        )

        forecast = self.score_forecast(
            current_score=student_metrics["mean"],
            trend_slope=trend_slope
        )

        ci = self.confidence_interval(forecast, std_dev=student_metrics.get("std_dev", 5.0))

        result = {
            "tenant_id": student_metrics.get("tenant_id"),
            "entity_type": "student",
            "entity_id": student_metrics.get("student_id"),
            "subject_id": student_metrics.get("subject_id", "overall"),
            "analytics": {
                "risk_probability": risk,
                "expected_score_next": forecast,
                "confidence_interval": ci
            },
            "timestamp": int(datetime.utcnow().timestamp())
        }

        insert_analytics_record(result)
        return result

    @staticmethod
    def aggregate_class_metrics(class_id: str, student_predictive_list: List[Dict]):
        """
        Aggregate predictive metrics for a class and store in analytics_results.
        student_predictive_list: list of dicts returned from compute_and_store
        """
        n = len(student_predictive_list)
        if n == 0:
            return None

        mean_risk = sum(s["analytics"]["risk_probability"] for s in student_predictive_list) / n
        mean_forecast = sum(s["analytics"]["expected_score_next"] for s in student_predictive_list) / n

        result = {
            "tenant_id": student_predictive_list[0].get("tenant_id"),
            "entity_type": "class",
            "entity_id": class_id,
            "analytics": {
                "risk_ratio": mean_risk,
                "mean_forecast_score": mean_forecast
            },
            "timestamp": int(datetime.utcnow().timestamp())
        }

        insert_analytics_record(result)
        return result

    @staticmethod
    def aggregate_school_metrics(school_id: str, class_predictive_list: List[Dict]):
        """
        Aggregate predictive metrics for a school and store in analytics_results.
        class_predictive_list: list of dicts returned from aggregate_class_metrics
        """
        n = len(class_predictive_list)
        if n == 0:
            return None

        mean_risk = sum(c["analytics"]["risk_ratio"] for c in class_predictive_list) / n
        mean_forecast = sum(c["analytics"]["mean_forecast_score"] for c in class_predictive_list) / n

        result = {
            "tenant_id": class_predictive_list[0].get("tenant_id"),
            "entity_type": "school",
            "entity_id": school_id,
            "analytics": {
                "risk_ratio": mean_risk,
                "mean_forecast_score": mean_forecast
            },
            "timestamp": int(datetime.utcnow().timestamp())
        }

        insert_analytics_record(result)
        return result