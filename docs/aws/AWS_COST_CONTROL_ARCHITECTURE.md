# AWS Cost-Control Architecture (`docs/aws/AWS_COST_CONTROL_ARCHITECTURE.md`)

**Status:** `PROPOSED` (To be implemented in `core/configuration/`, `core/model_router/`, and `core/observability/` beginning Phase 1A / 3B).  
**Important Disclaimer:** Application-level cost controls prevent *application-initiated* runaway spend; they **cannot** guarantee an account-wide hard limit (e.g., against manual console usage or delayed AWS billing). Always pair with AWS Free Plan guardrails, AWS Budgets alerts (Phase 0C), and periodic console reconciliation.

---

## 1. Mandatory Safety Environment Flags (`.env.example`)

```dotenv
AWS_EXECUTION_ENABLED=false
AWS_PROJECT_BUDGET_USD=120
AWS_PROTECTED_RESERVE_USD=80
AWS_OUT_OF_POCKET_ALLOWED=false
AWS_PAID_PLAN_ALLOWED=false
AWS_EXTERNAL_PAYMENT_ALLOWED=false
AWS_AUTOMATIC_PURCHASES_ALLOWED=false
```

- When `AWS_EXECUTION_ENABLED=false` (the default), all provider adapters route to **local/mock implementations** at `$0.00` cloud cost.
- Even when enabled, `core/cost_guard` must verify that `AWS_OUT_OF_POCKET_ALLOWED=false` and current cumulative spend stays within the `$110.00` operational suspension threshold (preserving `$10.00` billing-lag buffer inside `$120.00`).

---

## 2. Centralized Cost-Control Gate (`CostGuard`)

```mermaid
flowchart TD
    REQ["Cloud Operation Request (Bedrock / Textract / S3)"] --> FLAG{"AWS_EXECUTION_ENABLED == true?"}
    FLAG -->|No| MOCK["Route to Local / Mock Provider ($0)"]
    FLAG -->|Yes| CACHE{"SHA-256 Cache Hit?"}
    CACHE -->|Yes| RET["Return Cached Result ($0)"]
    CACHE -->|No| ELIG{"Service & Model Eligible?"}
    ELIG -->|No| FALL["Fallback to Local / Reject"]
    ELIG -->|Yes| EST["Conservative Max Cost Estimate + In-Flight Reservations"]
    EST --> CHK{"(Spent + Reserved + Est) <= $110 & Account Balance Safe?"}
    CHK -->|No| BLOCK["Reject & Log Threshold Event -> Fallback Local"]
    CHK -->|Yes| LOCK["Atomic Budget Reservation (PostgreSQL Row)"]
    LOCK --> EXEC["Execute Bounded Call (Timeout, Max Tokens, Max Retries)"]
    EXEC --> REC["Record Actual Usage, Tokens/Pages, Latency, Final Cost"]
    REC --> RECON["Periodic Manual Reconciliation vs. AWS Billing Console"]
```

---

## 3. Required Capabilities of `CostGuard` & Usage Ledger
1. **Persistent Usage Ledger** (PostgreSQL table `aws_usage_ledger` in Phase 1C):
   - Fields: `id`, `case_id`, `document_id`, `service`, `provider_model_id`, `operation`, `sha256_key`, `estimated_max_usd`, `reserved_usd`, `actual_usd`, `input_tokens`, `output_tokens`, `pages_processed`, `retry_count`, `latency_ms`, `status`, `created_at`, `reconciled_at`.
2. **Pre-Flight Check (10-Step Protocol):**
   1. Verify `AWS_EXECUTION_ENABLED=true`.
   2. Verify service/model eligibility against allowlist (no Provisioned Throughput, no unapproved models).
   3. Compute conservative *upper-bound* cost using max allowed output tokens / page count.
   4. Sum committed spend + all `IN_FLIGHT` reservations.
   5. Check remaining headroom against `$110.00` operational cap and verified account balance minus `$80.00` reserve.
   6. Reserve estimated amount atomically inside a DB transaction.
   7. Reject and fallback locally if budget could be exceeded.
   8. Execute with strict timeout, retry limit, concurrency limit, and max output token limit.
   9. Release unused reservation delta and persist actual measured usage.
   10. Flag discrepancies during periodic reconciliation against AWS Billing & Cost Management.
3. **Deduplication & Caching:**
   - **Document SHA-256 cache:** Never re-OCR an unchanged document with Textract.
   - **Prompt + Input SHA-256 response cache:** Never re-bill Bedrock for identical deterministic test runs.
4. **Hard Per-Request & Per-Case Defaults:**
   - `MAX_BEDROCK_TOKENS_PER_CASE=25000` (adjustable per approved benchmark)
   - `MAX_OUTPUT_TOKENS_PER_CALL=2048`
   - `MAX_TEXTRACT_PAGES_PER_CASE=10`
   - `MAX_RETRIES=2`
   - `REQUEST_TIMEOUT_SECONDS=45`
   - `MAX_CONCURRENT_CLOUD_CALLS=2`
   - `MAX_CASE_COST_USD=1.00`
5. **Failure Mode:** If the usage ledger database is unreachable or cumulative expenditure cannot be reliably determined, **fail closed** — disable cloud execution and default to local/mock providers.
