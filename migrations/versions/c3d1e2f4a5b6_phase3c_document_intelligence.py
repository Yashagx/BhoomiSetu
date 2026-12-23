"""phase3c_document_intelligence

Revision ID: c3d1e2f4a5b6
Revises: 9311ea07e5b5
Create Date: 2026-12-23 17:35:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c3d1e2f4a5b6"
down_revision: str | None = "9311ea07e5b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_intelligence_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=False),
        sa.Column("ocr_run_id", sa.UUID(), nullable=False),
        sa.Column("model_execution_id", sa.UUID(), nullable=True),
        sa.Column("processing_job_id", sa.UUID(), nullable=True),
        sa.Column("source_checksum", sa.String(length=64), nullable=False),
        sa.Column("agent_version", sa.String(length=64), nullable=False),
        sa.Column("extraction_rule_version", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=64), nullable=False),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("predicted_category", sa.String(length=64), nullable=False),
        sa.Column("classification_confidence", sa.String(length=16), nullable=False),
        sa.Column("classification_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("canonical_record", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("summary_evidence_field_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("completeness", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("coverage", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reconciliation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("stage_timings_ms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("model_invocations", sa.Integer(), nullable=False),
        sa.Column("model_valid_json", sa.Boolean(), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('QUEUED','PROCESSING','COMPLETED','PARTIAL','FAILED','CANCELLED')",
            name=op.f("ck_document_intelligence_runs_valid_doc_intel_status"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "investigation_case_id"],
            ["documents.id", "documents.investigation_case_id"],
            name="fk_doc_intel_doc_case",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id", "investigation_case_id"],
            ["document_versions.id", "document_versions.investigation_case_id"],
            name="fk_doc_intel_doc_ver_case",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["investigation_case_id"],
            ["investigation_cases.id"],
            name=op.f("fk_document_intelligence_runs_investigation_case_id_investigation_cases"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["model_execution_id"],
            ["model_executions.id"],
            name=op.f("fk_document_intelligence_runs_model_execution_id_model_executions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_run_id", "investigation_case_id"],
            ["ocr_runs.id", "ocr_runs.investigation_case_id"],
            name="fk_doc_intel_ocr_run_case",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["processing_job_id"],
            ["processing_jobs.id"],
            name=op.f("fk_document_intelligence_runs_processing_job_id_processing_jobs"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_intelligence_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_doc_intel_run_case"),
    )
    for col in ("cache_key", "document_id", "document_version_id", "investigation_case_id", "model_execution_id", "ocr_run_id", "processing_job_id", "source_checksum", "status"):
        op.create_index(op.f(f"ix_document_intelligence_runs_{col}"), "document_intelligence_runs", [col], unique=False)

    op.create_table(
        "document_intelligence_fields",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("intelligence_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=False),
        sa.Column("ocr_run_id", sa.UUID(), nullable=False),
        sa.Column("field_group", sa.String(length=32), nullable=False),
        sa.Column("field_name", sa.String(length=64), nullable=False),
        sa.Column("semantic_role", sa.String(length=64), nullable=True),
        sa.Column("raw_value", sa.Text(), nullable=True),
        sa.Column("normalized_value", sa.Text(), nullable=True),
        sa.Column("human_value", sa.Text(), nullable=True),
        sa.Column("value_type", sa.String(length=32), nullable=False),
        sa.Column("extraction_method", sa.String(length=24), nullable=False),
        sa.Column("extraction_methods", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("source_word_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("supporting_text", sa.Text(), nullable=False),
        sa.Column("bounding_regions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ocr_confidence", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("evidence_match_status", sa.String(length=32), nullable=False),
        sa.Column("normalization_status", sa.String(length=48), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("uncertainty_reason", sa.Text(), nullable=True),
        sa.Column("candidate_spans", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["intelligence_run_id", "investigation_case_id"],
            ["document_intelligence_runs.id", "document_intelligence_runs.investigation_case_id"],
            name="fk_doc_intel_field_run_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_intelligence_fields")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_doc_intel_field_case"),
    )
    for col in ("document_id", "document_version_id", "field_group", "field_name", "intelligence_run_id", "investigation_case_id", "ocr_run_id", "review_status"):
        op.create_index(op.f(f"ix_document_intelligence_fields_{col}"), "document_intelligence_fields", [col], unique=False)

    op.create_table(
        "document_field_reviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("previous_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('CONFIRM','CORRECT','REJECT','FLAG_UNCERTAIN')",
            name=op.f("ck_document_field_reviews_valid_field_review_action"),
        ),
        sa.ForeignKeyConstraint(
            ["field_id", "investigation_case_id"],
            ["document_intelligence_fields.id", "document_intelligence_fields.investigation_case_id"],
            name="fk_doc_field_review_field_case",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_field_reviews")),
    )
    for col in ("field_id", "investigation_case_id"):
        op.create_index(op.f(f"ix_document_field_reviews_{col}"), "document_field_reviews", [col], unique=False)


def downgrade() -> None:
    for col in ("investigation_case_id", "field_id"):
        op.drop_index(op.f(f"ix_document_field_reviews_{col}"), table_name="document_field_reviews")
    op.drop_table("document_field_reviews")
    for col in ("review_status", "ocr_run_id", "investigation_case_id", "intelligence_run_id", "field_name", "field_group", "document_version_id", "document_id"):
        op.drop_index(op.f(f"ix_document_intelligence_fields_{col}"), table_name="document_intelligence_fields")
    op.drop_table("document_intelligence_fields")
    for col in ("status", "source_checksum", "processing_job_id", "ocr_run_id", "model_execution_id", "investigation_case_id", "document_version_id", "document_id", "cache_key"):
        op.drop_index(op.f(f"ix_document_intelligence_runs_{col}"), table_name="document_intelligence_runs")
    op.drop_table("document_intelligence_runs")
