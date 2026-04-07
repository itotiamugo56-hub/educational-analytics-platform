# engines/recommendation.py
from typing import Optional

class RecommendationGenerator:
    """Generate actionable, numeric recommendations based on alerts"""
    
    def generate(self, alert_type: str, severity: str, entity_type: str,
                 entity_id: str, subject_id: Optional[str], metric_used: str,
                 metric_value: float) -> str:
        
        if alert_type == 'risk':
            return self._risk_recommendation(severity, entity_type, subject_id, metric_used, metric_value)
        elif alert_type == 'excellence':
            return self._excellence_recommendation(entity_type, subject_id, metric_used, metric_value)
        elif alert_type == 'trend_warning':
            return self._trend_recommendation(severity, subject_id, metric_value)
        elif alert_type == 'anomaly':
            return self._anomaly_recommendation(severity, entity_type, subject_id)
        
        return "Monitor student progress regularly"
    
    def _risk_recommendation(self, severity: str, entity_type: str,
                            subject_id: Optional[str], metric_used: str,
                            metric_value: float) -> str:
        
        subject_text = f" in {subject_id}" if subject_id else ""
        
        if severity == 'high':
            if metric_used == 'z_score':
                return f"URGENT: Student{subject_text} is {abs(metric_value):.1f}σ below average. Immediate intervention required - schedule parent meeting within 48 hours, assign tutoring 3x/week."
            elif metric_used == 'percentile':
                return f"CRITICAL: Student{subject_text} is in bottom {int(metric_value)}th percentile. Escalate to academic support team immediately."
            else:
                return f"EMERGENCY: Student{subject_text} at {metric_value*100:.0f}% risk of failure. Mandatory intervention plan required by end of week."
        
        elif severity == 'medium':
            if metric_used == 'z_score':
                return f"Priority: Student{subject_text} is {abs(metric_value):.1f}σ below average. Increase monitoring to weekly check-ins, review recent assessments."
            elif metric_used == 'percentile':
                return f"Attention: Student{subject_text} in bottom {int(metric_value)}th percentile. Schedule academic counseling session within 2 weeks."
            else:
                return f"Monitor: Student{subject_text} at {metric_value*100:.0f}% risk. Implement targeted support in weak areas."
        
        else:  # low
            if metric_used == 'z_score':
                return f"Watchlist: Student{subject_text} is {abs(metric_value):.1f}σ below average. Regular monitoring and quarterly check-ins recommended."
            else:
                return f"Early Warning: Student{subject_text} showing initial signs of struggle. Document interventions and monitor next assessment."
    
    def _excellence_recommendation(self, entity_type: str, subject_id: Optional[str],
                                  metric_used: str, metric_value: float) -> str:
        
        subject_text = f" in {subject_id}" if subject_id else ""
        
        if metric_used == 'z_score':
            return f"EXCELLENCE: Student{subject_text} performing at {metric_value:.1f}σ above average. Consider enrichment programs, peer tutoring leadership, or advanced coursework."
        else:
            return f"OUTSTANDING: Student{subject_text} in top {100-int(metric_value)}th percentile. Provide opportunities for mentorship and academic challenges."
    
    def _trend_recommendation(self, severity: str, subject_id: Optional[str],
                             metric_value: float) -> str:
        
        subject_text = f" in {subject_id}" if subject_id else ""
        decline_rate = abs(metric_value)
        
        if severity == 'high':
            return f"URGENT: Declining trend{subject_text} at -{decline_rate:.1f} points per assessment. Immediate intervention required - review teaching approach, provide remediation, schedule parent meeting."
        elif severity == 'medium':
            return f"ATTENTION: Sustained decline{subject_text} at -{decline_rate:.1f} points per assessment. Increase support, identify root causes within 2 weeks."
        else:
            return f"WATCH: Negative trend detected{subject_text} at -{decline_rate:.1f} points per assessment. Monitor next 2 assessments before escalation."
    
    def _anomaly_recommendation(self, severity: str, entity_type: str,
                               subject_id: Optional[str]) -> str:
        
        subject_text = f" in {subject_id}" if subject_id else ""
        
        if severity == 'high':
            return f"CRITICAL: Significant performance anomaly detected for {entity_type}{subject_text}. Immediate case review required - investigate external factors, verify assessment integrity."
        else:
            return f"ALERT: Unusual performance pattern{subject_text}. Review recent activities, check for data quality issues, monitor next assessment."