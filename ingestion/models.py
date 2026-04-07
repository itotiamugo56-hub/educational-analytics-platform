from dataclasses import dataclass
from uuid import uuid4


@dataclass
class RawIngestionRecord:
    id: str
    tenant_id: str
    student_id: str
    subject_id: str
    exam_id: str
    score: float
    attendance_count: int
    timestamp: int
    hash: str

    @staticmethod
    def create(**kwargs) -> "RawIngestionRecord":
        return RawIngestionRecord(id=str(uuid4()), **kwargs)