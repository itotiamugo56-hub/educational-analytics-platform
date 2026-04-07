"""Global response envelope schema."""

from typing import Any, Dict, Generic, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseMeta(BaseModel):
    """Response metadata."""
    
    trace_id: str = Field(..., description="Request trace ID for debugging")
    latency_ms: int = Field(..., description="Request processing time in milliseconds")


class ErrorDetail(BaseModel):
    """Error response structure."""
    
    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    retryable: bool = Field(..., description="Whether request can be retried")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error context")


class Envelope(BaseModel, Generic[T]):
    """Global response envelope for all API responses."""
    
    status: str = Field(..., description="'success' or 'error'")
    data: Optional[T] = Field(None, description="Response payload")
    error: Optional[ErrorDetail] = Field(None, description="Error details if status='error'")
    meta: ResponseMeta = Field(..., description="Response metadata")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {"student_id": "s_101"},
                "error": None,
                "meta": {"trace_id": "abc-123", "latency_ms": 42}
            }
        }