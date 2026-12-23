"""phase4a_entity_intelligence

Revision ID: d4e2f3a5b6c7
Revises: c3d1e2f4a5b6
Create Date: 2026-12-23 18:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d4e2f3a5b6c7"
down_revision: str | None = "c3d1e2f4a5b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "entity_intelligence_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("agent_version", sa.String(length=64), nullable=False),
        sa.Column("normalization_rule_version", sa.String(length=64), nullable=False),
        sa.Column("matching_config_version", sa.String(length=64), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('COMPLETED','FAILED','CANCELLED')", name=op.f("ck_entity_intelligence_runs_valid_entity_run_status")),
        sa.ForeignKeyConstraint(["investigation_case_id"], ["investigation_cases.id"], name=op.f("fk_entity_intelligence_runs_investigation_case_id_investigation_cases"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entity_intelligence_runs")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_entity_intel_run_case"),
    )
    for col in ("cache_key", "investigation_case_id", "status"):
        op.create_index(op.f(f"ix_entity_intelligence_runs_{col}"), "entity_intelligence_runs", [col], unique=False)

    op.create_table(
        "entity_mentions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("entity_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("mention_key", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=True),
        sa.Column("intelligence_run_id", sa.UUID(), nullable=True),
        sa.Column("field_id", sa.UUID(), nullable=True),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("semantic_role", sa.String(length=64), nullable=True),
        sa.Column("raw_value", sa.Text(), nullable=False),
        sa.Column("normalized_value", sa.Text(), nullable=False),
        sa.Column("script", sa.String(length=24), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=False),
        sa.Column("source_word_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("supporting_text", sa.Text(), nullable=False),
        sa.Column("evidence_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("extraction_method", sa.String(length=24), nullable=False),
        sa.Column("evidence_status", sa.String(length=32), nullable=False),
        sa.Column("human_review_status", sa.String(length=32), nullable=False),
        sa.Column("context_attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["entity_run_id", "investigation_case_id"], ["entity_intelligence_runs.id", "entity_intelligence_runs.investigation_case_id"], name="fk_entity_mention_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entity_mentions")),
    )
    for col in ("document_id", "entity_run_id", "entity_type", "investigation_case_id", "mention_key"):
        op.create_index(op.f(f"ix_entity_mentions_{col}"), "entity_mentions", [col], unique=False)

    op.create_table(
        "resolved_entities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("entity_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("normalized_name", sa.Text(), nullable=False),
        sa.Column("original_script_names", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("roles", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("jurisdiction", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("mention_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("document_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("resolution_status", sa.String(length=32), nullable=False),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["entity_run_id", "investigation_case_id"], ["entity_intelligence_runs.id", "entity_intelligence_runs.investigation_case_id"], name="fk_resolved_entity_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resolved_entities")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_resolved_entity_case"),
    )
    for col in ("entity_run_id", "entity_type", "investigation_case_id", "normalized_name"):
        op.create_index(op.f(f"ix_resolved_entities_{col}"), "resolved_entities", [col], unique=False)

    op.create_table(
        "entity_candidate_matches",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("entity_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("mention_a_key", sa.String(length=64), nullable=False),
        sa.Column("mention_b_key", sa.String(length=64), nullable=False),
        sa.Column("raw_value_a", sa.Text(), nullable=False),
        sa.Column("raw_value_b", sa.Text(), nullable=False),
        sa.Column("normalized_a", sa.Text(), nullable=False),
        sa.Column("normalized_b", sa.Text(), nullable=False),
        sa.Column("similarity_score", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("match_status", sa.String(length=32), nullable=False),
        sa.Column("parcel_relation", sa.String(length=40), nullable=True),
        sa.Column("matching_features", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("conflicting_features", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("feature_contributions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("supporting_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("review_required", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("mention_a_key <> mention_b_key", name=op.f("ck_entity_candidate_matches_no_self_match")),
        sa.ForeignKeyConstraint(["entity_run_id", "investigation_case_id"], ["entity_intelligence_runs.id", "entity_intelligence_runs.investigation_case_id"], name="fk_entity_match_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entity_candidate_matches")),
        sa.UniqueConstraint("id", "investigation_case_id", name="uq_entity_match_case"),
    )
    for col in ("entity_run_id", "entity_type", "investigation_case_id", "match_status"):
        op.create_index(op.f(f"ix_entity_candidate_matches_{col}"), "entity_candidate_matches", [col], unique=False)

    op.create_table(
        "entity_match_reviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("match_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("action IN ('CONFIRM_MATCH','REJECT_MATCH','KEEP_SEPARATE','FLAG_UNCERTAIN','REOPEN')", name=op.f("ck_entity_match_reviews_valid_entity_match_review_action")),
        sa.ForeignKeyConstraint(["match_id", "investigation_case_id"], ["entity_candidate_matches.id", "entity_candidate_matches.investigation_case_id"], name="fk_entity_match_review_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entity_match_reviews")),
    )
    for col in ("investigation_case_id", "match_id"):
        op.create_index(op.f(f"ix_entity_match_reviews_{col}"), "entity_match_reviews", [col], unique=False)

    op.create_table(
        "resolved_relationships",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("entity_run_id", sa.UUID(), nullable=False),
        sa.Column("investigation_case_id", sa.UUID(), nullable=False),
        sa.Column("source_entity_id", sa.UUID(), nullable=False),
        sa.Column("target_entity_id", sa.UUID(), nullable=False),
        sa.Column("relationship_type", sa.String(length=40), nullable=False),
        sa.Column("source_document_id", sa.UUID(), nullable=False),
        sa.Column("source_document_version_id", sa.UUID(), nullable=True),
        sa.Column("supporting_field_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("evidence_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("extraction_method", sa.String(length=24), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["entity_run_id", "investigation_case_id"], ["entity_intelligence_runs.id", "entity_intelligence_runs.investigation_case_id"], name="fk_resolved_rel_run_case", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resolved_relationships")),
    )
    for col in ("entity_run_id", "investigation_case_id", "relationship_type", "source_document_id", "source_entity_id", "target_entity_id"):
        op.create_index(op.f(f"ix_resolved_relationships_{col}"), "resolved_relationships", [col], unique=False)


def downgrade() -> None:
    for col in ("target_entity_id", "source_entity_id", "source_document_id", "relationship_type", "investigation_case_id", "entity_run_id"):
        op.drop_index(op.f(f"ix_resolved_relationships_{col}"), table_name="resolved_relationships")
    op.drop_table("resolved_relationships")
    for col in ("match_id", "investigation_case_id"):
        op.drop_index(op.f(f"ix_entity_match_reviews_{col}"), table_name="entity_match_reviews")
    op.drop_table("entity_match_reviews")
    for col in ("match_status", "investigation_case_id", "entity_type", "entity_run_id"):
        op.drop_index(op.f(f"ix_entity_candidate_matches_{col}"), table_name="entity_candidate_matches")
    op.drop_table("entity_candidate_matches")
    for col in ("normalized_name", "investigation_case_id", "entity_type", "entity_run_id"):
        op.drop_index(op.f(f"ix_resolved_entities_{col}"), table_name="resolved_entities")
    op.drop_table("resolved_entities")
    for col in ("mention_key", "investigation_case_id", "entity_type", "entity_run_id", "document_id"):
        op.drop_index(op.f(f"ix_entity_mentions_{col}"), table_name="entity_mentions")
    op.drop_table("entity_mentions")
    for col in ("status", "investigation_case_id", "cache_key"):
        op.drop_index(op.f(f"ix_entity_intelligence_runs_{col}"), table_name="entity_intelligence_runs")
    op.drop_table("entity_intelligence_runs")
