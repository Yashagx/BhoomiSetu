"""phase6a3_evaluation_engine

Revision ID: e1f9a2b3c4d5
Revises: d0e8f9a1b2c3
Create Date: 2026-12-31 12:25:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e1f9a2b3c4d5"
down_revision: str | None = "d0e8f9a1b2c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("run_kind", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("ground_truth_version", sa.String(length=64), nullable=True),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("run_kind IN ('CONTROLLED_DIAGNOSTIC','REAL_GROUND_TRUTH')", name=op.f("ck_evaluation_runs_valid_eval_run_kind")),
        sa.CheckConstraint("status IN ('COMPLETED','AWAITING_REFERENCE_DATA','FAILED')", name=op.f("ck_evaluation_runs_valid_eval_run_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluation_runs")),
    )
    for col in ("ground_truth_version", "run_kind", "status"):
        op.create_index(op.f(f"ix_evaluation_runs_{col}"), "evaluation_runs", [col], unique=False)


def downgrade() -> None:
    op.drop_table("evaluation_runs")
