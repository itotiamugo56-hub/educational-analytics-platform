from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import logging

from .models_db import RawIngestion

# Configure aggressive logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class PostgresRepository:
    def __init__(self, db: Session):
        self.db = db
        logger.critical("=" * 80)
        logger.critical("PostgresRepository INITIALIZED")
        logger.critical("=" * 80)

    def save(self, record: RawIngestion) -> bool:
        """
        Returns False if duplicate (idempotent)
        """
        logger.critical("=" * 80)
        logger.critical("PostgresRepository.save CALLED")
        logger.critical(f"Record ID: {record.id}")
        logger.critical(f"Record tenant_id: {record.tenant_id}")
        logger.critical(f"Record student_id: {record.student_id}")
        logger.critical(f"Record class_id: {getattr(record, 'class_id', 'NOT_FOUND')}")
        logger.critical(f"Record subject_id: {record.subject_id}")
        logger.critical(f"Record exam_id: {record.exam_id}")
        logger.critical(f"Record score: {record.score}")
        logger.critical(f"Record attendance_count: {record.attendance_count}")
        logger.critical(f"Record timestamp: {record.timestamp}")
        logger.critical(f"Record hash: {record.hash}")
        logger.critical(f"Has class_id attribute: {hasattr(record, 'class_id')}")
        
        try:
            self.db.add(record)
            self.db.commit()
            logger.critical("✓ SAVE SUCCESSFUL - Record committed to database")
            
            # Verify by checking if class_id was actually saved
            if hasattr(record, 'class_id'):
                logger.critical(f"✓ class_id value after commit: {record.class_id}")
            else:
                logger.critical("✗ WARNING: record has no class_id attribute after commit!")
            
            return True
        except IntegrityError as e:
            self.db.rollback()
            logger.critical(f"✗ SAVE FAILED - IntegrityError (duplicate)")
            logger.critical(f"  Error details: {str(e)}")
            return False
        except Exception as e:
            self.db.rollback()
            logger.critical(f"✗ SAVE FAILED - {type(e).__name__}: {str(e)}")
            import traceback
            logger.critical(traceback.format_exc())
            return False
        finally:
            logger.critical("=" * 80)