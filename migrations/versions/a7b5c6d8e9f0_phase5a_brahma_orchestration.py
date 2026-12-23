"""phase5a_brahma_orchestration

Revision ID: a7b5c6d8e9f0
Revises: f6a4b5c7d8e9
Create Date: 2026-12-23 22:45:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a7b5c6d8e9f0"
down_revision: str | None = "f6a4b5c7d8e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "orchestration_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("workflow_version", sa.String(length=64), nullable=False),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("case_revision", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("owner_token", sa.String(length=64), nullable=True),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("current_node", sa.String(length=64), nullable=True),
        sa.Column("resume_from_stage", sa.String(length=64), nullable=True),
        sa.Column("pause_requested", sa.Boolean(), nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("blocked_reason", sa.Text(), nullable=True),
        sa.Column("input_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("state_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("result_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("stage_timings_ms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("errors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("aws_cost_usd", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "execution_mode IN ('standard','hybrid_local_ai','incremental','research_benchmark')",
            name=op.f("ck_orchestration_runs_valid_orch_mode"),
        ),
        sa.CheckConstraint(
            "status IN ('QUEUED','RUNNING','PAUSED','WAITING_FOR_REVIEW','PARTIAL','COMPLETED','FAILED','CANCELLED','STALE','BLOCKED')",
            name=op.f("ck_orchestration_runs_valid_orch_status"),
        ),
        sa.ForeignKeyConstraint(
            ["investigation_case_id"],
            ["investigation_cases.id"],
            name=op.f("fk_orchestration_runs_investigation_case_id_investigation_cases"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orchestration_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_orch_run_case"),
        sa.UniqueConstraint("idempotency_key", name="uq_orch_run_idempotency"),
    )
    for col in ("idempotency_key", "investigation_case_id", "status"):
        op.create_index(op.f(f"ix_orchestration_runs_{col}"), "orchestration_runs", [col], unique=False)

    op.create_table(
        "orchestration_stage_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("orchestration_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("stage_name", sa.String(length=64), nullable=False),
        sa.Column("agent_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("execution_method", sa.String(length=64), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=True),
        sa.Column("cache_decision", sa.String(length=16), nullable=False),
        sa.Column("cache_reuse_reason", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("input_count", sa.Integer(), nullable=False),
        sa.Column("output_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("output_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('PENDING','RUNNING','COMPLETED','REUSED','SKIPPED','FAILED','CANCELLED','INVALIDATED')",
            name=op.f("ck_orchestration_stage_runs_valid_orch_stage_status"),
        ),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id", "investigation_case_id"],
            ["orchestration_runs.id", "orchestration_runs.investigation_case_id"],
            name="fk_orch_stage_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orchestration_stage_runs")),
        sa.UniqueConstraint("orchestration_run_id", "stage_name", name="uq_orch_stage_run_name"),
    )
    for col in ("fingerprint", "investigation_case_id", "orchestration_run_id", "stage_name", "status"):
        op.create_index(op.f(f"ix_orchestration_stage_runs_{col}"), "orchestration_stage_runs", [col], unique=False)

    op.create_table(
        "orchestration_checkpoints",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("orchestration_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("seq_no", sa.Integer(), nullable=False),
        sa.Column("stage_name", sa.String(length=64), nullable=False),
        sa.Column("stage_status", sa.String(length=24), nullable=False),
        sa.Column("state_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id", "investigation_case_id"],
            ["orchestration_runs.id", "orchestration_runs.investigation_case_id"],
            name="fk_orch_ckpt_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orchestration_checkpoints")),
    )
    for col in ("investigation_case_id", "orchestration_run_id"):
        op.create_index(op.f(f"ix_orchestration_checkpoints_{col}"), "orchestration_checkpoints", [col], unique=False)

    op.create_table(
        "orchestration_events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("orchestration_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("stage_name", sa.String(length=64), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id", "investigation_case_id"],
            ["orchestration_runs.id", "orchestration_runs.investigation_case_id"],
            name="fk_orch_event_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orchestration_events")),
    )
    for col in ("event_type", "investigation_case_id", "orchestration_run_id"):
        op.create_index(op.f(f"ix_orchestration_events_{col}"), "orchestration_events", [col], unique=False)


def downgrade() -> None:
    op.drop_table("orchestration_events")
    op.drop_table("orchestration_checkpoints")
    op.drop_table("orchestration_stage_runs")
    op.drop_table("orchestration_runs")
