# Revised AWS Financial Strategy (`docs/aws/AWS_FINANCIAL_STRATEGY.md`)

**Effective Date:** 2026-12-19  
**Governing Policy:** [AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md) (`USD 120.00` cumulative cap · `USD 80.00` protected reserve · `USD 0.00` out-of-pocket).  
**Key Horizon:** **December 2026 – 18 June 2027** (displayed AWS Free Plan end date).

---

## 1. Three Planning Scenarios (All Respecting `$120` Ceiling & `$80` Reserve)

| Metric | Scenario A — Minimum Cost | Scenario B — Recommended Research Prototype | Scenario C — Extended Research (Ceiling) |
| :--- | :---: | :---: | :---: |
| **Amazon Bedrock** | $5.00 | $22.00 | $40.00 |
| **Amazon Textract** | $0.00 | $3.00 | $10.00 |
| **Amazon S3** | $0.00 (Always Free) | $1.00 | $3.00 |
| **Lambda & API Gateway** | $0.00 | $2.00 | $5.00 |
| **Temporary Deployment** | $0.00 (local demo) | $6.00 | $12.00 |
| **DB / Supporting AWS** | $0.00 (local PG) | $2.00 | $5.00 |
| **Research Experiments** | $3.00 | $8.00 | $15.00 |
| **Monitoring & Misc** | $1.00 | $3.00 | $5.00 |
| **Internal Contingency** | $6.00 | $13.00 | $25.00 |
| **Total Planned Spend** | **$15.00** | **$60.00** | **$120.00 (Hard Cap)** |
| **Protected Reserve Left** | **$185.00** | **$140.00** | **$80.00** |
| **Est. Cost / Doc (Nova Lite + local OCR)** | ~$0.005–$0.02 | ~$0.02–$0.06 | ~$0.05–$0.15 (incl. baselines) |
| **Est. Cost / 5-Doc Case** | ~$0.03–$0.10 | ~$0.10–$0.30 | ~$0.25–$0.75 |

*Recommendation:* Target **Scenario B (`~$60` total cumulative spend)** while keeping the **Scenario C (`$120`)** ceiling strictly enforced in `CostGuard`. *(Estimates assume economical Amazon Nova Lite/Micro routing, local OCR for Indic docs, SHA-256 caching, and zero persistent compute.)*

---

## 2. Month-by-Month Planned Burn (Dec 2026 – Jun 2027, Scenario B Target)

| Month | Milestone / Focus | Planned Spend | Cumulative | Remaining Inside `$120` Cap | Risk / Free Plan Note |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Dec 2026** | Phases 0A–2C (discovery, local repo, DB, API, UI, S3 test) | $1.00 | $1.00 | $119.00 | Local-first; check Free Plan existing resources in 0B |
| **Jan 2027** | Review 1 (9 Jan 2027): OCR bench, Bedrock PoC, BRAHMA, Eval | $12.00 | $13.00 | $107.00 | Controlled 25-doc PoC runs |
| **Feb 2027** | Stage B: Improved Indic extraction, entity res., graph/temporal | $10.00 | $23.00 | $97.00 | Cache extracted outputs |
| **Mar 2027** | Stage C: Tender adapter, News/Geo preview, baseline evals | $10.00 | $33.00 | $87.00 | Passes `$30` info checkpoint |
| **Apr 2027** | Stage C: Multi-domain API hardening & comparative benchmarks | $10.00 | $43.00 | $77.00 | Keep Nova Lite/Micro default |
| **May 2027** | Stage D: Optional model routing tests & prep demo deploy | $10.00 | $53.00 | $67.00 | No SageMaker persistent GPUs |
| **Jun 2027** | Final demo (teardown **before 18 Jun 2027** Free Plan expiry!) | $7.00 | **$60.00** | **$60.00** | **18 Jun 2027:** Export reports & stop/clean all AWS resources |

## 3. Key Risks Before June 2027
1. **Free Plan Expiry (`18 June 2027`):** Even with `$80+` unused credits, AWS Free Plan access ends on **18 June 2027** — schedule final cloud demos **prior to 10 June 2027** and keep full local fallback ready for viva/defense.
2. **Hidden Residual Resources from Promo Activities:** Phase 0B must verify OpenSearch, Secrets Manager, KMS, Backup, and EC2/NAT across regions immediately so hidden fees do not erode the `$200` balance.
3. **Model Pricing / Availability Shifts:** Re-verify live Bedrock pricing before Stage B/C benchmarks.
4. **Delayed Billing:** Enforce the `$110.00` operational suspension threshold inside `CostGuard` (`$10` buffer).
