"""Existing tables: reasoning_memories and evidence_chunks

These existed before Alembic (created by db.create_tables). On a database
that already has them, run `alembic stamp 0001` once instead of upgrading.

Revision ID: 0001
Revises: 
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('evidence_chunks',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('collection', sa.String(length=100), nullable=False),
    sa.Column('source', sa.String(length=500), nullable=False),
    sa.Column('source_type', sa.String(length=20), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=False),
    sa.Column('chunk_index', sa.Integer(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('content_hash', sa.String(length=64), nullable=False),
    sa.Column('embedding', postgresql.ARRAY(sa.REAL()), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('collection', 'content_hash', name='uq_evidence_chunks_collection_hash')
    )
    op.create_index(op.f('ix_evidence_chunks_collection'), 'evidence_chunks', ['collection'], unique=False)
    op.create_index(op.f('ix_evidence_chunks_source'), 'evidence_chunks', ['source'], unique=False)
    op.create_table('reasoning_memories',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=100), nullable=False),
    sa.Column('memory_type', sa.String(length=50), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('confidence', sa.Float(), nullable=False),
    sa.Column('source_debate_id', sa.String(length=100), nullable=False),
    sa.Column('source_debate_count', sa.Integer(), nullable=False),
    sa.Column('topics', sa.Text(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_reasoning_memories_memory_type'), 'reasoning_memories', ['memory_type'], unique=False)
    op.create_index(op.f('ix_reasoning_memories_status'), 'reasoning_memories', ['status'], unique=False)
    op.create_index(op.f('ix_reasoning_memories_user_id'), 'reasoning_memories', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_reasoning_memories_user_id'), table_name='reasoning_memories')
    op.drop_index(op.f('ix_reasoning_memories_status'), table_name='reasoning_memories')
    op.drop_index(op.f('ix_reasoning_memories_memory_type'), table_name='reasoning_memories')
    op.drop_table('reasoning_memories')
    op.drop_index(op.f('ix_evidence_chunks_source'), table_name='evidence_chunks')
    op.drop_index(op.f('ix_evidence_chunks_collection'), table_name='evidence_chunks')
    op.drop_table('evidence_chunks')
