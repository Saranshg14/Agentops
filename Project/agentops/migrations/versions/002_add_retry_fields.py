"""Add retry and idempotency fields to tasks table

Revision ID: 002
Revises: 001
Create Date: 2024-05-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.add_column('tasks', sa.Column('max_retries', sa.Integer(), nullable=False, server_default='3'))
    op.add_column('tasks', sa.Column('idempotency_key', sa.String(100), nullable=True))
    op.create_index(op.f('ix_tasks_idempotency_key'), 'tasks', ['idempotency_key'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_tasks_idempotency_key'), table_name='tasks')
    op.drop_column('tasks', 'idempotency_key')
    op.drop_column('tasks', 'max_retries')
