from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Any, List, Dict
import time

from processing.engine import DataProcessingEngine
from processing.repository import AggregateRepository
from processing.schemas import RawScore, ProcessedAggregate
from ingestion.db import get_db_connection

router = APIRouter(prefix="/v1/processing", tags=["processing"])

# Initialize engine & repository (could be injected in larger app)
engine = DataProcessingEngine()
repo = AggregateRepository()


class ProcessRunRequest(BaseModel):
    mode: str  # 'batch' or 'streaming'
    tenant_id: str | None = None
    records: list[RawScore] | None = None  # Optional for batch recompute


class ProcessRunResponse(BaseModel):
    status: str
    records_processed: int
    student_aggregates: List[Dict[str, Any]]
    subject_aggregates: List[Dict[str, Any]]


@router.post("/run", response_model=ProcessRunResponse)
async def run_processing(payload: ProcessRunRequest) -> Any:
    """
    Run data processing:
    - Streaming mode: ingest new records and update aggregates
    - Batch mode: recompute full aggregates for tenant by loading from database
    - Persist aggregates and return inserted count
    - Return detailed student and subject aggregates
    """
    try:
        if payload.mode not in ("batch", "streaming"):
            raise HTTPException(status_code=400, detail="Invalid mode")

        # Create DB connection
        db = get_db_connection()

        # For batch mode, load all data from raw_ingestion first
        if payload.mode == "batch":
            engine.load_from_db(payload.tenant_id, db)

        # Streaming: ingest records if provided
        if payload.mode == "streaming" and payload.records:
            engine.ingest_batch(payload.records, tenant_id=payload.tenant_id)

        # Compute aggregates
        results = engine.run(
            tenant_id=payload.tenant_id,
            mode=payload.mode,
            db=db
        )

        db.close()

        # Prepare detailed aggregates for Swagger
        student_aggs = [
            {
                "student_id": agg.student_id,
                "mean": agg.mean,
                "variance": agg.variance,
            }
            for agg in results["students"]
        ]
        subject_aggs = [
            {
                "subject_id": agg.subject_id,
                "mean": agg.mean,
                "variance": agg.variance,
            }
            for agg in results["subjects"]
        ]

        return JSONResponse(
            status_code=200,
            content={
                "status": "completed",
                "records_processed": len(student_aggs) + len(subject_aggs),
                "student_aggregates": student_aggs,
                "subject_aggregates": subject_aggs,
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class ProcessingStatusResponse(BaseModel):
    tenant_id: str | None
    last_processed_timestamp: int | None
    lag_seconds: float | None
    records_processed: int | None = None


@router.get("/status", response_model=ProcessingStatusResponse)
async def get_status(tenant_id: str | None = None) -> Any:
    """
    Return last processed timestamp, lag in seconds, and total processed records
    """
    last_ts = engine.last_processed_timestamp
    now_ts = int(time.time())
    lag = (now_ts - last_ts) if last_ts else None

    # Count of all persisted aggregates
    student_count = len(engine._student_scores)
    subject_count = len(engine._subject_scores)
    total_records = student_count + subject_count

    # Fix tenant formatting: return raw tenant_id value
    tenant_return = tenant_id if tenant_id else None

    return ProcessingStatusResponse(
        tenant_id=tenant_return,
        last_processed_timestamp=last_ts,
        lag_seconds=lag,
        records_processed=total_records,
    )