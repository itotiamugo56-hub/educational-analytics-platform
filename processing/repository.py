from __future__ import annotations
from typing import Iterable
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.dialects.postgresql import insert

from ingestion.db import Session
from processing.schemas import ProcessedAggregate
from sqlalchemy import Table, Column, String, Float, MetaData

metadata = MetaData()

# Table definition (can also reflect from Alembic)
aggregates_table = Table(
    "aggregates",
    metadata,
    Column("student_id", String, primary_key=True),
    Column("subject_id", String, primary_key=True),
    Column("mean", Float, nullable=False),
    Column("variance", Float, nullable=False),
)


class AggregateRepository:
    """
    Repository for persisting processed aggregates to PostgreSQL.
    Fully transactional and batch-aware.
    """

    def __init__(self, session_factory: sessionmaker | None = None) -> None:
        self._session_factory = session_factory or Session

    def persist_batch(self, aggregates: Iterable[ProcessedAggregate]) -> int:
        """
        Persist a batch of aggregates to the database.
        Returns number of rows inserted.
        Fully transactional: rolls back on any error.
        """
        # Convert to list to check if empty
        agg_list = list(aggregates)
        if not agg_list:
            return 0  # Nothing to persist
        
        session = self._session_factory()
        try:
            stmt = insert(aggregates_table).values(
                [
                    {
                        "student_id": agg.student_id,
                        "subject_id": agg.subject_id,
                        "mean": agg.mean,
                        "variance": agg.variance,
                    }
                    for agg in agg_list
                ]
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=["student_id", "subject_id"],
                set_={
                    "mean": stmt.excluded.mean,
                    "variance": stmt.excluded.variance,
                },
            )
            result = session.execute(stmt)
            session.commit()
            return result.rowcount
        except SQLAlchemyError as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def fetch_all(self) -> list[ProcessedAggregate]:
        """
        Retrieve all aggregates from DB.
        """
        session = self._session_factory()
        try:
            stmt = select(aggregates_table)
            result = session.execute(stmt)
            rows = result.fetchall()
            return [
                ProcessedAggregate(
                    student_id=row.student_id,
                    subject_id=row.subject_id,
                    mean=row.mean,
                    variance=row.variance,
                )
                for row in rows
            ]
        finally:
            session.close()