import logging
from typing import Dict, Optional, List
from sqlalchemy import text
from .db import get_db
from .models_db import RawIngestion

# Configure aggressive logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class PostgresAnalyticsRepository:
    """
    PostgreSQL-based repository for analytics queries and storage.
    """

    def save(self, record: RawIngestion) -> bool:
        """
        Save a record to PostgreSQL with aggressive logging.
        """
        # LOG EVERYTHING BEFORE SAVE
        logger.critical("=" * 80)
        logger.critical("SAVE ATTEMPT - RECORD DETAILS:")
        logger.critical(f"  tenant_id: {record.tenant_id}")
        logger.critical(f"  student_id: {record.student_id}")
        logger.critical(f"  class_id: {getattr(record, 'class_id', 'NOT_FOUND')}")
        logger.critical(f"  subject_id: {record.subject_id}")
        logger.critical(f"  exam_id: {record.exam_id}")
        logger.critical(f"  score: {record.score}")
        logger.critical(f"  attendance_count: {record.attendance_count}")
        logger.critical(f"  timestamp: {record.timestamp}")
        logger.critical(f"  hash: {record.hash}")
        logger.critical(f"  id: {record.id}")
        
        # Log if class_id attribute exists on the model
        logger.critical(f"  Has class_id attribute: {hasattr(record, 'class_id')}")
        if hasattr(record, 'class_id'):
            logger.critical(f"  class_id value: {record.class_id}")
        
        db = next(get_db())
        try:
            # Log before insert
            logger.critical("ATTEMPTING INSERT INTO raw_ingestion")
            
            db.add(record)
            db.commit()
            
            # Log success
            logger.critical("INSERT SUCCESSFUL")
            
            # Verify by querying back
            verify = db.execute(
                text("SELECT id, tenant_id, student_id, class_id, subject_id FROM raw_ingestion WHERE hash = :hash"),
                {"hash": record.hash}
            ).fetchone()
            
            if verify:
                logger.critical(f"VERIFICATION - Retrieved class_id: {verify.class_id}")
                logger.critical(f"VERIFICATION - All fields: {dict(verify._mapping)}")
            else:
                logger.critical("VERIFICATION FAILED - Record not found after insert")
            
            return True
            
        except Exception as e:
            db.rollback()
            logger.critical(f"INSERT FAILED: {str(e)}")
            logger.critical(f"Exception type: {type(e).__name__}")
            import traceback
            logger.critical(traceback.format_exc())
            return False
        finally:
            db.close()
            logger.critical("=" * 80)

    def fetch_student_features(self, tenant_id: str, student_id: Optional[str] = None, subject_id: Optional[str] = None) -> List[Dict]:
        logger.debug(f"fetch_student_features called: tenant_id={tenant_id}, student_id={student_id}, subject_id={subject_id}")
        db = next(get_db())
        try:
            query = """
                SELECT 
                    student_id,
                    subject_id,
                    AVG(mean) as mean,
                    COUNT(*) as exam_count,
                    MAX(attendance_count) as attendance_count
                FROM aggregates
                WHERE tenant_id = :tenant_id
                  AND student_id != 'aggregate'
            """
            params = {"tenant_id": tenant_id}
            
            if student_id:
                query += " AND student_id = :student_id"
                params["student_id"] = student_id
            if subject_id:
                query += " AND subject_id = :subject_id"
                params["subject_id"] = subject_id
                
            query += " GROUP BY student_id, subject_id"
            
            logger.debug(f"Executing query: {query}")
            logger.debug(f"Params: {params}")
            
            result = db.execute(text(query), params)
            rows = result.fetchall()
            
            logger.debug(f"Found {len(rows)} rows")
            for row in rows:
                logger.debug(f"Row: student_id={row.student_id}, subject_id={row.subject_id}, mean={row.mean}")
            
            return [
                {
                    "student_id": row.student_id,
                    "subject_id": row.subject_id,
                    "mean": float(row.mean),
                    "attendance_count": row.attendance_count,
                    "trend_slope": 0.0
                }
                for row in rows
            ]
        finally:
            db.close()

    def fetch_class_student_features(self, tenant_id: str, class_id: str) -> List[Dict]:
        logger.critical(f"fetch_class_student_features called: tenant_id={tenant_id}, class_id={class_id}")
        db = next(get_db())
        try:
            query = """
                SELECT 
                    student_id,
                    subject_id,
                    mean,
                    variance,
                    attendance_count,
                    trend_slope
                FROM aggregates
                WHERE tenant_id = :tenant_id
                  AND class_id = :class_id
                  AND student_id != 'aggregate'
                ORDER BY student_id, subject_id
            """
            logger.critical(f"Executing query: {query}")
            logger.critical(f"Params: tenant_id={tenant_id}, class_id={class_id}")
            
            result = db.execute(text(query), {"tenant_id": tenant_id, "class_id": class_id})
            rows = result.fetchall()
            
            logger.critical(f"Found {len(rows)} rows for class_id={class_id}")
            for row in rows:
                logger.critical(f"Row: student_id={row.student_id}, subject_id={row.subject_id}, mean={row.mean}")
            
            return [
                {
                    "student_id": row.student_id,
                    "subject_id": row.subject_id,
                    "mean": float(row.mean),
                    "attendance_count": row.attendance_count,
                    "trend_slope": row.trend_slope
                }
                for row in rows
            ]
        finally:
            db.close()

    def fetch_model_params(self, model_name: str) -> Dict:
        default_params = {
            "student_risk": {"beta_0": -1.5, "beta_1": 0.8, "beta_2": 0.5, "beta_3": 0.3},
            "score_forecast": {"beta": 1.0}
        }
        return default_params.get(model_name, {})


# Create repository instance
repo = PostgresAnalyticsRepository()

# Expose module-level functions for imports
fetch_student_features = repo.fetch_student_features
fetch_class_student_features = repo.fetch_class_student_features
fetch_model_params = repo.fetch_model_params
save_record = repo.save