export interface DatasetSummary {
  dataset_name: string;
  dataset_version: string;
  manifest_version: string;
  total_documents: number;
  total_cases: number;
  states: string[];
  state_distribution: Record<string, number>;
  document_type_distribution: Record<string, number>;
  language_distribution: Record<string, number>;
  integrity_status: string;
  verified_files: number;
  originals_preserved_in_place: boolean;
  research_mode_enabled: boolean;
}

export interface PublicDocument {
  document_id: string;
  dataset_version: string;
  case_id: string;
  original_filename: string;
  state: string;
  district: string | null;
  taluk_or_tehsil: string | null;
  village: string | null;
  jurisdiction: string | null;
  document_type: string;
  document_subtype: string | null;
  document_title: string | null;
  issuing_authority: string | null;
  issue_date: string | null;
  primary_language: string;
  secondary_languages: string[];
  script: string[];
  file_format: string;
  mime_type: string;
  file_size_bytes: number;
  image_width: number | null;
  image_height: number | null;
  page_count: number;
  checksum_sha256: string;
  synthetic_status: boolean;
  approval_status: string;
  processing_status: string;
  preview_url: string;
  thumbnail_url: string;
}

export interface DatasetDocumentsResponse {
  total: number;
  offset: number;
  limit: number;
  documents: PublicDocument[];
}

export interface CaseRecord {
  case_id: string;
  case_title: string;
  state: string;
  district: string | null;
  locality: string | null;
  domain: string;
  synthetic_status: boolean;
  document_ids: string[];
  document_count: number;
  dataset_version: string;
  annotation_status: string;
  validation_status: string;
  review_status: string;
}

export interface CaseRegistryResponse {
  registry_version: string;
  dataset_version: string;
  total_cases: number;
  states_represented: string[];
  cases: CaseRecord[];
}

export interface ValidationFinding {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  document_id: string | null;
  case_id: string | null;
}

export interface IntegrityReport {
  dataset_version: string;
  manifest_version: string;
  validated_at_utc: string;
  status: "valid" | "warnings" | "failed";
  total_documents: number;
  verified_files: number;
  missing_files: number;
  hash_mismatches: number;
  duplicate_document_ids: number;
  duplicate_file_hashes: number;
  corrupted_images: number;
  invalid_references: number;
  cross_split_duplicates: number;
  error_count: number;
  warning_count: number;
  info_count: number;
  findings: ValidationFinding[];
  note: string;
}

export interface NormalizedBoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface EvidenceReference {
  evidence_id: string;
  dataset_version: string;
  case_id: string;
  document_id: string;
  page_number: number;
  field_id: string | null;
  raw_text: string | null;
  source_image_checksum: string;
  bounding_box: NormalizedBoundingBox | null;
  coordinate_system: string;
  extraction_method: string;
  confidence: number | null;
  verification_status: string;
}

export interface FieldAnnotation {
  field_id: string;
  document_id: string;
  field_name: string;
  raw_value: string | null;
  normalized_value: string | null;
  data_type: string;
  original_language: string | null;
  page_number: number;
  bounding_box: NormalizedBoundingBox | null;
  evidence_text: string | null;
  annotation_source: string;
  annotation_method: string;
  verification_status: string;
  reviewer: string | null;
  reviewed_at: string | null;
  notes: string | null;
}

export interface DocumentAnnotation {
  annotation_version: string;
  dataset_version: string;
  document_id: string;
  case_id: string;
  document_classification: string;
  document_language: string[];
  overall_status: string;
  missing_fields: string[];
  uncertain_fields: string[];
  fields: FieldAnnotation[];
  evidence_references: EvidenceReference[];
  updated_at_utc: string;
  notes: string | null;
}

export interface AnnotationSummary {
  total_documents: number;
  by_status: Record<string, number>;
  human_verified_count: number;
  requires_review_count: number;
  candidate_discrepancy_count: number;
  confirmed_discrepancy_count: number;
  documents: Array<{
    document_id: string;
    case_id: string;
    overall_status: string;
    field_count: number;
    evidence_count: number;
    missing_fields: string[];
    uncertain_fields: string[];
  }>;
}

export interface DiscrepancyCandidate {
  discrepancy_id: string;
  case_id: string;
  discrepancy_type: string;
  taxonomy_label: string;
  nature: string;
  involved_document_ids: string[];
  observed_values: Record<string, unknown>;
  expected_relationship: string;
  explanation: string;
  severity_annotation: string;
  verification_status: string;
  ambiguity_notes: string | null;
  recommended_review_action: string;
}

export interface DiscrepanciesResponse {
  annotation_version: string;
  dataset_version: string;
  taxonomy: Record<string, string>;
  total: number;
  candidates: DiscrepancyCandidate[];
}
