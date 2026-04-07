"""005_add_teacher_id_to_aggregates

Revision ID: 005_add_teacher_id_to_aggregates
Revises: 369292b4b476
Create Date: 2026-03-26 19:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '005_add_teacher_id_to_aggregates'
down_revision: Union[str, Sequence[str], None] = '369292b4b476'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add teacher_id column to aggregates table."""
    # Add teacher_id column as nullable first
    op.add_column('aggregates', sa.Column('teacher_id', sa.String, nullable=True))
    
    # Create index on teacher_id for better query performance
    op.create_index('idx_aggregates_teacher_id', 'aggregates', ['teacher_id'])
    
    # Optional: Add foreign key if you have a teachers table
    # op.create_foreign_key(
    #     'fk_aggregates_teacher_id',
    #     'aggregates', 'teachers',
    #     ['teacher_id'], ['id'],
    #     ondelete='SET NULL'
    # )


def downgrade() -> None:
    """Remove teacher_id column from aggregates table."""
    # Drop index first
    op.drop_index('idx_aggregates_teacher_id', table_name='aggregates')
    
    # Drop foreign key if you created one
    # op.drop_constraint('fk_aggregates_teacher_id', 'aggregates', type_='foreignkey')
    
    # Drop column
    op.drop_column('aggregates', 'teacher_id')