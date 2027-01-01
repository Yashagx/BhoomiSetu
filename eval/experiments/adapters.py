"""Real execution adapters wrapping existing BhoomiSetu agents and local llama.cpp.

No fabricated results, no silent deterministic fallback inside LLM-only baselines (M2/M3).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from agents.critic.agent import VerificationCriticAgent
from agents.document.agent import DocumentIntelligenceAgent
from agents.entity.agent import EntityIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.report.agent import InvestigationReportAgent
from agents.temporal.agent import TemporalReasoningAgent
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.entity_intelligence import EntityIntelligenceInput
from core.contracts.temporal import TemporalRunInput
from core.contracts.verification import VerificationRunInput
from eval.experiments.contracts import AgentContributionRecord, ErrorRecord, ExperimentMethodResult
from knowledge.graph.builder import build_knowledge_graph

GENERIC_LLM_PROMPT = (
    "Extract key land record details (owner names, survey or plot numbers, area/extent, village/district, "
    "and dates) from the following OCR text. Respond concisely."
)

STRUCTURED_LLM_PROMPT = (
    "Extract structured land record fields as a JSON object with keys: "
    "survey_numbers (list of strings), owner_names (list of strings), area_values (list of strings), "
    "dates (list of strings), village (string or null), citations (list of word tokens found in the text). "
    "Return ONLY valid JSON. Do not invent values not present in the OCR text."
)

STRUCTURED_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "survey_numbers": {"type": "array", "items": {"type": "string"}},
        "owner_names": {"type": "array", "items": {"type": "string"}},
        "area_values": {"type": "array", "items": {"type": "string"}},
        "dates": {"type": "array", "items": {"type": "string"}},
        "village": {"type": ["string", "null"]},
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["survey_numbers", "owner_names", "area_values", "dates", "citations"],
    "additionalProperties": False,
}


def check_llamacpp_available(base_url: str = "http://127.0.0.1:8081", timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/health", timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def count_llamacpp_tokens(text: str, base_url: str = "http://127.0.0.1:8081", timeout: float = 5.0) -> int | None:
    req = urllib.request.Request(
        f"{base_url}/tokenize",
        data=json.dumps({"content": text}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        toks = data.get("tokens")
        return len(toks) if isinstance(toks, list) else None
    except (urllib.error.URLError, OSError, ValueError):
        return None


def _clip_to_token_budget(
    ocr_text: str,
    *,
    max_input_tokens: int,
    base_url: str = "http://127.0.0.1:8081",
) -> tuple[str, int, float]:
    """Token-aware clipping using llama.cpp /tokenize so Indic scripts never overflow ctx=1024."""
    if not ocr_text:
        return "", 0, 1.0
    total_len = len(ocr_text)
    toks = count_llamacpp_tokens(ocr_text, base_url=base_url)
    if toks is not None and toks <= max_input_tokens:
        return ocr_text, toks, 1.0
    lo, hi = 0, total_len
    best_txt = ocr_text[: min(400, total_len)]
    best_tok = max_input_tokens
    for _ in range(8):
        mid = (lo + hi) // 2
        cand = ocr_text[:mid]
        ct = count_llamacpp_tokens(cand, base_url=base_url)
        if ct is None:
            # Conservative fallback (~2 chars per token for Indic scripts)
            best_txt = ocr_text[: min(total_len, max_input_tokens * 2)]
            best_tok = max_input_tokens
            break
        if ct <= max_input_tokens:
            best_txt = cand
            best_tok = ct
            lo = mid + 1
        else:
            hi = mid - 1
    cov = round(len(best_txt) / max(1, total_len), 4)
    return best_txt, best_tok, cov


def call_llamacpp_chat(
    *,
    ocr_text: str,
    prompt: str,
    base_url: str = "http://127.0.0.1:8081",
    json_schema: dict[str, Any] | None = None,
    max_tokens: int = 220,
    ctx_window: int = 1024,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Bounded single-request call to local llama.cpp OpenAI-compatible endpoint with token-aware budgeting."""
    overhead = 180
    max_input_tokens = max(128, ctx_window - max_tokens - overhead)
    clipped, _est_toks, coverage_ratio = _clip_to_token_budget(
        ocr_text, max_input_tokens=max_input_tokens, base_url=base_url
    )
    body: dict[str, Any] = {
        "model": "qwen3-0.6b",
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"OCR TEXT:\n{clipped}\n/no_think"},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if json_schema is not None:
        body["response_format"] = {"type": "json_object", "schema": json_schema}
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        choice = (raw.get("choices") or [{}])[0]
        content = str((choice.get("message") or {}).get("content") or "").strip()
        if "<think>" in content and "</think>" in content:
            content = content.split("</think>", 1)[1].strip()
        usage = raw.get("usage") or {}
        finish_reason = str(choice.get("finish_reason") or "")
        return {
            "ok": True,
            "content": content,
            "finish_reason": finish_reason,
            "truncated": finish_reason == "length",
            "latency_ms": latency_ms,
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "total_tokens": int(usage.get("total_tokens") or 0),
            "ocr_chars_total": len(ocr_text),
            "ocr_chars_sent": len(clipped),
            "ocr_coverage_ratio": coverage_ratio,
            "error": None,
        }
    except TimeoutError:
        return {"ok": False, "error": "TIMEOUT", "latency_ms": round((time.perf_counter() - t0) * 1000, 2), "content": "", "truncated": False, "ocr_chars_total": len(ocr_text), "ocr_chars_sent": len(clipped), "ocr_coverage_ratio": coverage_ratio}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"ok": False, "error": f"{exc.__class__.__name__}: {exc}", "latency_ms": round((time.perf_counter() - t0) * 1000, 2), "content": "", "truncated": False, "ocr_chars_total": len(ocr_text), "ocr_chars_sent": len(clipped), "ocr_coverage_ratio": coverage_ratio}


