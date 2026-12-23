"""phase4d_temporal_reasoning

Revision ID: f6a4b5c7d8e9
Revises: e5f3a4b6c7d8
Create Date: 2026-12-23 20:20:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f6a4b5c7d8e9"
down_revision: str | None = "e5f3a4b6c7d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "temporal_analysis_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("agent_version", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=64), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("temporal_observations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('COMPLETED','PARTIAL','FAILED')",
            name=op.f("ck_temporal_analysis_runs_valid_temporal_status"),
        ),
        sa.ForeignKeyConstraint(
            ["investigation_case_id"],
            ["investigation_cases.id"],
            name=op.f("fk_temporal_analysis_runs_investigation_case_id_investigation_cases"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_temporal_analysis_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_temporal_run_case"),
    )
    for col in ("cache_key", "investigation_case_id", "status"):
        op.create_index(op.f(f"ix_temporal_analysis_runs_{col}"), "temporal_analysis_runs", [col], unique=False)

    op.create_table(
        "temporal_events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("temporal_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("event_key", sa.String(length=64), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("raw_date", sa.String(length=128), nullable=True),
        sa.Column("normalized_date", sa.String(length=32), nullable=True),
        sa.Column("earliest_date", sa.String(length=32), nullable=True),
        sa.Column("latest_date", sa.String(length=32), nullable=True),
        sa.Column("date_precision", sa.String(length=24), nullable=False),
        sa.Column("date_semantic_role", sa.String(length=48), nullable=False),
        sa.Column("source_document_id", sa.String(length=64), nullable=False),
        sa.Column("source_document_version_id", sa.String(length=64), nullable=True),
        sa.Column("source_intelligence_run_id", sa.String(length=64), nullable=True),
        sa.Column("source_field_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=False),
        sa.Column("ocr_word_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("related_person_names", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("related_parcel_refs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("party_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.Column("evidence_strength", sa.String(length=24), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("inference_status", sa.String(length=32), nullable=False),
        sa.Column("uncertainty_reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("document_issue_date", sa.String(length=32), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["temporal_run_id", "investigation_case_id"],
            ["temporal_analysis_runs.id", "temporal_analysis_runs.investigation_case_id"],
            name="fk_temporal_event_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_temporal_events")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_temporal_event_case"),
        sa.UniqueConstraint("temporal_run_id", "fingerprint", name="uq_temporal_event_run_fingerprint"),
    )
    for col in (
        "date_precision",
        "event_key",
        "event_type",
        "fingerprint",
        "investigation_case_id",
        "normalized_date",
        "review_status",
        "source_document_id",
        "temporal_run_id",
    ):
        op.create_index(op.f(f"ix_temporal_events_{col}"), "temporal_events", [col], unique=False)

    op.create_table(
        "temporal_relationships",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("temporal_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("relationship_key", sa.String(length=64), nullable=False),
        sa.Column("source_event_key", sa.String(length=64), nullable=False),
        sa.Column("target_event_key", sa.String(length=64), nullable=False),
        sa.Column("relationship_type", sa.String(length=32), nullable=False),
        sa.Column("duration_days_min", sa.Integer(), nullable=True),
        sa.Column("duration_days_max", sa.Integer(), nullable=True),
        sa.Column("is_definite", sa.Boolean(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["temporal_run_id", "investigation_case_id"],
            ["temporal_analysis_runs.id", "temporal_analysis_runs.investigation_case_id"],
            name="fk_temporal_rel_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_temporal_relationships")),
    )
    for col in ("investigation_case_id", "relationship_type", "source_event_key", "target_event_key", "temporal_run_id"):
        op.create_index(op.f(f"ix_temporal_relationships_{col}"), "temporal_relationships", [col], unique=False)

    op.create_table(
        "temporal_reconciliations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("temporal_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("finding_id", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=16), nullable=False),
        sa.Column("reconciliation_state", sa.String(length=48), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("supporting_event_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("original_severity", sa.String(length=16), nullable=False),
        sa.Column("recommended_priority", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["temporal_run_id", "investigation_case_id"],
            ["temporal_analysis_runs.id", "temporal_analysis_runs.investigation_case_id"],
            name="fk_temporal_recon_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_temporal_reconciliations")),
    )
    for col in ("finding_id", "investigation_case_id", "reconciliation_state", "rule_id", "temporal_run_id"):
        op.create_index(op.f(f"ix_temporal_reconciliations_{col}"), "temporal_reconciliations", [col], unique=False)

    op.create_table(
        "temporal_event_reviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('CONFIRM_EVENT','FLAG_DATE_AMBIGUOUS','MARK_DATE_ERROR','REOPEN')",
            name=op.f("ck_temporal_event_reviews_valid_temporal_event_review_action"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id", "investigation_case_id"],
            ["temporal_events.id", "temporal_events.investigation_case_id"],
            name="fk_temporal_event_review_event_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_temporal_event_reviews")),
    )
    for col in ("event_id", "investigation_case_id"):
        op.create_index(op.f(f"ix_temporal_event_reviews_{col}"), "temporal_event_reviews", [col], unique=False)


def downgrade() -> None:
    op.drop_table("temporal_event_reviews")
    op.drop_table("temporal_reconciliations")
    op.drop_table("temporal_relationships")
    op.drop_table("temporal_events")
    op.drop_table("temporal_analysis_runs")
