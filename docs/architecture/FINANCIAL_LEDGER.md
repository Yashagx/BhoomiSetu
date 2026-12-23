# Financial Ledger & Atomic Reservation Design (`docs/architecture/FINANCIAL_LEDGER.md`)

**Policy Anchor:** [AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md) (`$120` cap · `$80` reserve · `$0` out-of-pocket · `$110` operational cutoff).

## 1. Exact Arithmetic & State Machine
- All amounts use **`NUMERIC(14, 6)`** + Python **`Decimal`** (zero `float` math!).
- Lifecycle states: `ESTIMATED → RESERVED → EXECUTED → RECONCILED`, plus `RELEASED` (verified cancellation only), `REJECTED`, `FAILED`, and `UNKNOWN_OUTCOME` (**retains reservation** so delayed/unknown provider calls never over-commit budget!).
- `execution_mode`: `mock` (`$0`), `simulated` (isolated tests — excluded from `real_aws_ledger_actual_usd`), `real_aws` (blocked while `cloud_execution_enabled=false`).

## 2. Concurrency Protection (`SELECT ... FOR UPDATE`)
Every reservation acquires a row-level exclusive lock on `financial_budget_state` (`id='bhoomisetu_primary'`) inside a PostgreSQL transaction before computing `committed_actual_usd + active_reserved_usd + estimated_cost_usd`. Eight concurrent threads requesting `$30` each against `$110` deterministically allow **exactly 3** (`$90`) and reject **5**!

## 3. Thresholds & Disclaimer
`$30` info · `$60` review · `$90` restrict non-essential · `$105` disable optional experiments · **`$110` suspend chargeable ops** (`$10` buffer inside `$120`).  
**Important:** This is an **application-level** safeguard — it does **not** guarantee an account-wide AWS billing limit against manual console usage or delayed AWS billing. Always show `"Live AWS billing reconciliation pending"` until verified against AWS Billing & Cost Management.
