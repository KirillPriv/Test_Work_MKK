"""add outbox publish tracking

Revision ID: 0004_outbox_tracking
Revises: 0003_create_outbox
Create Date: 2026-04-22
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_outbox_tracking"
down_revision = "0003_create_outbox"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("outbox", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("outbox", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("outbox", sa.Column("last_error", sa.Text(), nullable=True))
    op.create_index("ix_outbox_status_created_at", "outbox", ["status", "created_at"])
    op.alter_column("outbox", "attempts", server_default=None)


def downgrade() -> None:
    op.drop_index("ix_outbox_status_created_at", table_name="outbox")
    op.drop_column("outbox", "last_error")
    op.drop_column("outbox", "published_at")
    op.drop_column("outbox", "attempts")
