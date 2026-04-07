"""Ingestion request schemas."""

from typing import List, Optional
from pydantic import BaseModel, Field, validator


class IngestionRecord(BaseModel):
    """Single ingestion record."""
    
    tenant_id: str = Field(..., min_length=1, max_length=50)
    student_id: str = Field(..., min_length=1, max_length=50)
    class_id: str = Field(..., min_length=1, max_length=50)
    subject_id: str = Field(..., min_length=1, max_length=50)
    exam_id: str = Field(..., min_length=1, max_length=50)
    score: float = Field(..., ge=0, le=100)
    attendance_count: int = Field(1, ge=0)
    timestamp: int = Field(..., description="Unix timestamp")
    
    @validator("timestamp")
    def validate_timestamp(cls, v):
        """Ensure timestamp is not in future."""
        import time
        if v > time.time() + 3600:  # Allow 1 hour clock skew
            raise ValueError("Timestamp cannot be more than 1 hour in future")
        return v


class IngestionBatch(BaseModel):
    """Batch ingestion request."""
    
    records: List[IngestionRecord] = Field(..., max_items=1000)


class IngestionResponse(BaseModel):
    """Ingestion service response."""
    
    status: str
    deduplicated: bool = False
    ingestion_id: Optional[str] = None