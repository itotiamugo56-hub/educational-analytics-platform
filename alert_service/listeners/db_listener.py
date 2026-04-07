# alert_service/listeners/db_listener.py
import json
import threading
import logging
import select
import psycopg2
from psycopg2.extras import RealDictCursor
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines.alert_engine import AlertEngine

logger = logging.getLogger(__name__)

class AnalyticsListener:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.alert_engine = AlertEngine()
        self.connection = None
        self.running = False
        self.thread = None
        self.notification_count = 0
    
    def start(self):
        """Start listening for analytics inserts in a background thread"""
        self.running = True
        self.thread = threading.Thread(target=self._listen, daemon=True)
        self.thread.start()
        logger.info("Listening for analytics_insert notifications...")
    
    def _listen(self):
        """Background thread to listen for notifications"""
        while self.running:
            try:
                # Create a new connection for listening
                conn = psycopg2.connect(self.dsn, cursor_factory=RealDictCursor)
                conn.set_isolation_level(psycopg2.extensions.ISOLATION_LEVEL_AUTOCOMMIT)
                
                cursor = conn.cursor()
                cursor.execute("LISTEN analytics_insert;")
                logger.info("PostgreSQL LISTEN established on channel: analytics_insert")
                
                while self.running:
                    # Wait for notifications with timeout
                    if select.select([conn], [], [], 1) == ([], [], []):
                        continue
                    
                    conn.poll()
                    while conn.notifies:
                        notify = conn.notifies.pop(0)
                        self.notification_count += 1
                        logger.debug(f"Received notification #{self.notification_count}: {notify.payload[:100]}...")
                        
                        try:
                            # Parse the JSON payload
                            record = json.loads(notify.payload)
                            
                            # Skip if no subject_id
                            if not record.get('subject_id') or record.get('subject_id') == '':
                                logger.debug(f"Skipping notification with no subject_id: {record.get('entity_id')}")
                                continue
                                
                            logger.info(f"Processing notification: {record.get('entity_id')} ({record.get('subject_id')}) - {record.get('metric_name')} = {record.get('metric_value')}")
                            
                            # Process the record
                            self.alert_engine.process_analytics_record(record)
                            
                        except json.JSONDecodeError as e:
                            logger.error(f"JSON decode error: {e}, payload: {notify.payload[:200]}")
                        except Exception as e:
                            logger.error(f"Error processing notification: {e}", exc_info=True)
                
                cursor.close()
                conn.close()
                
            except Exception as e:
                logger.error(f"Listener error: {e}", exc_info=True)
                time.sleep(5)  # Wait before reconnecting
    
    def stop(self):
        """Stop listening"""
        self.running = False
        logger.info(f"Stopping analytics listener... (processed {self.notification_count} notifications)")