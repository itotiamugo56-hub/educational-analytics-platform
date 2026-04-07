"""Prometheus metrics collection."""

from prometheus_client import Counter, Histogram, Gauge
import time
from functools import wraps
from fastapi import Request


# Metrics definitions
REQUEST_COUNT = Counter(
    "api_requests_total",
    "Total request count",
    ["method", "endpoint", "status"],
)

REQUEST_LATENCY = Histogram(
    "api_request_latency_seconds",
    "Request latency",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5],
)

ACTIVE_REQUESTS = Gauge(
    "api_requests_active",
    "Active requests",
)

AUTH_FAILURES = Counter(
    "api_auth_failures_total",
    "Authentication failures",
    ["reason"],
)

RATE_LIMIT_HITS = Counter(
    "api_rate_limit_hits_total",
    "Rate limit hits",
    ["level"],  # user or tenant
)


def track_request(func):
    """Decorator to track request metrics."""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Extract request from args
        request = None
        for arg in args:
            if isinstance(arg, Request):
                request = arg
                break
        
        if not request:
            return await func(*args, **kwargs)
        
        ACTIVE_REQUESTS.inc()
        start_time = time.time()
        
        try:
            response = await func(*args, **kwargs)
            status_code = getattr(response, "status_code", 200)
            REQUEST_COUNT.labels(
                method=request.method,
                endpoint=request.url.path,
                status=status_code,
            ).inc()
            return response
        finally:
            latency = time.time() - start_time
            REQUEST_LATENCY.labels(
                method=request.method,
                endpoint=request.url.path,
            ).observe(latency)
            ACTIVE_REQUESTS.dec()
    
    return wrapper


def record_auth_failure(reason: str):
    """Record authentication failure."""
    AUTH_FAILURES.labels(reason=reason).inc()


def record_rate_limit_hit(level: str):
    """Record rate limit hit."""
    RATE_LIMIT_HITS.labels(level=level).inc()