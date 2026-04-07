import datetime
import numpy as np
from ingestion.db import get_db
from sqlalchemy import text

def insert_analytics_record(record: dict = None, tenant_id: str = None, entity_type: str = None, 
                            entity_id: str = None, subject_id: str = None, analytics: dict = None,
                            metrics: dict = None, timestamp: int = None):
    """
    Inserts or updates analytics metrics into analytics_results table.
    Uses PostgreSQL ON CONFLICT to handle duplicate records.
    
    Can accept either a record dict or individual parameters.
    
    If record is provided, it takes precedence over individual parameters.
    
    Expects record in the format:
    {
        "tenant_id": str,
        "entity_type": str,
        "entity_id": str,
        "subject_id": str,
        "analytics": { metric_name: value, ... },
        "timestamp": int
    }
    """
    # Handle metrics parameter as alias for analytics
    if metrics is not None and analytics is None:
        analytics = metrics
    
    # If record dict is provided, use it
    if record is not None:
        tenant_id = record.get("tenant_id")
        entity_type = record.get("entity_type")
        entity_id = record.get("entity_id")
        subject_id = record.get("subject_id", "overall")
        analytics = record.get("analytics", record.get("metrics", {}))
        timestamp = record.get("timestamp", int(datetime.datetime.utcnow().timestamp()))
    
    # If no record and required parameters are missing, raise error
    if not all([tenant_id, entity_type, entity_id, analytics]):
        raise ValueError("Missing required parameters: tenant_id, entity_type, entity_id, and analytics/metrics are required")
    
    # Ensure timestamp is set
    if timestamp is None:
        timestamp = int(datetime.datetime.utcnow().timestamp())
    
    # Ensure subject_id has a default
    if subject_id is None:
        subject_id = "overall"
    
    # Get database session
    db = get_db()
    
    # Handle if get_db returns a generator (from FastAPI dependency)
    if hasattr(db, '__next__') and not hasattr(db, 'execute'):
        db = next(db)
    
    # Convert numpy types to Python native types
    def convert_value(val):
        if isinstance(val, (np.integer, np.int64, np.int32)):
            return int(val)
        elif isinstance(val, (np.floating, np.float64, np.float32)):
            return float(val)
        elif isinstance(val, np.ndarray):
            return val.tolist()
        return val
    
    # Use UPSERT with ON CONFLICT DO UPDATE
    query = text("""
    INSERT INTO analytics_results
        (tenant_id, entity_type, entity_id, subject_id, metric_name, metric_value, timestamp)
    VALUES (:tenant_id, :entity_type, :entity_id, :subject_id, :metric_name, :metric_value, :timestamp)
    ON CONFLICT (tenant_id, entity_type, entity_id, subject_id, metric_name)
    DO UPDATE SET
        metric_value = EXCLUDED.metric_value,
        timestamp = EXCLUDED.timestamp
    """)
    
    # Execute the upserts
    for metric_name, metric_value in analytics.items():
        db.execute(query, {
            'tenant_id': tenant_id,
            'entity_type': entity_type,
            'entity_id': entity_id,
            'subject_id': subject_id,
            'metric_name': metric_name,
            'metric_value': convert_value(metric_value),
            'timestamp': timestamp
        })
    
    db.commit()