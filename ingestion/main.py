import os
from pathlib import Path
from dotenv import load_dotenv

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import logging
import time
import uuid
import functools
import inspect

from sqlalchemy import create_engine, MetaData, Table, text
from sqlalchemy.orm import sessionmaker

# Observability imports
from observability.tracing import wire_fastapi_tracing, wire_engine_tracing
from processing.engine import DataProcessingEngine

# Load .env from same folder as script
dotenv_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=dotenv_path)

DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = int(os.getenv('DB_PORT'))  # convert to int
DB_NAME = os.getenv('DB_NAME')

DB_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DB_URL, future=True)
Session = sessionmaker(bind=engine)
metadata = MetaData()

# Example table reflection
raw_scores = Table('raw_scores', metadata, autoload_with=engine)
print("Tables loaded:", raw_scores.name)

# Setup global logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ingestion_app")

# FastAPI app
app = FastAPI(title="Ingestion + Processing API", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoints - both /health and /v1/health for compatibility
@app.get("/health")
async def health_check_root():
    """Health check endpoint at root path."""
    return {
        "status": "healthy",
        "service": "ingestion",
        "version": "1.0.0"
    }

@app.get("/v1/health")
async def health_check_v1():
    """Health check endpoint at v1 path."""
    return {
        "status": "healthy",
        "service": "ingestion",
        "version": "1.0.0"
    }

# Handle OPTIONS requests for health endpoints
@app.options("/health")
async def health_options_root():
    """Handle OPTIONS preflight requests for health endpoint."""
    return {"message": "OK"}

@app.options("/v1/health")
async def health_options_v1():
    """Handle OPTIONS preflight requests for health endpoint."""
    return {"message": "OK"}

# Middleware to log requests and latency
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    try:
        body_bytes = await request.body()
        logger.debug(f"[middleware] Request body: {body_bytes.decode(errors='replace')}")
        response = await call_next(request)
        return response
    except Exception as e:
        logger.exception(f"[middleware] Exception during request: {e}")
        raise
    finally:
        duration_ms = (time.time() - start_time) * 1000
        logger.debug(f"[middleware] Path={request.url.path} duration_ms={duration_ms:.2f}")

# Wire structured observability middleware for all endpoints
wire_fastapi_tracing(app, service_name="ingestion_app")

# Initialize DataProcessingEngine
data_engine = DataProcessingEngine()

# Async debug wrapper for streaming engine methods
def async_trace(layer: str):
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.time()
            try:
                logger.debug(f"[{layer}] START {func.__name__} args={args} kwargs={kwargs}")
                result = await func(*args, **kwargs)
                logger.debug(f"[{layer}] END {func.__name__} duration_ms={(time.time()-start)*1000:.2f}")
                return result
            except Exception as e:
                logger.exception(f"[{layer}] ERROR {func.__name__}: {e}")
                raise
        return wrapper
    return decorator

# Wrap run_streaming for debug logs
if hasattr(data_engine, "run_streaming"):
    data_engine.run_streaming = async_trace("data_engine")(data_engine.run_streaming)

# Wire structured tracing for engine methods
wire_engine_tracing(data_engine, service_name="data_engine", methods=["run", "ingest_batch"])

# Router includes
from ingestion.api import router as ingestion_router
from processing.api import router as processing_router
from analytics.api import router as analytics_router  # <-- added analytics router

app.include_router(ingestion_router)
app.include_router(processing_router)
app.include_router(analytics_router)  # <-- include analytics endpoints

# Startup / shutdown events for DB session lifecycle
@app.on_event("startup")
async def startup_event():
    logger.info("Starting up: verifying DB connection...")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection verified.")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise e

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down: disposing engine...")
    engine.dispose()
    logger.info("Engine disposed.")