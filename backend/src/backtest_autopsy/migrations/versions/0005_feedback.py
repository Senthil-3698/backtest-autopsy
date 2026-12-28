"""report feedback, kept apart from the audit it was sent from

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("day", sa.String(length=10), nullable=False),
        sa.Column("useful", sa.Boolean(), nullable=False),
        sa.Column("message", sa.String(length=1000), nullable=True),
        sa.Column("workflow", sa.String(length=32), nullable=False),
        sa.Column("sample", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_feedback_day", "feedback", ["day"])
    op.add_column("analyses", sa.Column("feedback_sent", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("analyses", "feedback_sent")
    op.drop_index("ix_feedback_day", table_name="feedback")
    op.drop_table("feedback")
