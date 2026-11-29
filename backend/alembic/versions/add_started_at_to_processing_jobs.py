from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers
revision = 'add_started_at_to_processing_jobs'
down_revision = 'initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add started_at column to processing_jobs
    op.add_column('processing_jobs', sa.Column('started_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    # Remove started_at column
    op.drop_column('processing_jobs', 'started_at')
