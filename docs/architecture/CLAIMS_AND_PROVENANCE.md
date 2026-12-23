# Claims, Provenance & Conflicting Evidence (`docs/architecture/CLAIMS_AND_PROVENANCE.md`)

- **Core Rule:** An extracted statement is stored as a **`Claim`**, **never** as undisputed legal truth.
- **Conflicting Claims Preserved:** If Document A says `R. Srinivasan` owns parcel `142/3B` and Document B says `Arjun Raman` purchased it, **both** `claims` rows coexist independently with their respective `claim_evidence_links` (`supporting` / `contradictory` / `contextual`).
- **Null-Safe Bounding Boxes:** `evidence_references.bounding_box` stays `NULL` (`coordinate_system = 'unavailable'`) whenever coordinates have not been produced or verified. No coordinates are ever fabricated.
- **Cross-Case Firewall:** Composite foreign keys `(claim_id, investigation_case_id)` and `(evidence_reference_id, investigation_case_id)` make it mathematically impossible in PostgreSQL to cite evidence from Investigation B inside Investigation A.
- **AI vs. Human Separation:** `verification_results.reviewer_type` enforces `'automated_critic'` vs `'human_reviewer'` so model critiques never masquerade as independent human sign-off.

## Phase 2B · 23 December 2026

Single head `48ac695e0a1e` follows `36a0bb7501d3`. There are 28 application tables plus Alembic. A human observation stores two exact source references. Each holds the source digest, version and page. An optional normalized top-left rectangle is independent of display rotation. New versions leave old references unchanged. No finding or claim is inferred. [Technical handbook](../handbooks/PHASE_2B_HANDBOOK.md).
