# Amazon Bedrock Candidate Model Comparison (`docs/aws/BEDROCK_MODEL_COMPARISON.md`)

**Assessment Date:** 2026-12-19  
**Source Basis:** Official AWS documentation & public pricing references (`UNVERIFIED` for live account invocation access — **no models were invoked and no agreements were accepted in Phase 0A**).

> **Warning:** Seeing a model in official documentation or the Bedrock catalog does **not** confirm invocation permission on this account. Always verify exact `ap-south-1` model IDs and real-time rates in Phase 0B/3B before enabling `AWS_EXECUTION_ENABLED=true`.

---

## 1. Candidate Foundation Model Matrix

| Model Family / Tier | Provider | `ap-south-1` Doc Support | Text / Vision | Indic Suitability | Est. On-Demand Price (USD / 1M tokens) | Access Status | Recommended BhoomiSetu Role | Key Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Amazon Nova Micro** | Amazon | Documented | Text only | Moderate (benchmark needed) | ~$0.035 in / ~$0.14 out | `UNVERIFIED` | High-volume classification, routing, JSON formatting, simple normalization | No image/vision input |
| **Amazon Nova Lite** | Amazon | Documented | Text + Image/Multimodal | Moderate–Good (benchmark needed) | ~$0.06 in / ~$0.24 out | `UNVERIFIED` | **Primary low-cost candidate** for structured extraction, Indic image checks, & explanations | May need escalation on dense aged scans |
| **Amazon Nova Pro** | Amazon | Documented | Text + Image/Multimodal | Stronger reasoning (benchmark needed) | ~$0.80 in / ~$3.20 out | `UNVERIFIED` | Escalation for complex cross-doc reasoning, Critic checks, handwritten/aged docs (e.g., `Sethwar`) | ~13× cost of Nova Lite |
| **Anthropic Claude Haiku** | Anthropic | Verify cross-region / regional | Text + Vision | Strong (verify per version) | ~$0.25–$0.80 in / ~$1.25–$4.00 out | `UNVERIFIED` | Alternative balanced extraction / Critic model if accessible | Check region & Marketplace terms |
| **Anthropic Claude Sonnet** | Anthropic | Often cross-region profile | Text + Vision | Very strong | ~$2.00+ in / ~$10.00+ out | `UNVERIFIED` | Reserved strictly for rare evaluation baseline / hard-case comparison | High burn rate; strict token cap needed |
| **Meta Llama / Mistral** | Meta / Mistral | Verify in Console | Mostly text (varies) | Varies | Low–moderate | `UNVERIFIED` | Optional Stage B/D open-weight baseline comparison | Region/model catalog shifts |
| **Titan Text Embeddings V2** (`amazon.titan-embed-text-v2:0`) | Amazon | Documented | Text embeddings | Multilingual (benchmark needed) | Fractions of $/1M tokens | `UNVERIFIED` | Future RAG / semantic retrieval (Stage B) | Not needed for Review 1 deterministic/graph MVP |

---

## 2. Recommended Minimal Model Routing Strategy (Review 1)
To stay far below the **USD 40.00** Bedrock planning cap:
1. **Default Dev & CI:** `MockLLMProvider` (`$0.00`).
2. **Primary Extraction, Explanation & Routine Classification:** **Amazon Nova Lite** (handles both text and image inputs at ~$0.06/$0.24 per 1M tokens) — or **Nova Micro** for pure text formatting/routing.
3. **Selective Escalation (Semantic Comparison & Critic Verification):** **Amazon Nova Pro** (only when Nova Lite confidence is low or Critic flags conflict/ambiguity).
4. **Future Embeddings (Stage B):** **Titan Text Embeddings V2** (or local open-source embeddings if `$0` preferred).
5. **Single-Provider Simplicity:** Start with **Amazon Nova family + Mock** inside `ModelRouter` before evaluating Claude/Llama baselines in Phase 6A.
