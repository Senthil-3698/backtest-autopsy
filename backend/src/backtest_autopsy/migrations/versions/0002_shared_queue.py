"""shared job queue columns and rate-limit counters

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("analyses") as b:
        b.add_column(sa.Column("worker_id", sa.String(length=64), nullable=True))
        b.add_column(sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.create_index("ix_analyses_status_created", "analyses", ["status", "created_at"])
    op.create_table(
        "rate_hits",
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("window", sa.Integer(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key", "window"),
    )


def downgrade() -> None:
    op.drop_table("rate_hits")
    op.drop_index("ix_analyses_status_created", table_name="analyses")
    with op.batch_alter_table("analyses") as b:
        b.drop_column("attempts")
        b.drop_column("heartbeat_at")
        b.drop_column("worker_id")
