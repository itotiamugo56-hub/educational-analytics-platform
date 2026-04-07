"""001_create_raw_ingestion

Revision ID: d45ff842aa96
Revises: 
Create Date: 2026-03-23 21:02:44.747273

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd45ff842aa96'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "raw_ingestion",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("tenant_id", sa.String),
        sa.Column("student_id", sa.String),
        sa.Column("subject_id", sa.String),
        sa.Column("exam_id", sa.String),
        sa.Column("score", sa.Float),
        sa.Column("attendance_count", sa.Integer),
        sa.Column("timestamp", sa.Integer),
        sa.Column("hash", sa.String, unique=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("raw_ingestion")