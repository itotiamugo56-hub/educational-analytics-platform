"""Query parameter schemas."""

from typing import Optional
from pydantic import BaseModel, Field, validator


class QueryParams(BaseModel):
    """Common query parameters."""
    
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0)
    min_score: Optional[float] = Field(None, ge=0, le=100)
    max_score: Optional[float] = Field(None, ge=0, le=100)
    
    @validator("min_score", "max_score")
    def validate_score_range(cls, v, values):
        """Validate min_score <= max_score."""
        if "min_score" in values and "max_score" in values:
            if values["min_score"] is not None and values["max_score"] is not None:
                if values["min_score"] > values["max_score"]:
                    raise ValueError("min_score cannot exceed max_score")
        return v


class StudentQueryParams(QueryParams):
    """Student-specific query parameters."""
    
    subject_id: Optional[str] = Field(None, max_length=50)
    include_predictive: bool = Field(True)