from __future__ import annotations
from typing import Iterable, Dict, Tuple, List, Optional
from collections import defaultdict
import math
import logging
import time

from .schemas import RawScore, ProcessedAggregate
from analytics.predictive import PredictiveAnalytics
from analytics.db_writer import insert_analytics_record
logger = logging.getLogger("analytics")
logger.setLevel(logging.INFO)


class DataProcessingEngine:
    """
    Engine to transform raw scores into normalized aggregates and feature metrics.
    
    Features:
    - Batch aggregation
    - Incremental updates
    - Mean and variance computation
    - Rolling mean, min/max, and trend slope
    - Attendance count tracking
    - Structured logging for writes
    - Automatic M1 analytics persistence
    - Predictive analytics layer
    - Per-subject analytics for students
    """

    def __init__(self, rolling_window: int = 5, predictive_params: Dict[str, float] | None = None) -> None:
        self._student_scores: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
        self._student_subject_scores: Dict[str, Dict[str, List[Tuple[int, float]]]] = defaultdict(lambda: defaultdict(list))
        self._student_class: Dict[str, Optional[str]] = {}
        self._subject_scores: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
        self._student_attendance: Dict[str, int] = defaultdict(int)
        self.rolling_window = rolling_window
        self.last_processed_timestamp: int | None = None
        self.predictive_model = PredictiveAnalytics(predictive_params or {"beta_0": 0.1, "beta_1": 0.5, "beta_2": 0.2, "beta_3": -0.1})

    def ingest_batch(self, records: Iterable[RawScore], tenant_id: str | None = None) -> None:
        for record in records:
            if tenant_id and record.tenant_id != tenant_id:
                continue
            self._student_scores[record.student_id].append((record.timestamp, record.score))
            self._student_subject_scores[record.student_id][record.subject_id].append((record.timestamp, record.score))
            if hasattr(record, 'class_id') and record.class_id:
                self._student_class[record.student_id] = record.class_id
            self._subject_scores[record.subject_id].append((record.timestamp, record.score))
            self._student_attendance[record.student_id] += record.attendance_count if hasattr(record, "attendance_count") else 1
            self.last_processed_timestamp = max(self.last_processed_timestamp or 0, record.timestamp)

    def load_from_db(self, tenant_id: str, db) -> None:
        """Load raw ingestion records from database for a tenant."""
        cursor = db.cursor()
        
        # Fetch all records for this tenant from raw_ingestion
        cursor.execute("""
            SELECT student_id, class_id, subject_id, exam_id, score, attendance_count, timestamp
            FROM raw_ingestion
            WHERE tenant_id = %s
            ORDER BY timestamp ASC
        """, (tenant_id,))
        
        rows = cursor.fetchall()
        
        # Create RawScore objects and ingest them
        for row in rows:
            record = RawScore(
                tenant_id=tenant_id,
                student_id=row[0],
                class_id=row[1],
                subject_id=row[2],
                exam_id=row[3],
                score=row[4],
                attendance_count=row[5],
                timestamp=row[6]
            )
            self.ingest_batch([record], tenant_id=tenant_id)
        
        cursor.close()
        logger.info(f"Loaded {len(rows)} records from database for tenant {tenant_id}")

    def compute_mean_variance(self, scores: List[float]) -> Tuple[float, float]:
        n = len(scores)
        if n == 0:
            return 0.0, 0.0
        mean = sum(scores) / n
        variance = sum((x - mean) ** 2 for x in scores) / n
        return mean, variance

    def compute_feature_metrics(self, time_scores: List[Tuple[int, float]]) -> Dict[str, float]:
        if not time_scores:
            return {
                "count": 0,
                "mean": 0.0,
                "variance": 0.0,
                "min": 0.0,
                "max": 0.0,
                f"rolling_mean_{self.rolling_window}": 0.0,
                "trend_slope": 0.0,
            }

        time_scores.sort(key=lambda x: x[0])
        timestamps, scores = zip(*time_scores)
        mean, variance = self.compute_mean_variance(list(scores))
        count = len(scores)
        min_val, max_val = min(scores), max(scores)

        rolling_mean = sum(scores[-self.rolling_window:]) / self.rolling_window if count >= self.rolling_window else mean

        n = count
        slope = 0.0
        if n > 1:
            x_mean = sum(timestamps) / n
            y_mean = mean
            numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(timestamps, scores))
            denominator = sum((x - x_mean) ** 2 for x in timestamps)
            slope = numerator / denominator if denominator != 0 else 0.0

        return {
            "count": count,
            "mean": mean,
            "variance": variance,
            "min": min_val,
            "max": max_val,
            f"rolling_mean_{self.rolling_window}": rolling_mean,
            "trend_slope": slope,
        }

    def persist_aggregates(self, db, student_aggregates: List[ProcessedAggregate], subject_aggregates: List[ProcessedAggregate]):
        cursor = db.cursor()
        for agg in student_aggregates:
            student_subject_id = agg.subject_id or "overall"
            cursor.execute("""
                INSERT INTO aggregates (student_id, subject_id, mean, variance, tenant_id, trend_slope, attendance_count, class_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (student_id, subject_id, tenant_id) DO UPDATE
                SET mean = EXCLUDED.mean,
                    variance = EXCLUDED.variance,
                    trend_slope = EXCLUDED.trend_slope,
                    attendance_count = EXCLUDED.attendance_count,
                    class_id = EXCLUDED.class_id
            """, (
                agg.student_id,
                student_subject_id,
                agg.mean,
                agg.variance,
                agg.tenant_id,
                agg.trend_slope,
                agg.attendance_count,
                agg.class_id if hasattr(agg, 'class_id') else None
            ))
        for agg in subject_aggregates:
            subject_student_id = agg.student_id or "aggregate"
            cursor.execute("""
                INSERT INTO aggregates (student_id, subject_id, mean, variance, tenant_id, trend_slope, attendance_count, class_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (student_id, subject_id, tenant_id) DO UPDATE
                SET mean = EXCLUDED.mean,
                    variance = EXCLUDED.variance,
                    trend_slope = EXCLUDED.trend_slope,
                    class_id = EXCLUDED.class_id
            """, (
                subject_student_id,
                agg.subject_id,
                agg.mean,
                agg.variance,
                agg.tenant_id,
                agg.trend_slope,
                0,
                agg.class_id if hasattr(agg, 'class_id') else None
            ))
        db.commit()
        cursor.close()
        logger.info("Persisted aggregates",
                    extra={"student_count": len(student_aggregates),
                           "subject_count": len(subject_aggregates),
                           "tenant_id": student_aggregates[0].tenant_id if student_aggregates else None})

    def persist_m1_analytics(self, db, tenant_id: str):
        cursor = db.cursor()
        timestamp = int(time.time())

        # NEW: Subject-level analytics per student (individual subject scores)
        # This is the key fix - compute per-student, per-subject analytics
        cursor.execute("""
            SELECT student_id, subject_id, mean
            FROM aggregates
            WHERE tenant_id = %s AND subject_id != '' AND subject_id != 'overall'
        """, (tenant_id,))
        student_subject_rows = cursor.fetchall()

        # Group by subject_id to compute global metrics per subject
        subject_global_scores = defaultdict(list)
        for student_id, subject_id, mean in student_subject_rows:
            subject_global_scores[subject_id].append(mean)

        # For each student-subject pair, compute z_score and percentile
        for student_id, subject_id, mean in student_subject_rows:
            global_scores = subject_global_scores.get(subject_id, [mean])
            mu = sum(global_scores) / len(global_scores) if global_scores else mean
            sigma = math.sqrt(sum((x - mu) ** 2 for x in global_scores) / len(global_scores)) if len(global_scores) > 1 else 1.0
            z = (mean - mu) / sigma if sigma != 0 else 0.0
            percentile = sum(1 for x in global_scores if x <= mean) / len(global_scores) * 100 if global_scores else 50.0

            # Insert per-subject analytics for this student
            for metric_name, metric_value in [("z_score", z), ("percentile", percentile)]:
                cursor.execute("""
                    INSERT INTO analytics_results
                        (tenant_id, entity_type, entity_id, subject_id, metric_name, metric_value, timestamp)
                    VALUES (%s,'student',%s,%s,%s,%s,%s)
                    ON CONFLICT (tenant_id, entity_type, entity_id, subject_id, metric_name)
                    DO UPDATE SET metric_value = EXCLUDED.metric_value, timestamp = EXCLUDED.timestamp
                """, (tenant_id, student_id, subject_id, metric_name, metric_value, timestamp))

        # Subject-level overall analytics (aggregate across all students per subject)
        cursor.execute("""
            SELECT subject_id, mean
            FROM aggregates
            WHERE tenant_id = %s AND subject_id != '' AND subject_id != 'overall'
        """, (tenant_id,))
        subject_rows = cursor.fetchall()

        subject_scores = defaultdict(list)
        for subject_id, mean in subject_rows:
            subject_scores[subject_id].append(mean)

        for subject_id, scores in subject_scores.items():
            mu = sum(scores) / len(scores) if scores else 0
            sigma = math.sqrt(sum((x - mu) ** 2 for x in scores) / len(scores)) if len(scores) > 1 else 1.0
            for mean in scores:
                z = (mean - mu) / sigma if sigma != 0 else 0.0
                percentile = sum(1 for x in scores if x <= mean) / len(scores) * 100 if scores else 50.0
                # Insert subject-level analytics (aggregated by subject, not per student)
                # This is for the subject aggregates table
                for metric_name, metric_value in [("z_score", z), ("percentile", percentile)]:
                    cursor.execute("""
                        INSERT INTO analytics_results
                            (tenant_id, entity_type, entity_id, subject_id, metric_name, metric_value, timestamp)
                        VALUES (%s,'subject',%s,%s,%s,%s,%s)
                        ON CONFLICT (tenant_id, entity_type, entity_id, subject_id, metric_name)
                        DO UPDATE SET metric_value = EXCLUDED.metric_value, timestamp = EXCLUDED.timestamp
                    """, (tenant_id, subject_id, subject_id, metric_name, metric_value, timestamp))

        # Overall student metrics (already existing)
        cursor.execute("""
            SELECT student_id, mean
            FROM aggregates
            WHERE tenant_id = %s AND subject_id = 'overall'
        """, (tenant_id,))
        student_rows = cursor.fetchall()

        student_subject_means = defaultdict(list)
        for student_id, mean in student_rows:
            cursor.execute("""
                SELECT mean
                FROM aggregates
                WHERE tenant_id = %s AND student_id = %s AND subject_id != '' AND subject_id != 'overall'
            """, (tenant_id, student_id))
            subj_means = [row[0] for row in cursor.fetchall()]
            if subj_means:
                overall_mean = sum(subj_means) / len(subj_means)
                student_subject_means[student_id].append(overall_mean)

        for student_id, values in student_subject_means.items():
            if not values:
                continue
            mu = sum(values) / len(values) if values else 0
            sigma = math.sqrt(sum((x - mu) ** 2 for x in values) / len(values)) if len(values) > 1 else 1.0
            for m in values:
                z = (m - mu) / sigma if sigma != 0 else 0.0
                percentile = sum(1 for x in values if x <= m) / len(values) * 100 if values else 50.0
                for metric_name, metric_value in [("z_score", z), ("percentile", percentile)]:
                    cursor.execute("""
                        INSERT INTO analytics_results
                            (tenant_id, entity_type, entity_id, subject_id, metric_name, metric_value, timestamp)
                        VALUES (%s,'student',%s,'overall',%s,%s,%s)
                        ON CONFLICT (tenant_id, entity_type, entity_id, subject_id, metric_name)
                        DO UPDATE SET metric_value = EXCLUDED.metric_value, timestamp = EXCLUDED.timestamp
                    """, (tenant_id, student_id, metric_name, metric_value, timestamp))
        db.commit()
        cursor.close()
        logger.info("Persisted M1 analytics", extra={"tenant_id": tenant_id})

    def run(self, tenant_id: str | None = None, mode: str = "streaming", db=None) -> Dict[str, List[ProcessedAggregate]]:
        result_students = []
        result_subjects = []
        result_student_subjects = []  # NEW: Store per-student, per-subject aggregates

        # Process overall student aggregates
        for sid, ts_scores in self._student_scores.items():
            metrics = self.compute_feature_metrics(ts_scores)
            attendance_count = self._student_attendance.get(sid, 0)
            class_id = self._student_class.get(sid)
            result_students.append(
                ProcessedAggregate(
                    student_id=sid,
                    subject_id="overall",
                    mean=metrics["mean"],
                    variance=metrics["variance"],
                    trend_slope=metrics["trend_slope"],
                    attendance_count=attendance_count,
                    tenant_id=tenant_id or "",
                    class_id=class_id
                )
            )

        # NEW: Process per-student, per-subject aggregates
        for sid, subject_scores in self._student_subject_scores.items():
            for subject_id, ts_scores in subject_scores.items():
                metrics = self.compute_feature_metrics(ts_scores)
                attendance_count = self._student_attendance.get(sid, 0)
                class_id = self._student_class.get(sid)
                result_student_subjects.append(
                    ProcessedAggregate(
                        student_id=sid,
                        subject_id=subject_id,
                        mean=metrics["mean"],
                        variance=metrics["variance"],
                        trend_slope=metrics["trend_slope"],
                        attendance_count=attendance_count,
                        tenant_id=tenant_id or "",
                        class_id=class_id
                    )
                )

        # Process overall subject aggregates
        for sub_id, ts_scores in self._subject_scores.items():
            metrics = self.compute_feature_metrics(ts_scores)
            result_subjects.append(
                ProcessedAggregate(
                    student_id="aggregate",
                    subject_id=sub_id,
                    mean=metrics["mean"],
                    variance=metrics["variance"],
                    trend_slope=metrics["trend_slope"],
                    attendance_count=0,
                    tenant_id=tenant_id or ""
                )
            )

        if db:
            # Combine all aggregates for persistence
            all_student_aggregates = result_students + result_student_subjects
            self.persist_aggregates(db, all_student_aggregates, result_subjects)
            
            if tenant_id:
                self.persist_m1_analytics(db, tenant_id)

                # --- PREDICTIVE ANALYTICS HOOK ---
                timestamp = int(time.time())
                
                # First, create class-level aggregates from raw data
                # Group student scores by class_id
                class_scores_by_student = defaultdict(list)
                for student in result_students:
                    if student.class_id:
                        class_scores_by_student[student.class_id].append(student.mean)
                
                # Create class-level aggregates in the aggregates table
                for class_id, scores in class_scores_by_student.items():
                    if scores:
                        mean_class = sum(scores) / len(scores)
                        variance_class = sum((x - mean_class) ** 2 for x in scores) / len(scores) if len(scores) > 1 else 0.0
                        # Insert class-level aggregate
                        cursor = db.cursor()
                        cursor.execute("""
                            INSERT INTO aggregates (student_id, subject_id, mean, variance, tenant_id, trend_slope, attendance_count, class_id)
                            VALUES ('class_aggregate', 'overall', %s, %s, %s, 0, %s, %s)
                            ON CONFLICT (student_id, subject_id, tenant_id) DO UPDATE
                            SET mean = EXCLUDED.mean,
                                variance = EXCLUDED.variance,
                                class_id = EXCLUDED.class_id
                        """, (mean_class, variance_class, tenant_id, len(scores), class_id))
                        db.commit()
                        cursor.close()
                        logger.info(f"Created class aggregate for {class_id}: mean={mean_class}, students={len(scores)}")
                
                for student in result_students:
                    prob_fail = self.predictive_model.risk_probability(
                        z_score=student.trend_slope,
                        trend_slope=student.trend_slope,
                        attendance=student.attendance_count
                    )
                    forecast_score = self.predictive_model.score_forecast(
                        current_score=student.mean,
                        trend_slope=student.trend_slope
                    )
                    ci_lower, ci_upper = self.predictive_model.confidence_interval(
                        forecast=forecast_score,
                        std_dev=math.sqrt(student.variance)
                    )
                    metrics = {
                        "risk_probability": prob_fail,
                        "forecast_score": forecast_score,
                        "forecast_ci_lower": ci_lower,
                        "forecast_ci_upper": ci_upper
                    }
                    insert_analytics_record(
                        tenant_id=tenant_id,
                        entity_type="student",
                        entity_id=student.student_id,
                        subject_id="overall",
                        metrics=metrics,
                        timestamp=timestamp
                    )

                # Class-level predictive using actual class_id from aggregates
                class_scores = defaultdict(list)
                for student in result_students:
                    if student.class_id:
                        class_scores[student.class_id].append(student.mean)
                for class_id, scores in class_scores.items():
                    mean_class = sum(scores)/len(scores) if scores else 0
                    for metric_name, metric_value in [("forecast_mean", mean_class)]:
                        insert_analytics_record(
                            tenant_id=tenant_id,
                            entity_type="class",
                            entity_id=class_id,
                            subject_id="overall",
                            metrics={metric_name: metric_value},
                            timestamp=timestamp
                        )

                # School-level predictive
                all_scores = [s.mean for s in result_students]
                if all_scores:
                    school_mean = sum(all_scores)/len(all_scores)
                    insert_analytics_record(
                        tenant_id=tenant_id,
                        entity_type="school",
                        entity_id="sch_01",
                        subject_id="overall",
                        metrics={"forecast_mean": school_mean},
                        timestamp=timestamp
                    )

        logger.info(
            "Completed run computation",
            extra={
                "student_count": len(result_students), 
                "student_subject_count": len(result_student_subjects),
                "subject_count": len(result_subjects), 
                "tenant_id": tenant_id, 
                "mode": mode
            }
        )

        return {"students": result_students, "subjects": result_subjects, "student_subjects": result_student_subjects}

    def reset(self) -> None:
        self._student_scores.clear()
        self._student_subject_scores.clear()
        self._student_class.clear()
        self._subject_scores.clear()
        self._student_attendance.clear()
        self.last_processed_timestamp = None