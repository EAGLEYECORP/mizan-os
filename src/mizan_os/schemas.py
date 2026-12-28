"""Typed API schemas (request and response contracts)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Identifier = str


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PrincipalOut(BaseModel):
    id: str
    display_name: str
    roles: list[str]
    jurisdictions: list[str]
    chambers: list[str]
    clearance: str
    sealed_grants: list[str]
    issuer: str
    auth_mode: str


class CaseCreate(BaseModel):
    id: Identifier
    title_fr: str = Field(min_length=1, max_length=200)
    title_ar: str = Field(min_length=1, max_length=200)
    jurisdiction: str = Field(min_length=1, max_length=100)
    chamber: str = Field(min_length=1, max_length=100)
    case_year: int = Field(ge=1900, le=2200)
    sealed: bool = False
    description: str = ""
    external_system: str = Field(default="", max_length=60)    # e.g. mahakim (linkage only)
    external_case_id: str = Field(default="", max_length=120)  # source-of-truth case number
    case_type: str = Field(default="general", max_length=60)
    priority: Literal["normal", "high", "urgent"] = "normal"
    assigned_to: str = Field(default="", max_length=120)


class CaseOut(ORMModel):
    id: str
    title_fr: str
    title_ar: str
    jurisdiction: str
    chamber: str
    case_year: int
    sealed: int
    status: str
    sensitivity: str
    description: str
    external_system: str = ""
    external_case_id: str = ""
    case_type: str = "general"
    priority: str = "normal"
    assigned_to: str = ""
    created_by: str
    created_at: str


class DocumentOut(ORMModel):
    id: str
    case_id: str
    original_name: str
    mime_type: str
    size_bytes: int
    sha256: str
    language: str
    source_type: str
    provenance: dict[str, Any]
    status: str
    ocr_confidence: float | None
    page_count: int
    uploaded_by: str
    uploaded_at: str
    job_id: str | None
    error: str | None


class PageOut(ORMModel):
    id: str
    document_id: str
    page_no: int
    width: int
    height: int
    text: str


class SpanOut(ORMModel):
    id: str
    document_id: str
    page_no: int
    x0: int
    y0: int
    x1: int
    y1: int
    text: str
    text_sha256: str
    lang: str
    ocr_confidence: float


class JobOut(ORMModel):
    id: str
    idempotency_key: str
    kind: str
    status: str
    attempts: int
    max_attempts: int
    progress: float
    error: str
    result: dict[str, Any]
    created_at: str
    updated_at: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    lang: Literal["fr", "ar", "auto"] = "auto"
    case_id: str | None = None
    limit: int = Field(default=20, ge=1, le=100)


class SearchHit(BaseModel):
    id: str
    kind: Literal["public_corpus", "private_case"]
    case_id: str
    source_id: str
    version_id: str
    span_id: str
    lang: str
    title: str
    snippet: str
    reference: str
    sha256: str
    score: float
    match_type: Literal["exact_reference", "full_text"]
    source_system: str = ""
    source_class: Literal["ORIENTATION", "VERIFIED_OFFICIAL", "PRIVATE_CASE"] = "VERIFIED_OFFICIAL"
    version_date: str = ""
    retrieval_method: str = ""
    verification_status: str = ""
    citation_eligible: bool = False


class EventCreate(BaseModel):
    id: Identifier
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    precision: Literal["day", "month", "year", "unknown"] = "day"
    title: str = Field(min_length=1, max_length=300)
    description: str = ""
    certainty: Literal["candidate", "reviewed", "contested"] = "candidate"
    source_span_id: str | None = None


class EventUpdate(BaseModel):
    event_date: str | None = None
    precision: Literal["day", "month", "year", "unknown"] | None = None
    title: str | None = None
    description: str | None = None
    certainty: Literal["candidate", "reviewed", "contested"] | None = None
    source_span_id: str | None = None


class EventOut(ORMModel):
    id: str
    case_id: str
    event_date: str
    precision: str
    title: str
    description: str
    certainty: str
    source_span_id: str | None
    created_by: str
    created_at: str
    updated_at: str


class ClaimIn(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=2000)
    source_id: str
    version_id: str
    span_id: str | None = None
    quote: str = ""
    sha256: str = ""
    fact_date: str = ""
    domain: Literal["substantive", "procedure", "transitional"] = "procedure"


class CitationOut(BaseModel):
    claim_id: str
    status: Literal[
        "VERIFIED", "ABSTAIN_MISSING_SOURCE", "ABSTAIN_ORIENTATION_NOT_AUTHORITY", "REVIEW_REQUIRED"
    ]
    reasons: list[str]
    source_id: str
    version_id: str
    span_id: str
    reference: str
    page_no: int | None = None
    sha256_prefix: str = ""
    quote_in_span: bool = False
    temporal_status: str = ""
    source_system: str = ""
    source_class: Literal["ORIENTATION", "VERIFIED_OFFICIAL"] = "VERIFIED_OFFICIAL"
    version_date: str = ""
    retrieval_method: str = ""
    verification_status: str = ""
    citation_eligible: bool = False


class WorkflowResult(BaseModel):
    workflow: str
    case_id: str
    status: str
    generated_by: str = "deterministic-rules-v1"
    items: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[CitationOut] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DraftCreate(BaseModel):
    id: Identifier
    lang: Literal["fr", "ar"] = "fr"
    title: str = Field(min_length=1, max_length=200)
    claims: list[ClaimIn] = Field(default_factory=list)


class DraftOut(ORMModel):
    id: str
    case_id: str
    lang: str
    title: str
    content: str
    claims: list[dict[str, Any]]
    status: str
    created_by: str
    created_at: str
    submitted_at: str
    approved_by: str
    approved_at: str
    exported_at: str
    export_sha256: str


class ReviewDecision(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(min_length=3, max_length=2000)


class ReviewTicketOut(ORMModel):
    id: str
    case_id: str
    kind: str
    status: str
    reason: str
    requested_by: str
    requested_at: str
    reviewer: str
    decision_note: str
    decided_at: str


class ExportOut(BaseModel):
    draft_id: str
    case_id: str
    format: str
    sha256: str
    bytes: int
    content: str
    approved_by: str
    disclaimer: str


class SourceCreate(BaseModel):
    id: Identifier
    kind: str = "text"
    title_fr: str
    title_ar: str
    reference: str
    domain: Literal["substantive", "procedure", "transitional"]
    provenance: dict[str, Any]
    synthetic: bool = True


class VersionCreate(BaseModel):
    id: Identifier
    source_id: str
    version_label: str
    lang: Literal["fr", "ar"]
    body: str = Field(min_length=1)
    published_on: str
    effective_from: str = ""
    effective_to: str = ""
    repealed_on: str = ""
    transitional: list[str] = Field(default_factory=list)


class TemporalCandidateOut(BaseModel):
    version_id: str
    version_label: str
    source_id: str
    reference: str
    lang: str
    status: Literal["applicable_candidate", "possible_candidate", "excluded"]
    uncertainty: list[str]
    effective_from: str
    effective_to: str
    body_preview: str


class AuditEventOut(BaseModel):
    seq: int
    ts_utc: str
    actor: str
    action: str
    resource_type: str
    resource_id: str
    details_sha256: str
    prev_hash: str
    event_hash: str


class AuditVerification(BaseModel):
    valid: bool
    checked: int
    first_error: str = ""
    head_hash: str = ""


class AnchorOut(BaseModel):
    anchored: bool
    path: str
    head_hash: str
    count: int
    ts_utc: str


class StatsOut(BaseModel):
    cases: int
    documents: int
    legal_sources: int
    legal_versions: int
    events: int
    drafts: int
    audit_events: int
    synthetic_only: bool = True
    note: str = "Aggregated technical counters only; no ranking of magistrates or staff."


class ErrorOut(BaseModel):
    error: str
    detail: str = ""
    code: str = ""


class ProviderOut(BaseModel):
    source_system: str
    source_class: Literal["ORIENTATION", "VERIFIED_OFFICIAL"]
    authoritative: bool
    citation_eligible: bool
    note: str


class SourceDescriptorOut(BaseModel):
    source_system: str
    source_class: Literal["ORIENTATION", "VERIFIED_OFFICIAL"]
    source_id: str
    version_id: str
    version_label: str
    reference: str
    version_date: str
    retrieval_method: str
    verification_status: str
    citation_eligible: bool
    sha256: str = ""
    title: str = ""
    snippet: str = ""


class OrientationSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    lang: Literal["fr", "ar", "auto"] = "auto"
    limit: int = Field(default=20, ge=1, le=100)


class PackRequest(BaseModel):
    pack: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class PackVerificationOut(BaseModel):
    pack_id: str
    source_system: str
    source_class: Literal["ORIENTATION", "VERIFIED_OFFICIAL"]
    synthetic: bool
    manifest_sha256: str
    files_verified: int
    citation_eligible: bool
    disclaimer: str = ""


class AssistantRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    lang: Literal["fr", "ar", "auto"] = "auto"
    fact_date: str = ""
    limit: int = Field(default=3, ge=1, le=8)


class AssistantCitationOut(CitationOut):
    quote: str = ""


class AssistantOut(BaseModel):
    status: Literal[
        "ANSWERED", "ABSTAIN_MISSING_SOURCE", "ABSTAIN_ORIENTATION_NOT_AUTHORITY",
        "ABSTAIN_FACT_DATE_REQUIRED", "REVIEW_REQUIRED"
    ]
    answer: str
    lang: str
    provider: str
    generated: bool = False
    offline: bool = True
    citations: list[AssistantCitationOut] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    disclaimer: str


class RetentionPurgeRequest(BaseModel):
    dry_run: bool = True
    case_days: int | None = Field(default=None, ge=0)
    audit_days: int | None = Field(default=None, ge=0)
