# Database Data Dictionary (`docs/architecture/DATABASE_DATA_DICTIONARY.md`)

All PKs are `UUID` (`financial_budget_state.id` is `VARCHAR(32)` singleton `'bhoomisetu_primary'`). All timestamps are `TIMESTAMPTZ` (UTC). All financial columns are `NUMERIC(14, 6)` or `NUMERIC(12, 4)`. All deletes are `ON DELETE RESTRICT`.

| Table | Key Columns & Types | Constraints / Indexes |
| :--- | :--- | :--- |
| `dataset_versions` | `id`, `version` (UQ), `schema_version`, `manifest_checksum(64)`, `document_count`, `case_count`, `validation_status`, `metadata(JSONB)` | `CK document_count >= 0`, `case_count >= 0` |
| `dataset_cases` | `id`, `dataset_version_id(FK)`, `external_case_id`, `title`, `state`, `jurisdiction`, `domain`, `synthetic_status`, `metadata(JSONB)` | `UQ (dataset_version_id, external_case_id)` |
| `dataset_documents` | `id`, `dataset_version_id(FK)`, `dataset_case_id(FK)`, `external_document_id`, `document_type`, `primary_language`, `languages(JSONB)`, `scripts(JSONB)`, `safe_relative_path`, `checksum_sha256(64)`, `file_size_bytes`, `mime_type`, `image_width/height`, `page_count` | `UQ (dataset_version_id, external_document_id)`, `CK size>=0`, `pages>=1`, `dims>0` |
| `investigation_cases` | `id`, `case_number`(UQ), `title`, `domain`, `state`, `district`, `jurisdiction`, `status`, `priority`, `tenant_ref`, `owner_user_ref`, `version`, `archived_at` | `CK status`, `priority`, `version>=1` |
| `documents` | `id`, `investigation_case_id(FK)`, `document_type`, `classification_status`, `original_filename`, `issuing_authority`, `issue_date`, `primary_language`, `processing_status` | `UQ (id, investigation_case_id)` (composite FK anchor) |
| `document_versions` | `id`, `document_id`, `investigation_case_id`, `version_number`, `storage_provider`, `storage_key`, `checksum_sha256(64)`, `mime_type`, `file_size_bytes`, `page_count`, `preprocessing_metadata(JSONB)` | `UQ (document_id, version_number)`, `UQ (id, investigation_case_id)`, `FK (doc, case)` |
| `document_pages` | `id`, `document_version_id(FK)`, `page_number`, `image_width/height`, `extracted_text`, `language`, `ocr_confidence NUMERIC(5,4)`, `processing_metadata(JSONB)` | `UQ (document_version_id, page_number)`, `CK conf 0..1` |
| `entities` | `id`, `investigation_case_id(FK)`, `entity_type`, `display_name`, `resolution_status`, `confidence NUMERIC(5,4)`, `metadata(JSONB)` | `UQ (id, investigation_case_id)`, `CK type`, `conf 0..1` |
| `entity_aliases` | `id`, `entity_id(FK)`, `raw_alias`, `normalized_alias`, `language`, `script`, `source_reference`, `verification_status` | Indexed `normalized_alias` |
| `land_parcels` | `entity_id(PK,FK)`, `state`, `district`, `taluk_or_tehsil`, `village`, `survey_number(str)`, `subdivision_number`, `original_area NUMERIC(18,6)`, `original_unit`, `normalized_area_sqm NUMERIC(18,4)`, `normalization_rule`, `geographic_reference` | `CK areas>=0`; preserves leading zeroes |
| `entity_relationships` | `id`, `investigation_case_id`, `source_entity_id`, `target_entity_id`, `relationship_type`, `valid_from/to`, `confidence`, `verification_status`, `source_claim_reference` | Composite FKs guarantee same case; `CK valid_to>=valid_from` |
| `claims` | `id`, `investigation_case_id(FK)`, `subject_entity_id`, `predicate`, `object_entity_id`, `raw_value`, `normalized_value`, `value_type`, `original_language`, `valid_from/to`, `extraction_method`, `extraction_confidence`, `verification_status` | `UQ (id, investigation_case_id)`, `FK (subject, case)` |
| `evidence_references` | `id`, `investigation_case_id`, `document_version_id`, `document_page_id(FK)`, `field_identifier`, `evidence_text`, `bounding_box(JSONB nullable)`, `coordinate_system`, `source_checksum(64)`, `extraction_method`, `confidence`, `verification_status` | `UQ (id, investigation_case_id)`, `FK (doc_ver, case)` |
| `claim_evidence_links` | `id`, `investigation_case_id`, `claim_id`, `evidence_reference_id`, `link_role` | Composite FKs prevent cross-case links; `UQ (claim, ev, role)` |
| `events` | `id`, `investigation_case_id(FK)`, `event_type`, `raw_date`, `normalized_date`, `date_precision`, `description`, `source_claim`, `confidence` | Indexed `normalized_date` |
| `findings` | `id`, `investigation_case_id(FK)`, `discrepancy_type`, `category`, `title`, `explanation`, `severity`, `status`, `reasoning_method`, `uncertainty`, `recommended_review_action` | `UQ (id, investigation_case_id)`, `CK severity`, `uncertainty 0..1` |
| `finding_evidence_links` | `id`, `investigation_case_id`, `finding_id`, `evidence_reference_id`, `link_role` | Composite FKs prevent cross-case links |
| `verification_results` | `id`, `finding_id(FK)`, `verification_method`, `verification_status`, `verification_notes`, `missing_evidence(JSONB)`, `disagreement_details(JSONB)`, `reviewer_type` | `CK reviewer_type IN ('automated_critic','human_reviewer')` |
| `processing_jobs` | `id`, `investigation_case_id(FK nullable)`, `job_type`, `status`, `current_step`, `progress`, `started_at`, `completed_at`, `error_code`, `retry_count`, `idempotency_key(UQ)` | `CK progress 0..100`, `retry>=0` |
| `agent_executions` | `id`, `processing_job_id(FK)`, `agent_name`, `agent_version`, `execution_status`, `provider`, `model_identifier`, `duration_ms NUMERIC(12,3)`, `retry_count`, `error_information` | `CK retry>=0`, `dur>=0` |
| `aws_usage_ledger` | `id`, `operation_id(UQ)`, `idempotency_key(UQ)`, `service_name`, `region`, `model_identifier`, `operation_type`, `input/output_tokens`, `page_count`, `request_count`, `estimated/reserved/actual_cost_usd NUMERIC(14,6)`, `pricing_version`, `currency`, `execution_mode`, `status`, `reconciled_at` | `CK nonneg`, `status`, `execution_mode` |
| `financial_budget_state` | `id(PK)`, `project_budget_usd(<=120)`, `protected_reserve_usd(>=80)`, `out_of_pocket_allowed_usd(=0)`, `suspension_threshold_usd(<=budget)`, `committed_actual_usd`, `active_reserved_usd`, `cloud_execution_enabled`, `live_billing_reconciliation_status` | Singleton policy guard row |
| `audit_events` | `id`, `event_type`, `actor_type`, `actor_reference`, `resource_type`, `resource_id`, `action`, `request_id`, `sanitized_metadata(JSONB)`, `timestamp` | Append-oriented sanitized audit |

## Phase 2A update · 23 December 2026

The Phase 2A head `36a0bb7501d3` follows `f2b5a89ff442`. Both existing public schemas were already current. The three additions are `case_number_sequences` (annual counter), `case_notes` and `case_parcel_references` (both scoped by investigation). Case metadata now includes sandbox provenance, idempotency and archive fields. Audit events link to cases. Versions enforce case-scoped content uniqueness. There are 26 application tables plus Alembic metadata. See [Phase 2A](../handbooks/PHASE_2A_HANDBOOK.md).

Do not replay the historical migration over populated Phase 1C tables without a separate migration plan. Required columns and changed status constraints assume an empty operational baseline. Back up the private evidence directory alongside PostgreSQL.

## Phase 2B · 23 December 2026

Single head `48ac695e0a1e` follows `36a0bb7501d3`. There are 28 application tables plus Alembic. `upload_batches` stores case, request_digest and bounded items. `human_observations` records the human actor, description, review state and paired evidence. Document additions include revision, group_name, review_status, archived_at and archive_reason. Version additions include integrity_status, verification timestamp and replacement_reason. [Technical handbook](../handbooks/PHASE_2B_HANDBOOK.md).
