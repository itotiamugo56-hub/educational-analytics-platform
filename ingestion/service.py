import hashlib
import time
from typing import Dict, Any, List
from sqlalchemy import text

from .schemas import IngestionPayload, BatchIngestionPayload, ValidationError
from .repository import repo
from .models import RawIngestionRecord
from .metrics import Metrics
from .logging_config import get_logger
from .config import IngestionConfig
from .models_db import RawIngestion
from .observability import log_event, trace_context
from .db import get_db


class IngestionService:
    """
    Deterministic, idempotent ingestion service with auto-creation of missing entities.
    """

    def __init__(
        self,
        repository=None,
        config: IngestionConfig = IngestionConfig(),
    ) -> None:
        self.repo = repository or repo
        self.config = config
        self.logger = get_logger()

    def _hash(self, payload: IngestionPayload) -> str:
        raw = (
            f"{payload.tenant_id}|{payload.student_id}|"
            f"{payload.subject_id}|{payload.exam_id}|{payload.timestamp}"
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    def _validate_timestamp(self, ts: int) -> None:
        now = int(time.time())

        if ts < self.config.min_timestamp:
            raise ValidationError("TIMESTAMP_TOO_OLD")

        if ts > now + self.config.max_future_skew_sec:
            raise ValidationError("TIMESTAMP_IN_FUTURE")

    def _ensure_student_exists(self, db, tenant_id: str, student_id: str) -> None:
        """Create student if not exists."""
        try:
            result = db.execute(
                text("SELECT 1 FROM students WHERE student_id = :student_id AND tenant_id = :tenant_id"),
                {"student_id": student_id, "tenant_id": tenant_id}
            )
            if not result.fetchone():
                db.execute(
                    text("""
                        INSERT INTO students (student_id, tenant_id, full_name, created_at)
                        VALUES (:student_id, :tenant_id, :full_name, CURRENT_TIMESTAMP)
                    """),
                    {"student_id": student_id, "tenant_id": tenant_id, "full_name": f"Student {student_id}"}
                )
                db.commit()
                self.logger.info(f"Auto-created student: {student_id} for tenant {tenant_id}")
        except Exception as e:
            self.logger.warning(f"Failed to auto-create student {student_id}: {e}")

    def _ensure_subject_exists(self, db, tenant_id: str, subject_id: str) -> None:
        """Create subject if not exists."""
        try:
            result = db.execute(
                text("SELECT 1 FROM subjects WHERE subject_id = :subject_id AND tenant_id = :tenant_id"),
                {"subject_id": subject_id, "tenant_id": tenant_id}
            )
            if not result.fetchone():
                subject_name = subject_id.replace('_', ' ').title()
                db.execute(
                    text("""
                        INSERT INTO subjects (subject_id, tenant_id, name)
                        VALUES (:subject_id, :tenant_id, :name)
                    """),
                    {"subject_id": subject_id, "tenant_id": tenant_id, "name": subject_name}
                )
                db.commit()
                self.logger.info(f"Auto-created subject: {subject_id} for tenant {tenant_id}")
        except Exception as e:
            self.logger.warning(f"Failed to auto-create subject {subject_id}: {e}")

    def _ensure_exam_exists(self, db, tenant_id: str, exam_id: str) -> None:
        """Create exam if not exists."""
        try:
            result = db.execute(
                text("SELECT 1 FROM exams WHERE exam_id = :exam_id AND tenant_id = :tenant_id"),
                {"exam_id": exam_id, "tenant_id": tenant_id}
            )
            if not result.fetchone():
                exam_name = f"Exam {exam_id}"
                db.execute(
                    text("""
                        INSERT INTO exams (exam_id, tenant_id, name, created_at)
                        VALUES (:exam_id, :tenant_id, :name, CURRENT_TIMESTAMP)
                    """),
                    {"exam_id": exam_id, "tenant_id": tenant_id, "name": exam_name}
                )
                db.commit()
                self.logger.info(f"Auto-created exam: {exam_id} for tenant {tenant_id}")
        except Exception as e:
            self.logger.warning(f"Failed to auto-create exam {exam_id}: {e}")

    def _ensure_class_exists(self, db, tenant_id: str, class_id: str) -> None:
        """Create class if not exists (optional)."""
        try:
            # Check if classes table exists
            result = db.execute(text("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'classes'
                )
            """))
            table_exists = result.fetchone()[0]
            
            if table_exists:
                result = db.execute(
                    text("SELECT 1 FROM classes WHERE class_id = :class_id AND tenant_id = :tenant_id"),
                    {"class_id": class_id, "tenant_id": tenant_id}
                )
                if not result.fetchone():
                    db.execute(
                        text("""
                            INSERT INTO classes (class_id, tenant_id, name, created_at)
                            VALUES (:class_id, :tenant_id, :name, CURRENT_TIMESTAMP)
                        """),
                        {"class_id": class_id, "tenant_id": tenant_id, "name": f"Class {class_id}"}
                    )
                    db.commit()
                    self.logger.info(f"Auto-created class: {class_id} for tenant {tenant_id}")
        except Exception as e:
            self.logger.warning(f"Failed to auto-create class {class_id}: {e}")

    def ingest_record(self, payload: IngestionPayload) -> Dict[str, Any]:
        with Metrics.timer("ingestion_latency"):
            trace_id = trace_context()
            start = time.perf_counter()

            try:
                # Get database connection for auto-creation and validation
                db = next(get_db())
                
                try:
                    # Auto-create missing entities first
                    self._ensure_student_exists(db, payload.tenant_id, payload.student_id)
                    self._ensure_subject_exists(db, payload.tenant_id, payload.subject_id)
                    self._ensure_exam_exists(db, payload.tenant_id, payload.exam_id)
                    if payload.class_id:
                        self._ensure_class_exists(db, payload.tenant_id, payload.class_id)
                    
                    # Now validate - entities now exist in DB
                    # We need to use the same connection for validation to see the newly created data
                    # The validation likely uses its own connection, so we need to ensure the data is visible
                    # Force a commit to make data visible to other connections
                    db.commit()
                    
                finally:
                    db.close()

                # Now validate using the repository (which will use its own connection)
                # The data should be visible now because we committed
                payload.validate()

                if self.config.enforce_timestamp_range:
                    self._validate_timestamp(payload.timestamp)

                hash_key = self._hash(payload)

                record = RawIngestion(
                    tenant_id=payload.tenant_id,
                    student_id=payload.student_id,
                    class_id=payload.class_id,
                    subject_id=payload.subject_id,
                    exam_id=payload.exam_id,
                    score=payload.score,
                    attendance_count=payload.attendance_count,
                    timestamp=payload.timestamp,
                    hash=hash_key,
                )

                inserted = self.repo.save(record)

                latency = (time.perf_counter() - start) * 1000

                log_event(
                    {
                        "trace_id": trace_id,
                        "event": "ingestion_attempt",
                        "tenant_id": payload.tenant_id,
                        "status": "accepted",
                        "deduplicated": not inserted,
                        "latency_ms": latency,
                    }
                )

                return {
                    "status": "accepted",
                    "deduplicated": not inserted,
                    "ingestion_id": record.id if inserted else None,
                }

            except ValidationError as e:
                return {"status": "rejected", "error": str(e)}

    def ingest_batch(self, batch: BatchIngestionPayload) -> Dict[str, Any]:
        accepted = 0
        rejected = 0
        errors: List[Dict[str, Any]] = []

        try:
            batch.validate(self.config.max_batch_size)
        except ValidationError as e:
            return {"status": "rejected", "error": str(e)}

        for i, record in enumerate(batch.records):
            result = self.ingest_record(record)

            if result["status"] == "accepted":
                accepted += 1
            else:
                rejected += 1
                errors.append({"index": i, "code": result["error"]})

        return {
            "status": "processed",
            "accepted": accepted,
            "rejected": rejected,
            "errors": errors,
        }