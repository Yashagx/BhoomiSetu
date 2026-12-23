"""phase5b_verification_critic

Revision ID: b8c6d7e9f0a1
Revises: a7b5c6d8e9f0
Create Date: 2026-12-23 22:58:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b8c6d7e9f0a1"
down_revision: str | None = "a7b5c6d8e9f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "verification_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("agent_version", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('COMPLETED','PARTIAL','FAILED')", name=op.f("ck_verification_runs_valid_verification_status")),
        sa.ForeignKeyConstraint(["investigation_case_id"], ["investigation_cases.id"], name=op.f("fk_verification_runs_investigation_case_id_investigation_cases"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_verification_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_verification_run_case"),
    )
    for col in ("cache_key", "investigation_case_id", "status"):
        op.create_index(op.f(f"ix_verification_runs_{col}"), "verification_runs", [col], unique=False)

    op.create_table(
        "finding_verifications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("verification_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("finding_id", sa.String(length=64), nullable=False),
        sa.Column("finding_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("finding_revision", sa.Integer(), nullable=False),
        sa.Column("rule_id", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("original_severity", sa.String(length=16), nullable=False),
        sa.Column("verdict", sa.String(length=40), nullable=False),
        sa.Column("disposition", sa.String(length=40), nullable=False),
        sa.Column("evidence_strength", sa.String(length=24), nullable=False),
        sa.Column("source_document_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_document_version_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("field_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("original_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reconstructed_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("recalculated_measurements", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("supporting_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("counter_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("independent_source_count", sa.Integer(), nullable=False),
        sa.Column("total_source_refs", sa.Integer(), nullable=False),
        sa.Column("checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("failed_checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("alternative_explanations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("suggested_correction", sa.Text(), nullable=True),
        sa.Column("correction_attempts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["verification_run_id", "investigation_case_id"], ["verification_runs.id", "verification_runs.investigation_case_id"], name="fk_finding_verif_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finding_verifications")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_finding_verif_case"),
        sa.UniqueConstraint("verification_run_id", "finding_id", name="uq_finding_verif_run_finding"),
    )
    for col in ("disposition", "finding_fingerprint", "finding_id", "investigation_case_id", "review_status", "rule_id", "verdict", "verification_run_id"):
        op.create_index(op.f(f"ix_finding_verifications_{col}"), "finding_verifications", [col], unique=False)

    op.create_table(
        "verification_review_history",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("finding_verification_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('ACKNOWLEDGE','ACCEPT_QUALIFICATION','DISAGREE_CRITIC','REQUEST_EVIDENCE','MARK_EXTRACTION_ISSUE','SEND_RE_EVALUATION','REOPEN')",
            name=op.f("ck_verification_review_history_valid_verif_review_action"),
        ),
        sa.ForeignKeyConstraint(["finding_verification_id", "investigation_case_id"], ["finding_verifications.id", "finding_verifications.investigation_case_id"], name="fk_verif_review_verif_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_verification_review_history")),
    )
    for col in ("finding_verification_id", "investigation_case_id"):
        op.create_index(op.f(f"ix_verification_review_history_{col}"), "verification_review_history", [col], unique=False)


def downgrade() -> None:
    op.drop_table("verification_review_history")
    op.drop_table("finding_verifications")
    op.drop_table("verification_runs")
