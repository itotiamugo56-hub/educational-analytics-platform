# alert_service/jobs/reconciliation.py

import logging
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines.alert_engine import AlertEngine
from models.db import get_db_connection

logger = logging.getLogger(__name__)

class ReconciliationJob:
    def __init__(self):
        self.alert_engine = AlertEngine()
        self.last_processed_timestamp = None
    
    def run_reconciliation(self):
        """Scan recent analytics for missed alerts"""
        logger.info("Running reconciliation job...")
        
        # Look at analytics from last 1 hour only (reduce processing load)
        cutoff_time = int((datetime.now() - timedelta(hours=1)).timestamp())
        
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                # Only process records that haven't generated alerts recently
                cur.execute("""
                    SELECT a.*
                    FROM analytics_results a
                    WHERE a.timestamp >= %s
                    AND NOT EXISTS (
                        SELECT 1 FROM alerts al
                        WHERE al.tenant_id = a.tenant_id
                        AND al.entity_id = a.entity_id
                        AND al.subject_id = a.subject_id
                        AND al.metric_used = a.metric_name
                        AND al.created_at > NOW() - INTERVAL '24 hours'
                    )
                    ORDER BY a.timestamp DESC
                    LIMIT 100
                """, (cutoff_time,))
                
                records = cur.fetchall()
                columns = [desc[0] for desc in cur.description]
                
                processed = 0
                created = 0
                
                for record in records:
                    record_dict = dict(zip(columns, record))
                    result = self.alert_engine.process_analytics_record(record_dict)
                    if result:
                        created += 1
                    processed += 1
                
                logger.info(f"Reconciliation complete: processed {processed} records, created {created} new alerts")
                
        except Exception as e:
            logger.error(f"Reconciliation error: {e}")
        finally:
            conn.close()