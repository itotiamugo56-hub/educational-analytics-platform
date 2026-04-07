"""003_add_class_id_to_raw_ingestion

Revision ID: 96a51e6a5b5f
Revises: 37968490f65c
Create Date: 2026-03-25 17:42:45.250516

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '96a51e6a5b5f'
down_revision: Union[str, Sequence[str], None] = '37968490f65c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('raw_ingestion', sa.Column('class_id', sa.String, nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('raw_ingestion', 'class_id')