from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Float, Integer, Index
import uuid


class Base(DeclarativeBase):
    pass


class RawIngestion(Base):
    __tablename__ = "raw_ingestion"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )

    tenant_id: Mapped[str] = mapped_column(String, index=True)
    student_id: Mapped[str] = mapped_column(String, index=True)
    class_id: Mapped[str] = mapped_column(String, nullable=True, index=True)  # ADD THIS LINE
    subject_id: Mapped[str] = mapped_column(String, index=True)
    exam_id: Mapped[str] = mapped_column(String, index=True)

    score: Mapped[float] = mapped_column(Float)
    attendance_count: Mapped[int] = mapped_column(Integer)
    timestamp: Mapped[int] = mapped_column(Integer, index=True)

    hash: Mapped[str] = mapped_column(String, unique=True, index=True)

    __table_args__ = (
        Index("idx_tenant_student", "tenant_id", "student_id"),
        Index("idx_tenant_subject", "tenant_id", "subject_id"),
        Index("idx_tenant_class", "tenant_id", "class_id"),
    )