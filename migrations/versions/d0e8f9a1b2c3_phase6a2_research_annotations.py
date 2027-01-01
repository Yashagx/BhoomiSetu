"""phase6a2_research_annotations

Revision ID: d0e8f9a1b2c3
Revises: c9d7e8f0a1b2
Create Date: 2026-12-31 12:14:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d0e8f9a1b2c3"
down_revision: str | None = "c9d7e8f0a1b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_annotation_records",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("neutral_ref", sa.String(length=32), nullable=False),
        sa.Column("case_code", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("relative_path", sa.String(length=256), nullable=False),
        sa.Column("priority_tier", sa.Integer(), nullable=False),
        sa.Column("annotation_mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("assistance_exposed", sa.Boolean(), nullable=False),
        sa.Column("provenance_origin", sa.String(length=32), nullable=False),
        sa.Column("classification_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("ocr_transcription", sa.Text(), nullable=False),
        sa.Column("fields_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("parties_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("parcels_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("measurements_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("dates_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("regions_data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("researcher", sa.String(length=128), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('NOT_STARTED','DRAFT','MACHINE_DRAFT','HUMAN_REVIEWED_ASSISTED','HUMAN_ANNOTATED_INDEPENDENT','UNCERTAIN','ILLEGIBLE','NOT_PRESENT','NOT_APPLICABLE','EXCLUDED','FINALIZED','FROZEN')",
            name=op.f("ck_research_annotation_records_valid_research_ann_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_annotation_records")),
        sa.UniqueConstraint("document_id", name="uq_research_ann_doc_id"),
    )
    for col in ("case_code", "document_id", "neutral_ref", "state", "status"):
        op.create_index(op.f(f"ix_research_annotation_records_{col}"), "research_annotation_records", [col], unique=False)

    op.create_table(
        "research_annotation_revisions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("annotation_mode", sa.String(length=32), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("researcher", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_annotation_revisions")),
    )
    op.create_index(op.f("ix_research_annotation_revisions_document_id"), "research_annotation_revisions", ["document_id"], unique=False)

    op.create_table(
        "research_reference_comparisons",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("case_code", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("doc_a_id", sa.String(length=64), nullable=False),
        sa.Column("doc_b_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=40), nullable=False),
        sa.Column("discrepancy_code", sa.String(length=16), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_reference_comparisons")),
        sa.UniqueConstraint("case_code", "doc_a_id", "doc_b_id", name="uq_research_cmp_pair"),
    )
    for col in ("case_code", "label", "state"):
        op.create_index(op.f(f"ix_research_reference_comparisons_{col}"), "research_reference_comparisons", [col], unique=False)

    op.create_table(
        "ground_truth_releases",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("version_tag", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_partition", sa.String(length=64), nullable=False),
        sa.Column("included_documents", sa.Integer(), nullable=False),
        sa.Column("independent_count", sa.Integer(), nullable=False),
        sa.Column("assisted_count", sa.Integer(), nullable=False),
        sa.Column("unresolved_count", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("release_notes", sa.Text(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_test_only", sa.Boolean(), nullable=False),
        sa.Column("researcher", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ground_truth_releases")),
        sa.UniqueConstraint("version_tag", name="uq_gt_release_version"),
    )
    op.create_index(op.f("ix_ground_truth_releases_version_tag"), "ground_truth_releases", ["version_tag"], unique=False)


def downgrade() -> None:
    op.drop_table("ground_truth_releases")
    op.drop_table("research_reference_comparisons")
    op.drop_table("research_annotation_revisions")
    op.drop_table("research_annotation_records")
