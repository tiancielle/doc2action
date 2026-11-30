"""Table actions : échéances extraites par le workflow n8n doc2action (logique LifeOS)."""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = 'add_actions_table'
down_revision = 'add_started_at_to_processing_jobs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'actions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('resource_id', sa.Integer(), sa.ForeignKey('resources.id', ondelete='CASCADE'), nullable=False),
        sa.Column('module_id', sa.Integer(), sa.ForeignKey('modules.id'), nullable=True),
        sa.Column('cle', sa.String(length=32), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False),
        sa.Column('titre', sa.String(length=255), nullable=False),
        sa.Column('echeance', sa.DateTime(), nullable=True),
        sa.Column('heure_connue', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('priorite', sa.String(length=20), nullable=False, server_default='sans_date'),
        sa.Column('citation', sa.Text(), nullable=True),
        sa.Column('citation_verifiee', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('confiance', sa.Float(), nullable=True),
        sa.Column('flags', sa.String(length=255), nullable=True),
        sa.Column('statut', sa.String(length=20), nullable=False, server_default='a_verifier'),
        sa.Column('fait', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint('resource_id', 'cle', name='uq_actions_resource_cle'),
    )
    op.create_index('ix_actions_id', 'actions', ['id'])
    op.create_index('ix_actions_resource_id', 'actions', ['resource_id'])


def downgrade() -> None:
    op.drop_index('ix_actions_resource_id', table_name='actions')
    op.drop_index('ix_actions_id', table_name='actions')
    op.drop_table('actions')
