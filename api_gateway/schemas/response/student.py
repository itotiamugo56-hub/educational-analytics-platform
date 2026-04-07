"""Student analytics response schemas."""

from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class SubjectMetrics(BaseModel):
    """Metrics for a single subject."""
    
    mean: Optional[float] = Field(None, description="Average score")
    z_score: Optional[float] = Field(None, description="Standard deviations from mean")
    percentile: Optional[float] = Field(None, description="Percentile rank (0-100)")
    risk_probability: Optional[float] = Field(None, ge=0, le=1, description="Predicted risk probability")


class SubjectAnalytics(BaseModel):
    """Analytics for a single subject."""
    
    subject_id: str = Field(..., description="Subject identifier (or 'overall')")
    metrics: SubjectMetrics = Field(..., description="Computed metrics")


class StudentAnalyticsResponse(BaseModel):
    """Student analytics response structure."""
    
    student_id: str = Field(..., description="Student identifier")
    subjects: List[SubjectAnalytics] = Field(..., description="Analytics per subject")
    warnings: Optional[List[Dict[str, Any]]] = Field(None, description="Data quality warnings")
    
    
class StudentSummary(BaseModel):
    """Student summary for list endpoints."""
    
    student_id: str
    overall_mean: float
    risk_probability: float
    last_updated: int