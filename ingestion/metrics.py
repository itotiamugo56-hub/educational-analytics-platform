import time
from contextlib import contextmanager


class Metrics:
    """
    Minimal observability hooks (replace with Prometheus/OpenTelemetry).
    """

    @staticmethod
    @contextmanager
    def timer(metric_name: str):
        start = time.perf_counter()
        yield
        duration = (time.perf_counter() - start) * 1000
        print(f"[METRIC] {metric_name}={duration:.2f}ms")