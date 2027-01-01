"""phase6a4_experiments

Revision ID: f2a0b3c4d5e6
Revises: e1f9a2b3c4d5
Create Date: 2026-12-31
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "f2a0b3c4d5e6"
down_revision = "e1f9a2b3c4d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "experiment_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("experiment_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("cache_policy", sa.String(length=24), nullable=False),
        sa.Column("reference_release", sa.String(length=64), nullable=True),
        sa.Column("is_controlled_fixture", sa.Boolean(), nullable=False),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("progress", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("completed_methods", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING','RUNNING','COMPLETED','CANCELLED','FAILED','PARTIAL')",
            name="valid_experiment_run_status",
        ),
    )
    op.create_index("ix_experiment_runs_experiment_code", "experiment_runs", ["experiment_code"], unique=True)
    op.create_index("ix_experiment_runs_status", "experiment_runs", ["status"], unique=False)

    op.create_table(
        "experiment_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("method_id", sa.String(length=16), nullable=False),
        sa.Column("method_name", sa.String(length=128), nullable=False),
        sa.Column("is_ablation", sa.Boolean(), nullable=False),
        sa.Column("removed_component", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("input_documents", sa.Integer(), nullable=False),
        sa.Column("processed_documents", sa.Integer(), nullable=False),
        sa.Column("failed_documents", sa.Integer(), nullable=False),
        sa.Column("cases_covered", sa.Integer(), nullable=False),
        sa.Column("input_coverage_ratio", sa.Float(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("reference_metrics_status", sa.String(length=40), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["experiment_runs.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_experiment_results_run_id", "experiment_results", ["run_id"], unique=False)
    op.create_index("ix_experiment_results_method_id", "experiment_results", ["method_id"], unique=False)
    op.create_index("ix_experiment_results_is_ablation", "experiment_results", ["is_ablation"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_experiment_results_is_ablation", table_name="experiment_results")
    op.drop_index("ix_experiment_results_method_id", table_name="experiment_results")
    op.drop_index("ix_experiment_results_run_id", table_name="experiment_results")
    op.drop_table("experiment_results")
    op.drop_index("ix_experiment_runs_status", table_name="experiment_runs")
    op.drop_index("ix_experiment_runs_experiment_code", table_name="experiment_runs")
    op.drop_table("experiment_runs")
