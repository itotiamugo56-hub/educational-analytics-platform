# alert_service/utils/tracing.py
import uuid
from contextvars import ContextVar

# Context variable to store trace ID
_trace_id: ContextVar[str] = ContextVar('trace_id', default='unknown')

def get_trace_id() -> str:
    """Get current trace ID from context"""
    return _trace_id.get()

def set_trace_id(trace_id: str) -> None:
    """Set trace ID in context"""
    _trace_id.set(trace_id)

def generate_trace_id() -> str:
    """Generate a new trace ID"""
    return str(uuid.uuid4())