def _try_parse_json(text: str) -> tuple[bool, dict[str, Any] | None]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(ln for ln in lines if not ln.strip().startswith("```")).strip()
    try:
        parsed = json.loads(cleaned)
        return (isinstance(parsed, dict), parsed if isinstance(parsed, dict) else None)
    except ValueError:
        return (False, None)


def _check_schema_keys(parsed: dict[str, Any] | None) -> bool:
    if not isinstance(parsed, dict):
        return False
    req = {"survey_numbers", "owner_names", "area_values", "dates", "citations"}
    return req.issubset(parsed.keys()) and all(isinstance(parsed[k], list) for k in req)


def run_llm_baseline(
    *,
    method_id: str,
    method_name: str,
    docs_by_case: dict[str, list[dict[str, Any]]],
    structured: bool,
    base_url: str = "http://127.0.0.1:8081",
    timeout: float = 45.0,
    max_tokens: int = 320,
    cached_outputs: dict[str, dict[str, Any]] | None = None,
) -> tuple[ExperimentMethodResult, dict[str, dict[str, Any]]]:
    """Execute M2 (generic) or M3 (structured) real local LLM baseline without silent fallback."""
    t_start = time.perf_counter()
    flat_docs = [(case, d) for case, ds in sorted(docs_by_case.items()) for d in ds]
    errors: list[ErrorRecord] = []
    latencies: list[float] = []
    outputs_map: dict[str, dict[str, Any]] = {}
    prompt_tok = 0
    comp_tok = 0
    json_valid = 0
    schema_valid = 0
    truncated_cnt = 0
    timeout_cnt = 0
    field_candidates = 0
    citations_found = 0
    processed = 0
    failed = 0

    if not cached_outputs and not check_llamacpp_available(base_url):
        res = ExperimentMethodResult(
            method_id=method_id,
            method_name=method_name,
            status="FAILED",
            input_documents=len(flat_docs),
            processed_documents=0,
            failed_documents=len(flat_docs),
            cases_covered=0,
            input_coverage_ratio=0.0,
            requires_llm=True,
            latency_ms=round((time.perf_counter() - t_start) * 1000, 2),
            errors=[
                ErrorRecord(
                    category="EXECUTION_FAILURE",
                    agent="llamacpp_provider",
                    method_id=method_id,
                    severity="high",
                    detail=f"Local llama.cpp server unavailable at {base_url}. No deterministic fallback substituted.",
                )
            ],
            limitations=["Local LLM server stopped or unreachable; baseline requires active llama.cpp runtime."],
        )
        return res, outputs_map

    for case_name, d in flat_docs:
        doc_id = d["document_id"]
        raw_text = d["pages"][0]["raw_text"]
        if cached_outputs and doc_id in cached_outputs:
            call_res = cached_outputs[doc_id]
        else:
            call_res = call_llamacpp_chat(
                ocr_text=raw_text,
                prompt=STRUCTURED_LLM_PROMPT if structured else GENERIC_LLM_PROMPT,
                base_url=base_url,
                json_schema=STRUCTURED_JSON_SCHEMA if structured else None,
                max_tokens=max_tokens,
                timeout=timeout,
            )
        outputs_map[doc_id] = call_res
        latencies.append(float(call_res.get("latency_ms") or 0.0))
        prompt_tok += int(call_res.get("prompt_tokens") or 0)
        comp_tok += int(call_res.get("completion_tokens") or 0)
        if not call_res.get("ok"):
            failed += 1
            cat = "MODEL_TIMEOUT" if call_res.get("error") == "TIMEOUT" else "EXECUTION_FAILURE"
            if cat == "MODEL_TIMEOUT":
                timeout_cnt += 1
            errors.append(
                ErrorRecord(
                    category=cat,
                    state=case_name,
                    document_id=doc_id,
                    agent="llamacpp_provider",
                    method_id=method_id,
                    severity="high",
                    detail=str(call_res.get("error") or "Unknown inference error"),
                )
            )
            continue

        processed += 1
        if call_res.get("truncated"):
            truncated_cnt += 1
            errors.append(
                ErrorRecord(
                    category="MODEL_TRUNCATION",
                    state=case_name,
                    document_id=doc_id,
                    agent="llamacpp_provider",
                    method_id=method_id,
                    severity="medium",
                    detail=f"Response hit max_tokens={max_tokens}.",
                )
            )
        ok_json, parsed = _try_parse_json(str(call_res.get("content") or ""))
        if ok_json and parsed is not None:
            json_valid += 1
            if _check_schema_keys(parsed):
                schema_valid += 1
            for k in ("survey_numbers", "owner_names", "area_values", "dates"):
                vals = parsed.get(k)
                if isinstance(vals, list):
                    field_candidates += len(vals)
            cits = parsed.get("citations")
            if isinstance(cits, list):
                citations_found += len(cits)
        else:
            errors.append(
                ErrorRecord(
                    category="MODEL_JSON_FAILURE",
                    state=case_name,
                    document_id=doc_id,
                    agent="llamacpp_provider",
                    method_id=method_id,
                    severity="medium",
                    detail="Model response could not be parsed as valid JSON object.",
                )
            )

    total = len(flat_docs)
    total_ms = round((time.perf_counter() - t_start) * 1000, 2)
    res = ExperimentMethodResult(
        method_id=method_id,
        method_name=method_name,
        status="COMPLETED" if failed == 0 else ("PARTIAL" if processed > 0 else "FAILED"),
        input_documents=total,
        processed_documents=processed,
        failed_documents=failed,
        cases_covered=len(docs_by_case) if processed > 0 else 0,
        input_coverage_ratio=round(processed / total, 4) if total else 0.0,
        requires_llm=True,
        latency_ms=total_ms,
        per_doc_latencies_ms=latencies,
        token_usage={"prompt_tokens": prompt_tok, "completion_tokens": comp_tok, "total_tokens": prompt_tok + comp_tok},
        metrics={
            "json_valid_count": json_valid,
            "json_valid_rate": round(json_valid / total, 4) if total else 0.0,
            "schema_valid_count": schema_valid,
            "schema_valid_rate": round(schema_valid / total, 4) if total else 0.0,
            "field_candidates": field_candidates,
            "citations_found": citations_found,
            "truncated_count": truncated_cnt,
            "timeout_count": timeout_cnt,
            "failure_rate": round(failed / total, 4) if total else 0.0,
        },
        reference_metrics_status="AWAITING_REFERENCE_DATA",
        errors=errors,
        raw_outputs_summary={"cached_reused": bool(cached_outputs)},
        limitations=[
            "Input clipped to 1800 characters to fit conservative CPU context window.",
            "Accuracy vs. human ground truth remains AWAITING_REFERENCE_DATA (0/25 verified).",
        ],
    )
    return res, outputs_map


