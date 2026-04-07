"""Class analytics response schemas."""

from typing import Dict, List, Optional, Union
from pydantic import BaseModel, Field


class ClassAnalyticsResponse(BaseModel):
    """Basic class analytics."""
    
    class_id: str
    mean_score: float
    standard_deviation: float
    risk_ratio: float
    student_count: int = Field(0, description="Number of students in class")
    timestamp: int = Field(..., description="Computation timestamp")


class AdvancedClassAnalytics(BaseModel):
    """Class analytics with M3 features (does not inherit from basic response)."""
    
    class_id: str
    clusters: Dict[str, int] = Field(..., description="Student cluster assignments")
    anomalies: Dict[str, float] = Field(..., description="Anomaly scores per student")
    correlation_matrix: Dict[str, float] = Field(..., description="Feature correlations")
    timestamp: int = Field(..., description="Computation timestamp")


class RiskProfile(BaseModel):
    """Class risk distribution."""
    
    total_students: int
    at_risk_students: int
    risk_percentage: float
    risk_distribution: Dict[str, int] = Field(..., description="Risk level buckets")
    high_risk_students: List[str]