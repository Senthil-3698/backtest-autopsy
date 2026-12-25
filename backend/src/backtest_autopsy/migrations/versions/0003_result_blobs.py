"""shared result copies for reused sample runs

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "result_blobs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("analyses") as b:
        b.add_column(sa.Column("result_blob_id", sa.String(length=64), nullable=True))
        b.create_foreign_key("fk_analyses_result_blob_id", "result_blobs", ["result_blob_id"], ["id"])
        b.create_index("ix_analyses_result_blob_id", ["result_blob_id"])


def downgrade() -> None:
    with op.batch_alter_table("analyses") as b:
        b.drop_index("ix_analyses_result_blob_id")
        b.drop_constraint("fk_analyses_result_blob_id", type_="foreignkey")
        b.drop_column("result_blob_id")
    op.drop_table("result_blobs")
