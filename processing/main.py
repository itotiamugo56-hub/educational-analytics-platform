"""Processing service main application."""

import os
from pathlib import Path
from dotenv import load_dotenv

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import logging
import time
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from processing.api import router as processing_router

# Load .env
dotenv_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=dotenv_path)

DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = int(os.getenv('DB_PORT'))
DB_NAME = os.getenv('DB_NAME')

DB_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DB_URL, future=True)
SessionLocal = sessionmaker(bind=engine)

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("processing_app")

# FastAPI app
app = FastAPI(title="Processing API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    trace_id = request.headers.get("X-Trace-ID", str(uuid.uuid4()))
    
    logger.debug(f"[{trace_id}] {request.method} {request.url.path}")
    
    response = await call_next(request)
    
    duration_ms = (time.time() - start_time) * 1000
    logger.debug(f"[{trace_id}] Completed {response.status_code} in {duration_ms:.2f}ms")
    
    response.headers["X-Trace-ID"] = trace_id
    response.headers["X-Latency-Ms"] = str(int(duration_ms))
    
    return response

# Include processing router
app.include_router(processing_router)

# Health check
@app.get("/v1/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "processing",
        "version": "1.0.0"
    }

# Readiness check
@app.get("/v1/health/ready")
async def readiness_check():
    """Readiness check - verifies database connection."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "status": "ready",
            "service": "processing",
            "database": "connected"
        }
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return {
            "status": "not_ready",
            "service": "processing",
            "database": "disconnected",
            "error": str(e)
        }, 503

# Startup event
@app.on_event("startup")
async def startup_event():
    """Verify database connection on startup."""
    logger.info("Starting up: verifying DB connection...")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection verified.")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        raise e

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Clean up database connections."""
    logger.info("Shutting down: disposing engine...")
    engine.dispose()
    logger.info("Engine disposed.")