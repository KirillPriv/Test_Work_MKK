"""add payment idempotency and webhook fields

Revision ID: 0002_payment_details
Revises: 0001_create_payments
Create Date: 2026-04-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_payment_details"
down_revision = "0001_create_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False))
    op.add_column("payments", sa.Column("idempotency_key", sa.String(length=255), nullable=False))
    op.add_column("payments", sa.Column("webhook_url", sa.Text(), nullable=False))
    op.add_column("payments", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_payments_idempotency_key", "payments", ["idempotency_key"])
    op.create_index("ix_payments_status", "payments", ["status"])


def downgrade() -> None:
    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_constraint("uq_payments_idempotency_key", "payments", type_="unique")
    op.drop_column("payments", "processed_at")
    op.drop_column("payments", "webhook_url")
    op.drop_column("payments", "idempotency_key")
    op.drop_column("payments", "metadata")
