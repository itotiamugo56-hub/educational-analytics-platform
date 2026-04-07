import time
import functools
import uuid
from contextvars import ContextVar

# Context variable for trace IDs
_trace_id: ContextVar[str] = ContextVar("trace_id", default=None)
_span_id: ContextVar[str] = ContextVar("span_id", default=None)

# -----------------------
# Structured Logger
# -----------------------
class StructuredLogger:
    def log(self, payload: dict):
        """Print structured JSON-like logs for observability."""
        print(payload)


# -----------------------
# Metrics collector
# -----------------------
class Metrics:
    def __init__(self):
        self.last_hash = None

    def record(self, path: str, latency_ms: float):
        # Dummy metric recording
        print(f"[METRICS] {path} -> {latency_ms:.2f} ms")


# -----------------------
# Trace / span helpers
# -----------------------
def get_trace_id() -> str:
    tid = _trace_id.get()
    if not tid:
        tid = str(uuid.uuid4())
        _trace_id.set(tid)
    return tid


def new_span() -> str:
    sid = str(uuid.uuid4())
    _span_id.set(sid)
    return sid


def trace(service: str = "default"):
    """Decorator for structured tracing of sync functions"""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            status = "success"
            error = None
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                status = "error"
                error = str(e)
                raise
            finally:
                duration = (time.time() - start) * 1000
                print({
                    "layer": service,
                    "function": func.__name__,
                    "status": status,
                    "error": error,
                    "duration_ms": round(duration, 2)
                })
        return wrapper
    return decorator