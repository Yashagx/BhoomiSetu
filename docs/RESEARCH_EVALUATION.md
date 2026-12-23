# Research Evaluation Plan (`docs/RESEARCH_EVALUATION.md`)

**Status:** `PROPOSED` (Metrics & baselines defined; benchmarks not yet executed)

---

## 1. Research Proposition
Show measurable value of an **evidence-grounded, multi-agent, domain-adaptive framework** (combining structured extraction, deterministic rules, knowledge-graph entity linking, and critic verification) over generic LLM prompting or unstructured PDF summarization on multi-state public-record discrepancy analysis.

---

## 2. Evaluation Dimensions & Metrics

| Dimension | Metrics | Target Phase |
| :--- | :--- | :--- |
| **Document Intelligence** | Character Error Rate (CER), Word Error Rate (WER), Field Precision / Recall / F1, Exact Match (survey IDs, dates, areas), Page/Field Provenance completeness | 3A, 3C, 6A |
| **Entity Intelligence** | Entity Matching Precision / Recall / F1, False Merge Rate, Missed Match Rate, Ambiguous Alias Adjudication | 4A, 6A |
| **Discrepancy Detection** | Per-class Precision / Recall / F1, Confusion Matrix, False-Positive & False-Negative Analysis | 4C, 6A |
| **Evidence & Critic Verification** | Citation Correctness, Evidence Coverage %, Unsupported Claim Rate (target: 0% presented as verified), Abstention Quality | 5B, 6A |
| **Temporal Reasoning** | Event-order accuracy, Date conflict detection, Missing transition detection | 4D, 6A |
| **System Efficiency** | Latency/case, Tokens consumed, AWS cost/document & cost/case, Agent executions, Retry/failure count | 5A, 6A |
| **News & Geospatial (Stage C)** | News Precision@k, Source classification accuracy, Stale/duplicate rate; Spatial CRS validation, Distance/intersection accuracy | Stage C |

---

## 3. Comparative Baselines (Stage A / Stage C)
1. **Baseline 1 — Generic LLM Prompt:** Raw multi-document prompt without structured schemas, rules, or critic.
2. **Baseline 2 — Single Structured LLM:** Single LLM call with structured JSON prompt and evidence context.
3. **Baseline 3 — Deterministic Rules Only:** Pure Python field comparison without semantic/alias explanation.
4. **Baseline 4 — RAG Pipeline without Graph Reasoning:** Chunk retrieval without explicit entity/parcel graph edges.
5. **BhoomiSetu Framework:** BRAHMA + Specialized Agents + Knowledge Graph + Deterministic Rules + Critic Verification.

---

## 4. Methodological Safeguards
- Ground truth (`datasets/ground_truth/`, Phase 1B) is strictly isolated from runtime inference.
- Acknowledge small-sample limits (25 approved synthetic records in Stage A; 125 recommended in Phase 2 dataset plan) and avoid overclaiming statistical significance.
- Never report unmeasured accuracy metrics.
