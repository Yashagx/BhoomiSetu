"""Phase 6A.5 unit tests for Critic V01-V10 applicability matrix and token-aware LLM budgeting."""

from __future__ import annotations

from agents.critic.verifiers import (
    verify_entity_identity,
    verify_semantic_comparability,
    verify_temporal_context,
)
from eval.experiments.adapters import _clip_to_token_budget


def test_critic_v07_not_applicable_for_non_temporal_rules() -> None:
    d08 = verify_temporal_context({"rule_id": "D08", "source_document_ids": ["d1"]}, [])
    assert d08.status == "NOT_APPLICABLE"
    d11 = verify_temporal_context({"rule_id": "D11", "source_document_ids": ["d1"]}, [])
    assert d11.status == "NOT_APPLICABLE"
    d04 = verify_temporal_context({"rule_id": "D04", "source_document_ids": ["d1"]}, [])
    assert d04.status == "NOT_APPLICABLE"
    d05 = verify_temporal_context({"rule_id": "D05", "source_document_ids": ["d1"]}, [])
    assert d05.status == "UNKNOWN"


def test_critic_v04_v05_unknown_when_metadata_absent() -> None:
    assert verify_entity_identity({"rule_id": "D05", "source_document_ids": ["d1"]}).status == "UNKNOWN"
    assert verify_entity_identity({"rule_id": "D08", "source_document_ids": ["d1"]}).status == "NOT_APPLICABLE"
    assert verify_semantic_comparability({"rule_id": "D04", "source_document_ids": ["d1"]}).status == "UNKNOWN"
    assert verify_semantic_comparability({"rule_id": "D08", "source_document_ids": ["d1"]}).status == "NOT_APPLICABLE"


def test_clip_to_token_budget_empty_and_fallback() -> None:
    txt, toks, cov = _clip_to_token_budget("", max_input_tokens=400, base_url="http://127.0.0.1:9")
    assert txt == "" and toks == 0 and cov == 1.0
    txt2, _, cov2 = _clip_to_token_budget("a" * 2000, max_input_tokens=300, base_url="http://127.0.0.1:9")
    assert len(txt2) <= 600
    assert cov2 <= 0.3
