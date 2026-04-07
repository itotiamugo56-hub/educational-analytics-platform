from typing import List, Optional
from pydantic import BaseModel, Field


class RawScore(BaseModel):
    tenant_id: str
    student_id: str
    class_id: Optional[str] = None
    subject_id: str
    exam_id: str
    score: float = Field(..., ge=0, le=100)
    attendance_count: int = Field(..., ge=0)
    timestamp: int


class ProcessedAggregate(BaseModel):
    tenant_id: str
    student_id: str
    subject_id: str
    mean: float
    variance: float
    trend_slope: float
    attendance_count: float
    class_id: Optional[str] = None