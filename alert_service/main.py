# alert_service/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import logging
from contextlib import asynccontextmanager
import threading
import time
import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api import alerts, thresholds
from listeners.db_listener import AnalyticsListener
from jobs.reconciliation import ReconciliationJob

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database connection string using environment variables
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'erip_db')
DB_USER = os.getenv('DB_USER', 'erip_user')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'postgres123')

DATABASE_DSN = f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} user={DB_USER} password={DB_PASSWORD}"

reconciliation_job = ReconciliationJob()

# Simple thread-based scheduler
class SimpleScheduler:
    def __init__(self):
        self.running = False
        self.thread = None
    
    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        logger.info("Simple scheduler started, reconciliation will run every 6 hours")
    
    def _run(self):
        while self.running:
            try:
                reconciliation_job.run_reconciliation()
            except Exception as e:
                logger.error(f"Reconciliation error: {e}")
            time.sleep(6 * 3600)  # 6 hours
    
    def shutdown(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
            logger.info("Scheduler shutdown")

scheduler = SimpleScheduler()

# Initialize listener
listener = AnalyticsListener(DATABASE_DSN)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting Alert Service...")
    
    # Start background scheduler
    scheduler.start()
    
    # Start database listener in background thread
    listener.start()
    
    logger.info("Alert Service ready on port 8004")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Alert Service...")
    scheduler.shutdown()
    listener.stop()

app = FastAPI(
    title="Alert Service",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(alerts.router)
app.include_router(thresholds.router)

@app.get("/v1/health")
async def health():
    return {"status": "healthy", "service": "alert-service", "port": 8004}

@app.options("/v1/health")
async def health_options():
    return Response(status_code=200)

@app.options("/v1/alerts/student/{student_id}")
async def student_alerts_options():
    return Response(status_code=200)

@app.options("/v1/alerts/class/{class_id}")
async def class_alerts_options():
    return Response(status_code=200)

@app.options("/v1/alerts/thresholds")
async def thresholds_options():
    return Response(status_code=200)