from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .db import Session
from .repository_pg import PostgresRepository
from .service import IngestionService
from .schemas import IngestionPayload, BatchIngestionPayload

router = APIRouter(prefix="/v1/ingestion", tags=["Ingestion"])


def get_db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


@router.post("/record")
def ingest_record(payload: IngestionPayload, db: Session = Depends(get_db)): # type: ignore
    repo = PostgresRepository(db)
    service = IngestionService(repo)
    return service.ingest_record(payload)


@router.post("/batch")
def ingest_batch(payload: BatchIngestionPayload, db: Session = Depends(get_db)): # type: ignore
    repo = PostgresRepository(db)
    service = IngestionService(repo)
    return service.ingest_batch(payload)