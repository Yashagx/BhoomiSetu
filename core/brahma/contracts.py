"""Phase 5A BRAHMA typed orchestration contracts, stage DAG, and deterministic fingerprinting."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

BRAHMA_VERSION = "brahma_langgraph_v1.0.0"

ExecutionMode = Literal[
    "standard",
    "hybrid_local_ai",
    "incremental",
    "research_benchmark",
]

WorkflowStatus = Literal[
    "QUEUED",
    "RUNNING",
    "PAUSED",
    "WAITING_FOR_REVIEW",
    "PARTIAL",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
    "STALE",
    "BLOCKED",
]

StageStatus = Literal[
    "PENDING",
    "RUNNING",
    "COMPLETED",
    "REUSED",
    "SKIPPED",
    "FAILED",
    "CANCELLED",
    "INVALIDATED",
]

STAGE_ORDER: tuple[str, ...] = (
    "preflight",
    "integrity_validation",
    "ocr_coordinator",
    "document_intelligence",
    "entity_intelligence",
    "knowledge_graph",
    "cross_document_reasoning",
    "temporal_reasoning",
    "verification_critic",
    "evidence_completeness_gate",
    "report_generation",
    "result_assembly",
)

STAGE_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "preflight": (),
    "integrity_validation": ("preflight",),
    "ocr_coordinator": ("integrity_validation",),
    "document_intelligence": ("ocr_coordinator",),
    "entity_intelligence": ("document_intelligence",),
    "knowledge_graph": ("entity_intelligence",),
    "cross_document_reasoning": ("document_intelligence", "entity_intelligence", "knowledge_graph"),
    "temporal_reasoning": ("document_intelligence", "cross_document_reasoning"),
    "verification_critic": ("document_intelligence", "entity_intelligence", "cross_document_reasoning", "temporal_reasoning"),
    "evidence_completeness_gate": (
        "document_intelligence",
        "entity_intelligence",
        "knowledge_graph",
        "cross_document_reasoning",
        "temporal_reasoning",
        "verification_critic",
    ),
    "report_generation": ("evidence_completeness_gate", "verification_critic"),
    "result_assembly": ("report_generation",),
}

STAGE_METADATA: dict[str, dict[str, str]] = {
    "preflight": {
        "label": "Preflight",
        "agent_name": "BRAHMA Preflight",
        "responsibility": "Validates case isolation, settings, financial safeguards, and input snapshot.",
    },
    "integrity_validation": {
        "label": "Integrity Validation",
        "agent_name": "BRAHMA Integrity Guard",
        "responsibility": "Checks SHA-256 integrity, readiness, supported formats, and active versions.",
    },
    "ocr_coordinator": {
        "label": "OCR",
        "agent_name": "OCR Coordinator",
        "responsibility": "Reuses valid OCR cache or executes local Tesseract multilingual OCR.",
    },
    "document_intelligence": {
        "label": "Document Intelligence",
        "agent_name": "DocumentIntelligenceAgent",
        "responsibility": "Classifies records, extracts canonical fields, and validates evidence spans.",
    },
    "entity_intelligence": {
        "label": "Entity Intelligence",
        "agent_name": "EntityIntelligenceAgent",
        "responsibility": "Resolves people, parcels, organizations, and relationships conservatively.",
    },
    "knowledge_graph": {
        "label": "Knowledge Graph",
        "agent_name": "GraphBuilder",
        "responsibility": "Constructs case-scoped NetworkX MultiDiGraph preserving provenance.",
    },
    "cross_document_reasoning": {
        "label": "Cross-Document Reasoning",
        "agent_name": "CrossDocumentReasoningAgent",
        "responsibility": "Runs D01–D12 rules with explicit comparability and abstention checks.",
    },
    "temporal_reasoning": {
        "label": "Temporal Reasoning",
        "agent_name": "TemporalReasoningAgent",
        "responsibility": "Reconstructs dated/undated events, intervals, and As-of Date views.",
    },
    "verification_critic": {
        "label": "Verification & Critic",
        "agent_name": "VerificationCriticAgent",
        "responsibility": "Independently audits V01–V10 evidence, math, counter-evidence, and verdicts.",
    },
    "evidence_completeness_gate": {
        "label": "Evidence Completeness",
        "agent_name": "BRAHMA Completeness Gate",
        "responsibility": "Deterministic orchestration check for references, partial outputs, and review queue.",
    },
    "report_generation": {
        "label": "Report Generation",
        "agent_name": "InvestigationReportAgent",
        "responsibility": "Generates immutable 14-section evidence-grounded brief with validated citations.",
    },
    "result_assembly": {
        "label": "Investigation Results",
        "agent_name": "BRAHMA Assembler",
        "responsibility": "Assembles structured run summary, coverage metrics, and next actions.",
    },
}

DEFAULT_MAX_RETRIES = 1
RECURSION_LIMIT = 25


def compute_stage_fingerprint(stage_name: str, inputs: dict[str, Any]) -> str:
    """Stable SHA-256 fingerprint for dependency-aware caching and invalidation."""
    payload = {
        "brahma_version": BRAHMA_VERSION,
        "stage": stage_name,
        "inputs": inputs,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def downstream_stages(stage_name: str) -> set[str]:
    """Return all stages transitively dependent on `stage_name`."""
    affected: set[str] = set()
    frontier = [stage_name]
    while frontier:
        cur = frontier.pop()
        for st, deps in STAGE_DEPENDENCIES.items():
            if cur in deps and st not in affected:
                affected.add(st)
                frontier.append(st)
    return affected
