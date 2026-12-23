"""Phase 4A typed Pydantic contracts for Entity Intelligence Agent, resolution, matching, and relationships.

Similarity scores are deterministic heuristic scores — NEVER calibrated probabilities.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ENTITY_AGENT_VERSION_4A = "entity_intelligence_agent_v1.0.0"
NORMALIZATION_RULE_VERSION_4A = "multilingual_entity_norm_v1.0.0"
MATCH_CONFIG_VERSION_4A = "conservative_contextual_match_v1.0.0"

EntityTypeLiteral = Literal[
    "PERSON",
    "ORGANIZATION",
    "GOVERNMENT_AUTHORITY",
    "LAND_PARCEL",
    "TRANSACTION",
    "DOCUMENT",
]

MatchStatusLiteral = Literal[
    "STRONG_CANDIDATE",
    "POSSIBLE_MATCH",
    "REQUIRES_REVIEW",
    "CONFLICTING_IDENTITY",
    "DISTINCT",
    "HUMAN_CONFIRMED_MATCH",
    "HUMAN_REJECTED_MATCH",
]

ParcelRelationLiteral = Literal[
    "SAME_PARCEL_CANDIDATE",
    "POSSIBLE_SUBDIVISION",
    "HISTORICAL_REFERENCE",
    "SHARED_ACCOUNT_REFERENCE",
    "RELATED_PARCEL",
    "AMBIGUOUS",
    "DISTINCT_PARCEL",
]

RelationshipTypeLiteral = Literal[
    "MENTIONED_IN",
    "CLAIMED_OWNER_OF",
    "RECORDED_HOLDER_OF",
    "PURCHASER_IN",
    "SELLER_IN",
    "TRANSFEROR_IN",
    "TRANSFEREE_IN",
    "TAXPAYER_FOR",
    "WITNESS_TO",
    "ISSUED_BY",
    "REFERENCES_PARCEL",
    "REFERENCES_DOCUMENT",
    "PARENT_OF",
    "SPOUSE_OF",
    "ASSOCIATED_WITH",
    "POSSIBLE_SAME_AS",
]

# Conservative matching thresholds (NOT fitted to ground truth)
DEFAULT_MATCH_WEIGHTS: dict[str, float] = {
    "exact_normalized_name": 0.55,
    "token_similarity": 0.25,
    "initial_compatibility": 0.10,
    "locality_similarity": 0.15,
    "shared_parcel": 0.20,
    "role_compatibility": 0.08,
    "parent_spouse_match": 0.20,
    "explicit_identifier_match": 0.45,
}

STRONG_CANDIDATE_THRESHOLD = 0.82
POSSIBLE_MATCH_THRESHOLD = 0.55
REVIEW_THRESHOLD = 0.40


class EntityMentionRecord(BaseModel):
    mention_id: str
    investigation_case_id: str | None = None
    document_id: str
    document_version_id: str | None = None
    intelligence_run_id: str | None = None
    field_id: str | None = None
    entity_type: EntityTypeLiteral
    semantic_role: str | None = None
    raw_value: str
    normalized_value: str
    language: str | None = None
    script: str = "latin"
    source_page: int = 1
    source_word_ids: list[str] = Field(default_factory=list)
    supporting_text: str = ""
    evidence_references: dict[str, Any] = Field(default_factory=dict)
    extraction_method: str = "DETERMINISTIC"
    evidence_status: str = "UNSUPPORTED"
    human_review_status: str = "EXTRACTED"
    context_attributes: dict[str, Any] = Field(default_factory=dict)


class EntityCandidateMatch(BaseModel):
    match_id: str
    entity_type: EntityTypeLiteral
    mention_a_id: str
    mention_b_id: str
    raw_value_a: str
    raw_value_b: str
    normalized_a: str
    normalized_b: str
    similarity_score: float = Field(ge=0.0, le=1.0)
    match_status: MatchStatusLiteral
    parcel_relation: ParcelRelationLiteral | None = None
    matching_features: list[str] = Field(default_factory=list)
    conflicting_features: list[str] = Field(default_factory=list)
    missing_attributes: list[str] = Field(default_factory=list)
    feature_contributions: dict[str, float] = Field(default_factory=dict)
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    review_required: bool = True
    explanation: str = ""


class CanonicalEntityRecord(BaseModel):
    entity_id: str
    entity_type: EntityTypeLiteral
    display_name: str
    normalized_name: str
    original_script_names: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    roles: list[str] = Field(default_factory=list)
    jurisdiction: dict[str, Any] = Field(default_factory=dict)
    mention_ids: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    resolution_status: str = "CANDIDATE"
    attributes: dict[str, Any] = Field(default_factory=dict)


class EntityRelationshipRecord(BaseModel):
    relationship_id: str
    source_entity_id: str
    target_entity_id: str
    relationship_type: RelationshipTypeLiteral
    source_document_id: str
    source_document_version_id: str | None = None
    supporting_field_ids: list[str] = Field(default_factory=list)
    evidence_references: dict[str, Any] = Field(default_factory=dict)
    extraction_method: str = "DETERMINISTIC"
    review_status: str = "EXTRACTED"
    uncertainty: str | None = None


class EntityIntelligenceInput(BaseModel):
    investigation_case_id: UUID | None = None
    selected_document_ids: list[str] = Field(default_factory=list)
    document_intelligence_run_ids: list[str] = Field(default_factory=list)
    source_document_version_ids: list[str] = Field(default_factory=list)
    extraction_configuration: dict[str, Any] = Field(default_factory=dict)
    matching_configuration_version: str = MATCH_CONFIG_VERSION_4A
    execution_mode: Literal["deterministic_contextual"] = "deterministic_contextual"


class EntityIntelligenceResult(BaseModel):
    agent_version: str = ENTITY_AGENT_VERSION_4A
    normalization_rule_version: str = NORMALIZATION_RULE_VERSION_4A
    matching_config_version: str = MATCH_CONFIG_VERSION_4A
    mentions: list[EntityMentionRecord] = Field(default_factory=list)
    entities: list[CanonicalEntityRecord] = Field(default_factory=list)
    matches: list[EntityCandidateMatch] = Field(default_factory=list)
    relationships: list[EntityRelationshipRecord] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


def compute_entity_cache_key(
    *,
    case_id: str,
    document_version_ids: list[str],
    intelligence_run_ids: list[str],
    field_review_revisions: list[str],
    normalization_rule_version: str = NORMALIZATION_RULE_VERSION_4A,
    matching_config_version: str = MATCH_CONFIG_VERSION_4A,
    agent_version: str = ENTITY_AGENT_VERSION_4A,
) -> str:
    payload = {
        "case_id": case_id,
        "document_version_ids": sorted(document_version_ids),
        "intelligence_run_ids": sorted(intelligence_run_ids),
        "field_review_revisions": sorted(field_review_revisions),
        "normalization_rule_version": normalization_rule_version,
        "matching_config_version": matching_config_version,
        "agent_version": agent_version,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
