-- MIZAN OS initial schema (PostgreSQL). Synthetic-data implementation.
-- Full-text search uses a local tsvector index; no external search service.

CREATE TABLE IF NOT EXISTS schema_migrations (
  version TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL,
  checksum TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  display_name TEXT NOT NULL,
  roles_json TEXT NOT NULL,
  jurisdictions_json TEXT NOT NULL DEFAULT '[]',
  chambers_json TEXT NOT NULL DEFAULT '[]',
  clearance TEXT NOT NULL DEFAULT 'standard',
  sealed_grants_json TEXT NOT NULL DEFAULT '[]',
  active INTEGER NOT NULL DEFAULT 1,
  issuer TEXT NOT NULL DEFAULT 'local-dev'
);

CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY,
  title_fr TEXT NOT NULL,
  title_ar TEXT NOT NULL,
  jurisdiction TEXT NOT NULL,
  chamber TEXT NOT NULL,
  case_year INTEGER NOT NULL,
  sealed INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'open',
  sensitivity TEXT NOT NULL DEFAULT 'synthetic',
  description TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cases_jurisdiction ON cases(jurisdiction);
CREATE INDEX IF NOT EXISTS idx_cases_chamber ON cases(jurisdiction, chamber);

CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES cases(id),
  original_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  size_bytes INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  language TEXT NOT NULL,
  source_type TEXT NOT NULL,
  provenance_json TEXT NOT NULL,
  status TEXT NOT NULL,
  ocr_confidence DOUBLE PRECISION,
  page_count INTEGER NOT NULL DEFAULT 0,
  uploaded_by TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  job_id TEXT,
  error TEXT
);
CREATE INDEX IF NOT EXISTS idx_documents_case ON documents(case_id);
CREATE INDEX IF NOT EXISTS idx_documents_sha ON documents(sha256);

CREATE TABLE IF NOT EXISTS doc_pages (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES documents(id),
  page_no INTEGER NOT NULL,
  width INTEGER NOT NULL DEFAULT 0,
  height INTEGER NOT NULL DEFAULT 0,
  image_path TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL DEFAULT '',
  UNIQUE(document_id, page_no)
);

CREATE TABLE IF NOT EXISTS spans (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES documents(id),
  page_no INTEGER NOT NULL,
  x0 INTEGER NOT NULL,
  y0 INTEGER NOT NULL,
  x1 INTEGER NOT NULL,
  y1 INTEGER NOT NULL,
  text TEXT NOT NULL,
  text_sha256 TEXT NOT NULL,
  lang TEXT NOT NULL,
  ocr_confidence DOUBLE PRECISION NOT NULL,
  UNIQUE(document_id, page_no, x0, y0, x1, y1, text_sha256)
);
CREATE INDEX IF NOT EXISTS idx_spans_document ON spans(document_id, page_no);

CREATE TABLE IF NOT EXISTS legal_sources (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  title_fr TEXT NOT NULL,
  title_ar TEXT NOT NULL,
  reference TEXT NOT NULL UNIQUE,
  domain TEXT NOT NULL,
  jurisdiction TEXT NOT NULL DEFAULT 'national-synthetic',
  provenance_json TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  reviewer TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  synthetic INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS legal_versions (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES legal_sources(id),
  version_label TEXT NOT NULL,
  lang TEXT NOT NULL,
  body TEXT NOT NULL,
  body_sha256 TEXT NOT NULL,
  published_on TEXT NOT NULL DEFAULT '',
  effective_from TEXT NOT NULL DEFAULT '',
  effective_to TEXT NOT NULL DEFAULT '',
  repealed_on TEXT NOT NULL DEFAULT '',
  transitional_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'draft',
  reviewer TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT NOT NULL DEFAULT '',
  UNIQUE(source_id, version_label)
);
CREATE INDEX IF NOT EXISTS idx_versions_source ON legal_versions(source_id);

CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES cases(id),
  event_date TEXT NOT NULL,
  precision TEXT NOT NULL DEFAULT 'day',
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  certainty TEXT NOT NULL DEFAULT 'candidate',
  source_span_id TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_case ON events(case_id, event_date);

CREATE TABLE IF NOT EXISTS rules (
  id TEXT NOT NULL,
  version TEXT NOT NULL,
  title_fr TEXT NOT NULL,
  title_ar TEXT NOT NULL,
  description TEXT NOT NULL,
  rule_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  reviewer TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (id, version)
);

CREATE TABLE IF NOT EXISTS review_tickets (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES cases(id),
  kind TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  reason TEXT NOT NULL,
  requested_by TEXT NOT NULL,
  requested_at TEXT NOT NULL,
  reviewer TEXT NOT NULL DEFAULT '',
  decision_note TEXT NOT NULL DEFAULT '',
  decided_at TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_reviews_case ON review_tickets(case_id);

CREATE TABLE IF NOT EXISTS drafts (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES cases(id),
  lang TEXT NOT NULL,
  title TEXT NOT NULL,
  content TEXT NOT NULL,
  claims_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'draft',
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  submitted_at TEXT NOT NULL DEFAULT '',
  approved_by TEXT NOT NULL DEFAULT '',
  approved_at TEXT NOT NULL DEFAULT '',
  exported_at TEXT NOT NULL DEFAULT '',
  export_sha256 TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_drafts_case ON drafts(case_id);

CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  idempotency_key TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 2,
  progress DOUBLE PRECISION NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT '',
  result_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  available_at TEXT NOT NULL,
  worker_id TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, available_at);

CREATE TABLE IF NOT EXISTS audit_events (
  seq BIGSERIAL PRIMARY KEY,
  ts_utc TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  details_json TEXT NOT NULL,
  details_sha256 TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  event_hash TEXT NOT NULL UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_events(actor, ts_utc);

CREATE OR REPLACE FUNCTION mizan_audit_append_only() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'audit_events is append-only';
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS audit_no_update ON audit_events;
CREATE TRIGGER audit_no_update BEFORE UPDATE OR DELETE ON audit_events
  FOR EACH ROW EXECUTE FUNCTION mizan_audit_append_only();

CREATE TABLE IF NOT EXISTS search_entries (
  id BIGSERIAL PRIMARY KEY,
  kind TEXT NOT NULL,
  case_id TEXT NOT NULL DEFAULT '',
  source_id TEXT NOT NULL DEFAULT '',
  version_id TEXT NOT NULL DEFAULT '',
  span_id TEXT NOT NULL DEFAULT '',
  lang TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  body_norm TEXT NOT NULL,
  map_json TEXT NOT NULL DEFAULT '[]',
  ref TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL,
  body_tsv tsvector GENERATED ALWAYS AS (
    to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body_norm, ''))
  ) STORED
);
CREATE INDEX IF NOT EXISTS idx_search_case ON search_entries(case_id);
CREATE INDEX IF NOT EXISTS idx_search_source ON search_entries(source_id);
CREATE INDEX IF NOT EXISTS idx_search_fts ON search_entries USING gin(body_tsv);
