"""Couche actions (logique LifeOS) : sources personnelles, actions, état « fait » par utilisateur."""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = 'add_actions_table'
down_revision = 'add_started_at_to_processing_jobs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'personal_sources',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('titre', sa.String(length=255), nullable=False),
        sa.Column('canal', sa.String(length=20), nullable=False, server_default='autre'),
        sa.Column('original_filename', sa.String(length=255), nullable=True),
        sa.Column('texte', sa.Text(), nullable=False),
        sa.Column('statut', sa.String(length=20), nullable=False, server_default='en_attente'),
        sa.Column('erreur', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_personal_sources_id', 'personal_sources', ['id'])
    op.create_index('ix_personal_sources_owner_id', 'personal_sources', ['owner_id'])

    op.create_table(
        'actions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('resource_id', sa.Integer(), sa.ForeignKey('resources.id', ondelete='CASCADE'), nullable=True),
        sa.Column('source_id', sa.Integer(), sa.ForeignKey('personal_sources.id', ondelete='CASCADE'), nullable=True),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('module_id', sa.Integer(), sa.ForeignKey('modules.id'), nullable=True),
        sa.Column('cle', sa.String(length=32), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False),
        sa.Column('titre', sa.String(length=255), nullable=False),
        sa.Column('echeance', sa.DateTime(), nullable=True),
        sa.Column('heure_connue', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('effort_min', sa.Integer(), nullable=True),
        sa.Column('priorite', sa.String(length=20), nullable=False, server_default='sans_date'),
        sa.Column('citation', sa.Text(), nullable=True),
        sa.Column('citation_verifiee', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('confiance', sa.Float(), nullable=True),
        sa.Column('flags', sa.String(length=255), nullable=True),
        sa.Column('statut', sa.String(length=20), nullable=False, server_default='a_verifier'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint('resource_id', 'cle', name='uq_actions_resource_cle'),
        sa.UniqueConstraint('source_id', 'cle', name='uq_actions_source_cle'),
    )
    op.create_index('ix_actions_id', 'actions', ['id'])
    op.create_index('ix_actions_resource_id', 'actions', ['resource_id'])
    op.create_index('ix_actions_source_id', 'actions', ['source_id'])
    op.create_index('ix_actions_owner_id', 'actions', ['owner_id'])

    op.create_table(
        'action_states',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('action_id', sa.Integer(), sa.ForeignKey('actions.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('fait', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table('action_states')
    for name in ('ix_actions_owner_id', 'ix_actions_source_id', 'ix_actions_resource_id', 'ix_actions_id'):
        op.drop_index(name, table_name='actions')
    op.drop_table('actions')
    op.drop_index('ix_personal_sources_owner_id', table_name='personal_sources')
    op.drop_index('ix_personal_sources_id', table_name='personal_sources')
    op.drop_table('personal_sources')
