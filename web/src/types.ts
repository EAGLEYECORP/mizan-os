export interface Principal {
  id: string;
  display_name: string;
  roles: string[];
  jurisdictions: string[];
  chambers: string[];
  clearance: string;
  sealed_grants: string[];
  issuer: string;
  auth_mode: string;
}

export interface Case {
  id: string;
  title_fr: string;
  title_ar: string;
  jurisdiction: string;
  chamber: string;
  sealed: number;
  sensitivity: string;
  description: string;
  external_system: string;
  external_case_id: string;
  case_type: string;
  priority: string;
  assigned_to: string;
}

export interface Doc {
  id: string;
  case_id: string;
  original_name: string;
  sha256: string;
  status: string;
  ocr_confidence: number | null;
  page_count: number;
  error: string | null;
  provenance: Record<string, unknown>;
}

export interface Span {
  id: string;
  page_no: number;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  text: string;
  text_sha256: string;
  ocr_confidence: number;
}

export interface CaseEvent {
  id: string;
  case_id: string;
  event_date: string;
  precision: string;
  title: string;
  description: string;
  certainty: string;
  source_span_id: string | null;
}

export interface SourceMeta {
  source_system: string;
  source_class: 'ORIENTATION' | 'VERIFIED_OFFICIAL' | 'PRIVATE_CASE';
  version_date: string;
  retrieval_method: string;
  verification_status: string;
  citation_eligible: boolean;
}

export interface Hit extends SourceMeta {
  id: string;
  kind: string;
  case_id: string;
  source_id: string;
  version_id: string;
  span_id: string;
  title: string;
  snippet: string;
  reference: string;
  score: number;
  match_type: string;
  sha256: string;
}

export interface SourceDescriptor extends Omit<SourceMeta, 'source_class'> {
  source_class: 'ORIENTATION' | 'VERIFIED_OFFICIAL';
  source_id: string;
  version_id: string;
  version_label: string;
  reference: string;
  sha256: string;
  title: string;
  snippet: string;
}

export interface Provider {
  source_system: string;
  source_class: 'ORIENTATION' | 'VERIFIED_OFFICIAL';
  authoritative: boolean;
  citation_eligible: boolean;
  note: string;
}

export interface PackVerification {
  pack_id: string;
  source_system: string;
  source_class: 'ORIENTATION' | 'VERIFIED_OFFICIAL';
  synthetic: boolean;
  manifest_sha256: string;
  files_verified: number;
  citation_eligible: boolean;
  disclaimer: string;
}

export interface Citation extends SourceMeta {
  claim_id: string;
  status: string;
  reasons: string[];
  source_id: string;
  version_id: string;
  span_id: string;
  reference: string;
  page_no: number | null;
  sha256_prefix: string;
  quote_in_span: boolean;
  temporal_status: string;
}

export interface WorkflowResult {
  workflow: string;
  case_id: string;
  status: string;
  items: Record<string, unknown>[];
  citations: Citation[];
  warnings: string[];
}

export interface Draft {
  id: string;
  case_id: string;
  title: string;
  content: string;
  status: string;
  approved_by: string;
  claims: { citation: Citation }[];
}

export interface Version {
  id: string;
  source_id: string;
  version_label: string;
  lang: string;
  body: string;
  effective_from: string;
  effective_to: string;
  repealed_on: string;
  status: string;
}

export interface TemporalCandidate {
  version_id: string;
  version_label: string;
  reference: string;
  status: string;
  uncertainty: string[];
  effective_from: string;
  effective_to: string;
  body_preview: string;
}

export interface AssistantAnswer {
  status: 'ANSWERED' | 'ABSTAIN_MISSING_SOURCE' | 'ABSTAIN_ORIENTATION_NOT_AUTHORITY' | 'ABSTAIN_FACT_DATE_REQUIRED' | 'REVIEW_REQUIRED';
  answer: string;
  lang: string;
  provider: string;
  generated: boolean;
  offline: boolean;
  citations: (Citation & { quote: string })[];
  reasons: string[];
  disclaimer: string;
}

export interface AssistantCapabilities {
  provider: string;
  offline: boolean;
  generative: boolean;
  external_calls: boolean;
  autonomous: boolean;
  allowed_source_class: string;
  verifier: string;
  citation_policy: string;
  data_label: string;
  disclaimer_fr: string;
  disclaimer_ar: string;
  limits: string[];
}

export interface Impact {
  synthetic_only: boolean;
  no_personal_ranking: boolean;
  note: string;
  backlog: Record<string, number>;
  by_case_type: { case_type: string; n: number }[];
  by_priority: { priority: string; n: number }[];
  controls: { audit_chain_valid: boolean | null; human_review_required: boolean; sovereign_mode: boolean };
}

export interface RetentionStatus {
  enabled: boolean;
  case_days: number;
  audit_days: number;
  backup_days: number;
  candidates: Record<string, number>;
  warnings: string[];
  note: string;
}

export interface RetentionPurgeReport {
  dry_run: boolean;
  deleted: Record<string, number>;
  files_removed: number;
  audit_chain_valid: boolean;
  warnings: string[];
  policy: Record<string, number>;
  disclaimer: string;
}
