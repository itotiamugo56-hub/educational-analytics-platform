import time
import functools
import inspect
import hashlib
from fastapi import FastAPI, Request, Response
from contextvars import ContextVar
from .aspect import StructuredLogger, Metrics, get_trace_id, new_span, trace

logger = StructuredLogger()
metrics = Metrics()


def wire_fastapi_tracing(app: FastAPI, service_name: str = "fastapi_app"):
    """
    Adds middleware to trace all FastAPI requests with structured logging,
    including request/response bodies and hashes for tamper-evident audit.
    Handles streaming and Content-Length safely even on exceptions.
    """

    @app.middleware("http")
    async def trace_requests(request: Request, call_next):
        trace_id = get_trace_id()
        span_id = new_span()
        start = time.time()
        status = "success"
        error = None
        request_body = b""
        response_body = b""
        hash_chain = None
        response = None

        try:
            # Capture request body
            request_body = await request.body()

            # Call endpoint
            response = await call_next(request)

            # Safely capture response body without breaking streaming
            if hasattr(response, "body_iterator"):
                # Consume body iterator into bytes
                body_chunks = []
                async for chunk in response.body_iterator:
                    body_chunks.append(chunk)
                response_body = b"".join(body_chunks)
                
                # Create an async iterator wrapper
                class AsyncIteratorWrapper:
                    def __init__(self, data):
                        self.data = data
                        self.index = 0
                    
                    def __aiter__(self):
                        return self
                    
                    async def __anext__(self):
                        if self.index < len(self.data):
                            chunk = self.data[self.index]
                            self.index += 1
                            return chunk
                        raise StopAsyncIteration
                
                # Replace with async iterator
                response.body_iterator = AsyncIteratorWrapper([response_body])
                if hasattr(response, "headers"):
                    response.headers["content-length"] = str(len(response_body))
            elif hasattr(response, "body"):
                response_body = response.body

            return response

        except Exception as e:
            status = "error"
            error = str(e)
            # Ensure we still log even on failure
            if response is None:
                # Create minimal response to capture
                response_body = b""
            raise

        finally:
            latency = (time.time() - start) * 1000
            metrics.record(request.url.path, latency)

            # Compute hashes for request and response
            req_hash = hashlib.sha256(request_body).hexdigest()
            resp_hash = hashlib.sha256(response_body).hexdigest()

            # Chain previous hash if exists for audit immutability
            prev_chain_hash = getattr(metrics, "last_hash", "")
            hash_chain_input = f"{prev_chain_hash}{req_hash}{resp_hash}{latency}{status}"
            hash_chain = hashlib.sha256(hash_chain_input.encode()).hexdigest()
            metrics.last_hash = hash_chain

            logger.log({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "trace_id": trace_id,
                "span_id": span_id,
                "service": service_name,
                "function": request.url.path,
                "latency_ms": latency,
                "status": status,
                "error": error,
                "request_body": request_body.decode(errors="replace"),
                "response_body": response_body.decode(errors="replace"),
                "request_hash": req_hash,
                "response_hash": resp_hash,
                "chain_hash": hash_chain
            })


def wire_engine_tracing(engine, service_name: str = "data_engine", methods=None):
    """
    Dynamically wraps specified methods of an engine with structured tracing.
    Defaults to wrapping 'run' and 'ingest_batch'.
    """
    if methods is None:
        methods = ["run", "ingest_batch"]

    for name, func in inspect.getmembers(engine, predicate=inspect.ismethod):
        if name in methods:
            setattr(engine, name, trace(service=service_name)(func))