def run_deterministic_pipeline_method(
    *,
    method_id: str,
    method_name: str,
    docs_by_case: dict[str, list[dict[str, Any]]],
    enable_det_extraction: bool = True,
    enable_entity: bool = True,
    enable_graph: bool = True,
    enable_reasoning: bool = True,
    enable_temporal: bool = True,
    enable_critic: bool = True,
    enable_correction: bool = True,
    enable_report: bool = True,
    use_cache: bool = True,
    cached_m3_outputs: dict[str, dict[str, Any]] | None = None,
    stage_cache: dict[str, Any] | None = None,
    is_ablation: bool = False,
    removed_component: str | None = None,
) -> ExperimentMethodResult:
    """Execute any progressive method (M1, M4-M8) or ablation (A1-A8) using real BhoomiSetu agents."""
    t_all = time.perf_counter()
    cache = stage_cache if (use_cache and stage_cache is not None) else {}
    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    ent_agent = EntityIntelligenceAgent()
    reason_agent = CrossDocumentReasoningAgent()
    temp_agent = TemporalReasoningAgent()
    critic_agent = VerificationCriticAgent()
    report_agent = InvestigationReportAgent()

    stage_timings: dict[str, float] = {
        "document_intelligence": 0.0,
        "entity_intelligence": 0.0,
        "knowledge_graph": 0.0,
        "cross_document_reasoning": 0.0,
        "temporal_reasoning": 0.0,
        "verification_critic": 0.0,
        "investigation_report": 0.0,
    }
    errors: list[ErrorRecord] = []
    contributions: list[AgentContributionRecord] = []
    doc_latencies: list[float] = []

    total_docs = sum(len(v) for v in docs_by_case.values())
    total_fields = 0
    supported_fields = 0
    missing_fields = 0
    model_only_added = 0
    det_only_count = 0
    hybrid_supported = 0
    total_entities = 0
    total_mentions = 0
    total_rels = 0
    graph_nodes = 0
    graph_edges = 0
    raw_findings_cnt = 0
    temporal_events_cnt = 0
    temporal_rels_cnt = 0
    contextualized_cnt = 0
    critic_supported = 0
    critic_qualified = 0
    critic_insufficient = 0
    critic_review_req = 0
    counter_evidence_cnt = 0
    reports_generated = 0
    cache_hits = 0
    cache_misses = 0

    for case_name, docs in sorted(docs_by_case.items()):
        # 1. Document Intelligence
        t0 = time.perf_counter()
        docs_payload: list[dict[str, Any]] = []
        for d in docs:
            td = time.perf_counter()
            doc_id = d["document_id"]
            if enable_det_extraction:
                ck = f"doc:{doc_id}"
                if use_cache and ck in cache:
                    d_res = cache[ck]
                    cache_hits += 1
                else:
                    d_res = doc_agent.run(
                        DocumentIntelligenceInput(
                            document_id=doc_id,
                            execution_mode="deterministic_only",
                            hide_manifest_labels=True,
                        ),
                        pages=d["pages"],
                        ocr_languages=d["languages"],
                    )
                    cache_misses += 1
                    if use_cache:
                        cache[ck] = d_res
                f_list = [f.model_dump() for f in d_res.fields]
                loc = d_res.canonical_record.location
                miss = list(d_res.completeness.get("missing_fields") or [])
                det_only_count += len(f_list)
                supp = sum(1 for f in f_list if str(f.get("verification_status") or "").upper() in {"EXACT_MATCH", "NORMALIZED_MATCH", "SUPPORTED", "VERIFIED"})
                supported_fields += supp
                missing_fields += len(miss)
            else:
                f_list = []
                loc = {"state": case_name}
                miss = ["deterministic_extraction_disabled"]
                missing_fields += 1
            # Optionally merge compatible M3 cached LLM output for M4 hybrid attribution
            if cached_m3_outputs and doc_id in cached_m3_outputs:
                m3_item = cached_m3_outputs[doc_id]
                ok_json, parsed = _try_parse_json(str(m3_item.get("content") or ""))
                if ok_json and parsed is not None:
                    raw_text = d["pages"][0]["raw_text"].lower()
                    existing_vals = {str(f.get("raw_value") or "").strip().lower() for f in f_list}
                    for k in ("survey_numbers", "owner_names", "area_values", "dates"):
                        for val in (parsed.get(k) or []):
                            sv = str(val).strip()
                            if sv and sv.lower() not in existing_vals:
                                in_text = sv.lower() in raw_text
                                f_list.append({
                                    "field_name": k.rstrip("s"),
                                    "raw_value": sv,
                                    "normalized_value": sv,
                                    "verification_status": "NORMALIZED_MATCH" if in_text else "UNSUPPORTED",
                                    "source": "local_llm_m3",
                                })
                                model_only_added += 1
                                if in_text:
                                    hybrid_supported += 1
                                    supported_fields += 1
                                    contributions.append(
                                        AgentContributionRecord(
                                            source_stage="hybrid_extraction",
                                            method_id=method_id,
                                            case_code=case_name,
                                            document_id=doc_id,
                                            category="ADDITIONAL_FIELD_DISCOVERED",
                                            affected_item=f"{k}:{sv}",
                                            previous_value=None,
                                            updated_value=sv,
                                            responsible_rule="m3_text_span_verified",
                                            explanation="LLM-proposed value confirmed present in OCR text.",
                                        )
                                    )
                                else:
                                    errors.append(
                                        ErrorRecord(
                                            category="CITATION_MISMATCH",
                                            state=case_name,
                                            document_id=doc_id,
                                            agent="hybrid_verifier",
                                            method_id=method_id,
                                            field_name=k,
                                            severity="medium",
                                            detail=f"LLM value '{sv}' not found in OCR text; withheld from supported set.",
                                        )
                                    )
            total_fields += len(f_list)
            docs_payload.append({
                "document_id": doc_id,
                "document_name": doc_id,
                "state": loc.get("state") or case_name,
                "district": loc.get("district"),
                "village": loc.get("village"),
                "missing_expected_fields": miss,
                "fields": f_list,
            })
            doc_latencies.append(round((time.perf_counter() - td) * 1000, 2))
        stage_timings["document_intelligence"] += (time.perf_counter() - t0) * 1000

        # 2. Entity Intelligence
        ent_res = None
        if enable_entity and any(dp["fields"] for dp in docs_payload):
            t0 = time.perf_counter()
            ck = f"ent:{case_name}:{total_fields}"
            if use_cache and ck in cache:
                ent_res = cache[ck]
                cache_hits += 1
            else:
                ent_res = ent_agent.run(
                    EntityIntelligenceInput(),
                    docs_payload=[{"document_id": dp["document_id"], "state": dp["state"], "fields": dp["fields"]} for dp in docs_payload],
                )
                cache_misses += 1
                if use_cache:
                    cache[ck] = ent_res
            total_entities += len(ent_res.entities)
            total_mentions += len(ent_res.mentions)
            total_rels += len(ent_res.relationships)
            stage_timings["entity_intelligence"] += (time.perf_counter() - t0) * 1000

        # 3. Knowledge Graph
        gp_nodes = 0
        gp_edges = 0
        if enable_graph and ent_res is not None:
            t0 = time.perf_counter()
            ent_dicts = [
                {**d, "id": str(d.get("id") or d.get("entity_id") or f"e-{case_name}-{i}")}
                for i, d in enumerate(e.model_dump() for e in ent_res.entities)
            ]
            rel_dicts = [
                {
                    **d,
                    "source_entity_id": str(d.get("source_entity_id") or d.get("source_id") or ""),
                    "target_entity_id": str(d.get("target_entity_id") or d.get("target_id") or ""),
                }
                for d in (r.model_dump() for r in ent_res.relationships)
            ]
            gp, _ = build_knowledge_graph(
                case_id=case_name,
                entity_run_id=f"exp-{method_id}-{case_name}",
                entities=ent_dicts,
                relationships=rel_dicts,
            )
            gp_nodes = len(gp.nodes)
            gp_edges = len(gp.edges)
            graph_nodes += gp_nodes
            graph_edges += gp_edges
            stage_timings["knowledge_graph"] += (time.perf_counter() - t0) * 1000

        # 4. Cross-Document Reasoning
        findings_dicts: list[dict[str, Any]] = []
        if enable_reasoning and any(dp["fields"] for dp in docs_payload):
            t0 = time.perf_counter()
            r_res = reason_agent.run(
                ReasoningRunInput(),
                docs_payload=docs_payload,
                case_state=case_name,
            )
            findings_dicts = [f.model_dump() for f in r_res.findings]
            raw_findings_cnt += len(findings_dicts)
            stage_timings["cross_document_reasoning"] += (time.perf_counter() - t0) * 1000

        # 5. Temporal Reasoning
        reconciliations_dicts: list[dict[str, Any]] = []
        events_dicts: list[dict[str, Any]] = []
        if enable_temporal and any(dp["fields"] for dp in docs_payload):
            t0 = time.perf_counter()
            prior = [
                {
                    "id": f"{case_name}-{i}",
                    "rule_id": f.get("rule_id"),
                    "title": f.get("title"),
                    "severity": f.get("severity"),
                    "source_document_ids": f.get("source_document_ids") or [],
                }
                for i, f in enumerate(findings_dicts)
            ]
            t_res = temp_agent.run(
                TemporalRunInput(),
                docs_payload=docs_payload,
                prior_findings=prior,
            )
            events_dicts = [e.model_dump() for e in t_res.events]
            reconciliations_dicts = [rc.model_dump() for rc in t_res.reconciliations]
            temporal_events_cnt += len(events_dicts)
            temporal_rels_cnt += len(t_res.relationships)
            ctx_now = sum(1 for rc in reconciliations_dicts if rc.get("reconciliation_status") == "POSSIBLY_EXPLAINED")
            contextualized_cnt += ctx_now
            if ctx_now:
                contributions.append(
                    AgentContributionRecord(
                        source_stage="temporal_reasoning",
                        method_id=method_id,
                        case_code=case_name,
                        category="HISTORICAL_DIFFERENCE_CONTEXTUALIZED",
                        affected_item=f"{ctx_now}_findings",
                        previous_value="UNRESOLVED_FINDING",
                        updated_value="POSSIBLY_EXPLAINED",
                        responsible_rule="temporal_reconciliation",
                        explanation=f"Temporal reasoning contextualized {ctx_now} finding(s) in {case_name}.",
                    )
                )
            stage_timings["temporal_reasoning"] += (time.perf_counter() - t0) * 1000

        # 6. Independent Verification Critic
        verifications_dicts: list[dict[str, Any]] = []
        if enable_critic and findings_dicts:
            t0 = time.perf_counter()
            docs_by_id = {
                dp["document_id"]: {"id": dp["document_id"], "case_id": case_name, "document_version_id": f"v-{dp['document_id']}"}
                for dp in docs_payload
            }
            fields_by_id = {
                str(f.get("field_id")): f
                for dp in docs_payload
                for f in dp["fields"]
                if f.get("field_id")
            }
            c_res = critic_agent.verify_findings(
                VerificationRunInput(
                    method="method_c_full_critic",
                    enable_self_correction=enable_correction,
                ),
                findings=findings_dicts,
                docs_by_id=docs_by_id,
                fields_by_id=fields_by_id,
                temporal_events=events_dicts,
            )
            verifications_dicts = [v.model_dump() for v in c_res.verifications]
            for v in verifications_dicts:
                vs = str(v.get("verdict") or "")
                if vs == "SUPPORTED":
                    critic_supported += 1
                elif vs in {"SUPPORTED_WITH_QUALIFICATIONS", "TEMPORALLY_CONTEXTUALIZED"}:
                    critic_qualified += 1
                else:
                    critic_insufficient += 1
                if v.get("requires_human_review"):
                    critic_review_req += 1
                counter_evidence_cnt += len(v.get("counter_evidence") or [])
            stage_timings["verification_critic"] += (time.perf_counter() - t0) * 1000

        # 7. Investigation Report
        if enable_report and enable_critic:
            t0 = time.perf_counter()
            docs_meta = [
                {"id": dp["document_id"], "case_id": case_name, "filename": dp["document_id"], "document_type": "unknown", "version_number": 1}
                for dp in docs_payload
            ]
            all_fields = [f for dp in docs_payload for f in dp["fields"]]
            report_agent.generate(
                case_info={"id": case_name, "case_number": f"EXP-{case_name[:2].upper()}", "title": f"{case_name} Experiment", "state": case_name, "research_mode": True},
                documents=docs_meta,
                fields=all_fields,
                entities=[e.model_dump() for e in ent_res.entities] if ent_res is not None else [],
                relationships=[r.model_dump() for r in ent_res.relationships] if ent_res is not None else [],
                graph_stats={"nodes": gp_nodes, "edges": gp_edges},
                temporal_events=events_dicts,
                verifications=verifications_dicts,
            )
            reports_generated += 1
            stage_timings["investigation_report"] += (time.perf_counter() - t0) * 1000

    total_ms = round((time.perf_counter() - t_all) * 1000, 2)
    limitations: list[str] = [
        "Accuracy vs. human ground truth remains AWAITING_REFERENCE_DATA (0/25 verified).",
        "Dataset contains 5 fictional investigation cases; do not generalize as population-level superiority.",
    ]
    if not enable_det_extraction and not cached_m3_outputs:
        limitations.append("Deterministic extraction disabled without cached LLM outputs -> downstream stages had empty inputs (dependency-induced unavailability).")

    return ExperimentMethodResult(
        method_id=method_id,
        method_name=method_name,
        is_ablation=is_ablation,
        removed_component=removed_component,
        status="COMPLETED",
        input_documents=total_docs,
        processed_documents=total_docs,
        failed_documents=0,
        cases_covered=len(docs_by_case),
        input_coverage_ratio=1.0 if total_docs else 0.0,
        requires_llm=False,
        llm_fallback_used=not bool(cached_m3_outputs),
        latency_ms=total_ms,
        per_doc_latencies_ms=doc_latencies,
        stage_timings_ms={k: round(v, 2) for k, v in stage_timings.items()},
        metrics={
            "total_fields": total_fields,
            "supported_fields": supported_fields,
            "evidence_support_rate": round(supported_fields / total_fields, 4) if total_fields else None,
            "missing_fields": missing_fields,
            "det_only_candidates": det_only_count,
            "model_only_candidates": model_only_added,
            "hybrid_supported_candidates": hybrid_supported,
            "entity_mentions": total_mentions,
            "resolved_entities": total_entities,
            "relationships": total_rels,
            "graph_nodes": graph_nodes,
            "graph_edges": graph_edges,
            "discrepancy_findings": raw_findings_cnt,
            "temporal_events": temporal_events_cnt,
            "temporal_relationships": temporal_rels_cnt,
            "contextualized_findings": contextualized_cnt,
            "critic_supported": critic_supported,
            "critic_qualified_or_contextualized": critic_qualified,
            "critic_insufficient_evidence": critic_insufficient,
            "critic_human_review_required": critic_review_req,
            "counter_evidence_items": counter_evidence_cnt,
            "reports_generated": reports_generated,
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
        },
        reference_metrics_status="AWAITING_REFERENCE_DATA",
        errors=errors,
        contributions=contributions,
        limitations=limitations,
    )
