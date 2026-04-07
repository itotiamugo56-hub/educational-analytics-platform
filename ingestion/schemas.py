import re
from dataclasses import dataclass
from typing import List


TENANT_RE = re.compile(r"^t_[0-9]+$")
# Make student_id accept any alphanumeric with underscores (more flexible)
STUDENT_RE = re.compile(r"^[a-zA-Z0-9_]+$")
# Make subject_id accept any alphanumeric with underscores
SUBJECT_RE = re.compile(r"^[a-zA-Z0-9_]+$")
# Make exam_id accept any alphanumeric with underscores
EXAM_RE = re.compile(r"^[a-zA-Z0-9_]+$")


class ValidationError(Exception):
    """Raised when schema validation fails."""


@dataclass(frozen=True)
class IngestionPayload:
    tenant_id: str
    student_id: str
    subject_id: str
    exam_id: str
    score: float
    class_id: str
    attendance_count: int
    timestamp: int
    metadata_version: int = 1

    def validate(self) -> None:
        if not TENANT_RE.match(self.tenant_id):
            raise ValidationError("INVALID_TENANT_ID")

        if not STUDENT_RE.match(self.student_id):
            raise ValidationError("INVALID_STUDENT_ID")

        if not SUBJECT_RE.match(self.subject_id):
            raise ValidationError("INVALID_SUBJECT_ID")

        if not EXAM_RE.match(self.exam_id):
            raise ValidationError("INVALID_EXAM_ID")

        if not (0 <= self.score <= 100):
            raise ValidationError("INVALID_SCORE_RANGE")

        if not (0 <= self.attendance_count <= 365):
            raise ValidationError("INVALID_ATTENDANCE_RANGE")

        if self.timestamp <= 0:
            raise ValidationError("INVALID_TIMESTAMP")


@dataclass(frozen=True)
class BatchIngestionPayload:
    records: List[IngestionPayload]

    def validate(self, max_size: int) -> None:
        if not (1 <= len(self.records) <= max_size):
            raise ValidationError("INVALID_BATCH_SIZE")

        for record in self.records:
            record.validate()