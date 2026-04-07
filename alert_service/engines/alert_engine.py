# engines/alert_engine.py
from typing import Dict, Optional, Tuple
import logging
from datetime import datetime
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.db import get_db_connection
from engines.recommendation import RecommendationGenerator

logger = logging.getLogger(__name__)

class AlertEngine:
    def __init__(self):
        self.recommendation_gen = RecommendationGenerator()
    
    def evaluate_risk_severity(self, thresholds: Dict, z_score: Optional[float] = None, 
                                percentile: Optional[float] = None,
                                risk_prob: Optional[float] = None) -> Tuple[Optional[str], Optional[str]]:
        """Evaluate risk severity based on available metrics"""
        
        # Check z_score (negative values indicate risk)
        if z_score is not None and z_score < 0:
            # Use z_score_risk thresholds if available, otherwise fall back to z_score
            risk_thresholds = thresholds.get('z_score_risk', thresholds.get('z_score'))
            if risk_thresholds:
                if z_score <= risk_thresholds['high']:
                    return 'high', 'z_score'
                elif z_score <= risk_thresholds['medium']:
                    return 'medium', 'z_score'
                elif z_score <= risk_thresholds['low']:
                    return 'low', 'z_score'
        
        # Check percentile
        if percentile is not None:
            if percentile <= thresholds['percentile']['high']:
                return 'high', 'percentile'
            elif percentile <= thresholds['percentile']['medium']:
                return 'medium', 'percentile'
            elif percentile <= thresholds['percentile']['low']:
                return 'low', 'percentile'
        
        # Check risk probability
        if risk_prob is not None:
            if risk_prob >= thresholds['risk_probability']['high']:
                return 'high', 'risk_probability'
            elif risk_prob >= thresholds['risk_probability']['medium']:
                return 'medium', 'risk_probability'
            elif risk_prob >= thresholds['risk_probability']['low']:
                return 'low', 'risk_probability'
        
        return None, None
    
    def evaluate_excellence(self, z_score: Optional[float] = None,
                            percentile: Optional[float] = None,
                            thresholds: Optional[Dict] = None) -> Tuple[Optional[str], Optional[str]]:
        """Identify excellence (high performers) using thresholds"""
        if thresholds is None:
            return None, None
            
        # Check z_score for excellence (positive values)
        if z_score is not None and z_score > 0:
            # Use z_score_excellence thresholds if available, otherwise fall back to z_score
            excellence_thresholds = thresholds.get('z_score_excellence', thresholds.get('z_score'))
            if excellence_thresholds:
                if z_score >= excellence_thresholds['low']:
                    return 'high', 'z_score'
                elif z_score >= excellence_thresholds['medium']:
                    return 'medium', 'z_score'
        
        # Check percentile for excellence (high values)
        if percentile is not None:
            if percentile >= 90:
                return 'high', 'percentile'
            elif percentile >= 75:
                return 'medium', 'percentile'
        
        return None, None
    
    def evaluate_trend(self, trend_slope: float, thresholds: Dict) -> Optional[Tuple[str, str]]:
        """Evaluate trend for decline warnings"""
        if trend_slope <= thresholds['trend_slope']['high']:
            return 'high', 'trend_slope'
        elif trend_slope <= thresholds['trend_slope']['medium']:
            return 'medium', 'trend_slope'
        elif trend_slope <= thresholds['trend_slope']['low']:
            return 'low', 'trend_slope'
        return None, None
    
    def _map_entity_type(self, entity_type: str) -> str:
        """Map entity_type to allowed values for alerts table"""
        # Allowed values: 'student', 'class', 'school'
        if entity_type in ['student', 'class', 'school']:
            return entity_type
        # Map 'student_advanced' and other variants to 'student'
        if entity_type and 'student' in entity_type.lower():
            return 'student'
        return 'student'  # Default to student
    
    def process_analytics_record(self, record: Dict) -> Optional[Dict]:
        """Process a single analytics record and generate alert if needed"""
        
        tenant_id = record.get('tenant_id')
        entity_type_raw = record.get('entity_type')
        entity_id = record.get('entity_id')
        subject_id = record.get('subject_id')
        metric_name = record.get('metric_name')
        metric_value = record.get('metric_value')
        timestamp = record.get('timestamp')
        
        # Skip if any required field is missing
        if not tenant_id or not entity_id or not metric_name:
            logger.debug(f"Skipping record with missing required fields: {record}")
            return None
            
        # Skip processing if no subject_id or it's empty
        if not subject_id or subject_id == '':
            logger.debug(f"Skipping record with no subject_id: {entity_id} - {metric_name}")
            return None
        
        # Map entity_type to allowed values
        entity_type = self._map_entity_type(entity_type_raw)
        
        logger.info(f"Processing record: {entity_id} (subject: {subject_id}) - {metric_name} = {metric_value}")
        
        # Get thresholds for this tenant
        thresholds = self._get_thresholds(tenant_id)
        if not thresholds:
            logger.warning(f"No thresholds found for tenant {tenant_id}")
            return None
        
        alert = None
        
        # Route based on metric type
        if metric_name == 'z_score':
            # Check if this is a risk (negative z_score) or excellence (positive z_score)
            if metric_value < 0:
                # Risk detection
                severity, used_metric = self.evaluate_risk_severity(
                    thresholds=thresholds, z_score=metric_value
                )
                if severity:
                    logger.info(f"Risk alert triggered for {entity_id} in {subject_id}: {severity} risk, z_score={metric_value}")
                    alert = self._create_alert(
                        tenant_id, entity_type, entity_id, subject_id,
                        'risk', severity, used_metric, metric_value,
                        timestamp, None
                    )
            else:
                # Excellence detection
                severity, used_metric = self.evaluate_excellence(
                    z_score=metric_value, thresholds=thresholds
                )
                if severity:
                    logger.info(f"Excellence alert triggered for {entity_id} in {subject_id}: {severity} excellence, z_score={metric_value}")
                    alert = self._create_alert(
                        tenant_id, entity_type, entity_id, subject_id,
                        'excellence', severity, used_metric, metric_value,
                        timestamp, None
                    )
        
        elif metric_name == 'percentile':
            severity, used_metric = self.evaluate_risk_severity(
                thresholds=thresholds, percentile=metric_value
            )
            if severity:
                logger.info(f"Risk alert triggered for {entity_id} in {subject_id}: {severity} risk, percentile={metric_value}")
                alert = self._create_alert(
                    tenant_id, entity_type, entity_id, subject_id,
                    'risk', severity, used_metric, metric_value,
                    timestamp, None
                )
        
        elif metric_name == 'risk_probability':
            severity, used_metric = self.evaluate_risk_severity(
                thresholds=thresholds, risk_prob=metric_value
            )
            if severity:
                logger.info(f"Risk alert triggered for {entity_id} in {subject_id}: {severity} risk, risk_prob={metric_value}")
                alert = self._create_alert(
                    tenant_id, entity_type, entity_id, subject_id,
                    'risk', severity, used_metric, metric_value,
                    timestamp, None
                )
        
        elif metric_name == 'trend_slope':
            result = self.evaluate_trend(metric_value, thresholds)
            if result:
                severity, used_metric = result
                logger.info(f"Trend alert triggered for {entity_id} in {subject_id}: {severity} trend, slope={metric_value}")
                alert = self._create_alert(
                    tenant_id, entity_type, entity_id, subject_id,
                    'trend_warning', severity, used_metric, metric_value,
                    timestamp, None
                )
        
        elif metric_name == 'anomaly_score':
            # Check anomaly detection (high anomaly score = concerning)
            if metric_value >= thresholds['anomaly_score']['high']:
                logger.info(f"Anomaly alert triggered for {entity_id} in {subject_id}: high anomaly, score={metric_value}")
                alert = self._create_alert(
                    tenant_id, entity_type, entity_id, subject_id,
                    'anomaly', 'high', 'anomaly_score', metric_value,
                    timestamp, None
                )
            elif metric_value >= thresholds['anomaly_score']['medium']:
                logger.info(f"Anomaly alert triggered for {entity_id} in {subject_id}: medium anomaly, score={metric_value}")
                alert = self._create_alert(
                    tenant_id, entity_type, entity_id, subject_id,
                    'anomaly', 'medium', 'anomaly_score', metric_value,
                    timestamp, None
                )
        
        # Save alert if generated
        if alert:
            return self._save_alert(alert)
        
        return None
    
    def _get_thresholds(self, tenant_id: str) -> Optional[Dict]:
        """Fetch thresholds for tenant"""
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT metric, low_threshold, medium_threshold, high_threshold
                    FROM alert_thresholds
                    WHERE tenant_id = %s AND enabled = TRUE
                """, (tenant_id,))
                
                thresholds = {}
                for row in cur.fetchall():
                    thresholds[row['metric']] = {
                        'low': row['low_threshold'],
                        'medium': row['medium_threshold'],
                        'high': row['high_threshold']
                    }
                logger.info(f"Loaded thresholds for tenant {tenant_id}: {list(thresholds.keys())}")
                return thresholds if thresholds else None
        except Exception as e:
            logger.error(f"Error loading thresholds: {e}")
            return None
        finally:
            conn.close()
    
    def _create_alert(self, tenant_id: str, entity_type: str, entity_id: str,
                      subject_id: Optional[str], alert_type: str, severity: str,
                      metric_used: str, metric_value: float, timestamp: int,
                      trace_id: Optional[str]) -> Dict:
        """Create alert dictionary with recommendation"""
        
        recommendation = self.recommendation_gen.generate(
            alert_type=alert_type,
            severity=severity,
            entity_type=entity_type,
            entity_id=entity_id,
            subject_id=subject_id,
            metric_used=metric_used,
            metric_value=metric_value
        )
        
        return {
            'tenant_id': tenant_id,
            'entity_type': entity_type,
            'entity_id': entity_id,
            'subject_id': subject_id,
            'alert_type': alert_type,
            'severity': severity,
            'metric_used': metric_used,
            'metric_value': metric_value,
            'recommendation': recommendation,
            'context': json.dumps({
                'generated_at': int(datetime.now().timestamp()),
                'threshold_used': metric_used
            }),
            'timestamp': timestamp if timestamp else int(datetime.now().timestamp()),
            'trace_id': trace_id
        }
    
    def _save_alert(self, alert: Dict) -> Optional[Dict]:
        """Save alert to database (duplicate prevention handled by trigger)"""
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO alerts (
                        tenant_id, entity_type, entity_id, subject_id,
                        alert_type, severity, metric_used, metric_value,
                        recommendation, context, timestamp, trace_id
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    RETURNING alert_id
                """, (
                    alert['tenant_id'], alert['entity_type'], alert['entity_id'],
                    alert['subject_id'], alert['alert_type'], alert['severity'],
                    alert['metric_used'], alert['metric_value'], alert['recommendation'],
                    alert['context'], alert['timestamp'], alert['trace_id']
                ))
                
                result = cur.fetchone()
                if result:
                    alert['alert_id'] = str(result['alert_id'])
                    conn.commit()
                    logger.info(f"Alert created: {alert['alert_id']} for {alert['entity_type']} {alert['entity_id']} in subject {alert['subject_id']}")
                    return alert
                else:
                    logger.info(f"Duplicate alert prevented for {alert['entity_id']} - {alert['alert_type']}")
                    return None
        except Exception as e:
            conn.rollback()
            logger.error(f"Error saving alert: {e}")
            return None
        finally:
            conn.close()