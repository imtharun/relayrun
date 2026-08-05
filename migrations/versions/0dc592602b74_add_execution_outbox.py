"""add execution outbox

Revision ID: 0dc592602b74
Revises: d5970d817d65
Create Date: 2026-08-05 14:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0dc592602b74"
down_revision: str | Sequence[str] | None = "d5970d817d65"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "execution_dispatches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("execution_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["execution_id"], ["workflow_executions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_id"),
    )
    op.create_index(
        op.f("ix_execution_dispatches_created_at"),
        "execution_dispatches",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_execution_dispatches_status"),
        "execution_dispatches",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_execution_dispatches_status"), table_name="execution_dispatches"
    )
    op.drop_index(
        op.f("ix_execution_dispatches_created_at"), table_name="execution_dispatches"
    )
    op.drop_table("execution_dispatches")
