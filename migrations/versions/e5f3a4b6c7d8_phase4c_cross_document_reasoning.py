"""phase4c_cross_document_reasoning

Revision ID: e5f3a4b6c7d8
Revises: d4e2f3a5b6c7
Create Date: 2026-12-23 20:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e5f3a4b6c7d8"
down_revision: str | None = "d4e2f3a5b6c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reasoning_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("agent_version", sa.String(length=64), nullable=False),
        sa.Column("rule_registry_version", sa.String(length=64), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("comparisons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('COMPLETED','PARTIAL','FAILED')", name=op.f("ck_reasoning_runs_valid_reasoning_status")),
        sa.ForeignKeyConstraint(["investigation_case_id"], ["investigation_cases.id"], name=op.f("fk_reasoning_runs_investigation_case_id_investigation_cases"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reasoning_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_reasoning_run_case"),
    )
    for col in ("cache_key", "investigation_case_id", "status"):
        op.create_index(op.f(f"ix_reasoning_runs_{col}"), "reasoning_runs", [col], unique=False)

    op.create_table(
        "discrepancy_findings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("reasoning_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=16), nullable=False),
        sa.Column("rule_version", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("evidence_strength", sa.String(length=24), nullable=False),
        sa.Column("identity_certainty", sa.String(length=24), nullable=False),
        sa.Column("source_document_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_document_version_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("field_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("original_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("normalized_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("units", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_page_numbers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ocr_word_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("comparison_calculation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("eligibility_status", sa.String(length=32), nullable=False),
        sa.Column("eligibility_reason", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("alternative_explanations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_information", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("recommended_verification_action", sa.Text(), nullable=False),
        sa.Column("explanation_structured", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("severity IN ('HIGH','MEDIUM','LOW','INFORMATIONAL')", name=op.f("ck_discrepancy_findings_valid_discrepancy_severity")),
        sa.ForeignKeyConstraint(["reasoning_run_id", "investigation_case_id"], ["reasoning_runs.id", "reasoning_runs.investigation_case_id"], name="fk_discrepancy_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discrepancy_findings")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_discrepancy_finding_case"),
        sa.UniqueConstraint("reasoning_run_id", "fingerprint", name="uq_finding_run_fingerprint"),
    )
    for col in ("category", "classification", "fingerprint", "investigation_case_id", "reasoning_run_id", "review_status", "rule_id", "severity"):
        op.create_index(op.f(f"ix_discrepancy_findings_{col}"), "discrepancy_findings", [col], unique=False)

    op.create_table(
        "finding_review_history",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("finding_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("action IN ('CONFIRM_OBSERVATION','DISMISS','FLAG_UNCERTAIN','REQUEST_EVIDENCE','MARK_EXTRACTION_ERROR','REOPEN')", name=op.f("ck_finding_review_history_valid_finding_review_action")),
        sa.ForeignKeyConstraint(["finding_id", "investigation_case_id"], ["discrepancy_findings.id", "discrepancy_findings.investigation_case_id"], name="fk_finding_review_finding_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finding_review_history")),
    )
    for col in ("finding_id", "investigation_case_id"):
        op.create_index(op.f(f"ix_finding_review_history_{col}"), "finding_review_history", [col], unique=False)


def downgrade() -> None:
    for col in ("investigation_case_id", "finding_id"):
        op.drop_index(op.f(f"ix_finding_review_history_{col}"), table_name="finding_review_history")
    op.drop_table("finding_review_history")
    for col in ("severity", "rule_id", "review_status", "reasoning_run_id", "investigation_case_id", "fingerprint", "classification", "category"):
        op.drop_index(op.f(f"ix_discrepancy_findings_{col}"), table_name="discrepancy_findings")
    op.drop_table("discrepancy_findings")
    for col in ("status", "investigation_case_id", "cache_key"):
        op.drop_index(op.f(f"ix_reasoning_runs_{col}"), table_name="reasoning_runs")
    op.drop_table("reasoning_runs")
