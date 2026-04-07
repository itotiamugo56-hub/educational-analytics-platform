"""004_add_class_id_to_aggregates

Revision ID: 369292b4b476
Revises: 96a51e6a5b5f
Create Date: 2026-03-25 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '369292b4b476'
down_revision: Union[str, Sequence[str], None] = '96a51e6a5b5f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add class_id column to aggregates table."""
    op.add_column('aggregates', sa.Column('class_id', sa.String, nullable=True))


def downgrade() -> None:
    """Remove class_id column from aggregates table."""
    op.drop_column('aggregates', 'class_id')