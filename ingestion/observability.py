import logging
import json
import time
import uuid


def get_logger():
    logger = logging.getLogger("ingestion")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("%(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def log_event(event: dict):
    logger = get_logger()
    logger.info(json.dumps(event))


def trace_context():
    return str(uuid.uuid4())


class Metrics:
    @staticmethod
    def record(metric: str, value: float):
        print(json.dumps({"metric": metric, "value": value}))

    @staticmethod
    def timer():
        start = time.perf_counter()
        yield lambda: (time.perf_counter() - start) * 1000