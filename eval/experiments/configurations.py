"""Reproducible experiment configuration builder."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from eval.experiments.contracts import ExperimentConfiguration
from eval.experiments.reproducibility import capture_reproducibility_metadata, sha256_text

AGENT_VERSIONS: dict[str, str] = {
    "document_intelligence": "1.0.0",
    "entity_intelligence": "1.0.0",
    "knowledge_graph": "1.0.0",
    "cross_document_reasoning": "1.0.0",
    "temporal_reasoning": "1.0.0",
    "verification_critic": "1.0.0",
    "investigation_report": "1.0.0",
    "brahma_orchestrator": "1.0.0",
}


def build_experiment_configuration(
    *,
    method_ids: list[str],
    ablation_ids: list[str] | None = None,
    eligible_cases: list[str],
    doc_texts: dict[str, str],
    document_hashes: dict[str, str] | None = None,
    execution_mode: str = "deterministic_only",
    cache_policy: str = "use_cache",
    reference_release: str | None = None,
    model_name: str | None = None,
    model_path: Path | None = None,
    include_model_hash: bool = False,
    configuration_id: str | None = None,
    sampling_settings: dict[str, Any] | None = None,
) -> ExperimentConfiguration:
    repro = capture_reproducibility_metadata(
        doc_texts=doc_texts,
        model_path=model_path,
        include_model_hash=include_model_hash,
    )
    cfg = ExperimentConfiguration(
        configuration_id=configuration_id or f"CFG-{uuid.uuid4().hex[:10].upper()}",
        eligible_cases=sorted(eligible_cases),
        document_ids=sorted(doc_texts.keys()),
        document_hashes=dict(sorted((document_hashes or {}).items())),
        ocr_input_fingerprint=repro["ocr_input_fingerprint"],
        method_ids=[m.upper() for m in method_ids],
        ablation_ids=[a.upper() for a in (ablation_ids or [])],
        execution_mode=execution_mode,  # type: ignore[arg-type]
        cache_policy=cache_policy,  # type: ignore[arg-type]
        reference_release=reference_release,
        model_name=model_name,
        model_checksum=repro["model_checksum"],
        agent_versions=dict(AGENT_VERSIONS),
        sampling_settings=sampling_settings or {"temperature": 0.0, "seed": 42},
        source_revision=repro["source_revision"],
        working_tree_dirty=repro["working_tree_dirty"],
    )
    cfg.config_hash = sha256_text(json.dumps(cfg.model_dump(exclude={"config_hash"}), sort_keys=True))
    return cfg
