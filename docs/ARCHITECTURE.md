# MIZAN OS — Architecture (technical scaffold, v0.2.0-scaffold)

**Status:** synthetic-data vertical slice. Not an approved national system. No real
law, real case data, institutional credentials, or external integration is included.

## 1. System shape

```
Browser (React/TS, FR/AR, RTL)
  └─ X-Mizan-Dev-User (dev only) or Bearer RS256 (OIDC adapter)
     ↓
FastAPI app (src/mizan_os/api.py)
  ├─ identity     → deny-by-default RBAC + ABAC (security/identity.py, authorization.py)
  ├─ ingestion    → format/size gate → quarantine → local OCR → provenance (domain/ingestion.py)
  ├─ sources      → SourceProvider: ORIENTATION vs VERIFIED_OFFICIAL, offline packs (domain/sources.py)
  ├─ retrieval    → exact reference + FTS5/tsvector (domain/retrieval.py)
  ├─ temporal     → candidate versions + uncertainty (domain/temporal.py)
  ├─ workflows    → deterministic rules + independent citation verification (domain/citation_verifier.py, workflows.py)
  ├─ export       → human approval gate only (domain/export.py)
  ├─ jobs         → bounded, idempotent, retry-limited (domain/jobs.py)
  ├─ audit        → append-only hash chain + file anchor (security/audit.py)
  └─ sovereign    → egress guard, no runtime network (security/sovereign.py)
     ↓
SQLite + FTS5 (local pilot)  |  PostgreSQL 16 + tsvector (Compose, unverified here)
```

The public normative corpus (`legal_sources`, `legal_versions`) is stored in the
same database but is logically separated from nominative case data: it requires an
explicit approval workflow before it can be indexed, and corpus writes are limited
to `daj_reviewer`. Case content is only returned to principals whose jurisdiction,
chamber, case and sealed grants match.

## 1.1 Official source model — orientation is not authority

`domain/sources.py` defines a `SourceProvider` protocol with two distinct classes:

| Class | Meaning | `authoritative` | `citation_eligible` | Verification status |
|---|---|---|---|---|
| `ORIENTATION` | Discovery hits in the style of LegiMaroc / SGG full-text search: OCR page text, no in-force status, no bulk licence | `False` | `False` | `UNVERIFIED_ORIENTATION` |
| `VERIFIED_OFFICIAL` | Authorized, versioned, reviewed source from a licensed offline pack or approved corpus workflow | `True` | `True` | `REVIEWED_APPROVED` |

Every search hit and citation object carries `source_system`, `source_class`,
`version_date`, `retrieval_method`, `verification_status` and `citation_eligible`.
`/api/sources/providers` exposes the class contract; `/api/orientation/search`
returns discovery results that are **never** inserted into `legal_sources` and
**never** become citable; `/api/sources` lists only `VERIFIED_OFFICIAL` sources;
`/api/corpus/sources` and `/api/corpus/versions/{version_id}/approve` reject
orientation material. An orientation citation attempt hard-abstains with
`ABSTAIN_ORIENTATION_NOT_AUTHORITY` / `ORIENTATION_RESULT_NOT_LEGAL_AUTHORITY`,
and review tickets containing it cannot be approved.

Offline curated/versioned packs live under `data/packs/<pack>/` with a
`manifest.json` (pack id, source system, class, synthetic flag, entries with
version dates and SHA-256) plus a SHA-256 for every listed file. `verify_pack()`
checks the manifest hash and each file hash before `/api/packs/import` will
create `VERIFIED_OFFICIAL` sources (`daj_reviewer` only). Two synthetic packs
ship for demonstration: `orientation_synthetic` (`ORIENTATION`) and
`curated_synthetic` (`VERIFIED_OFFICIAL`). Both are labelled synthetic and are
**not** Moroccan law.

**Positioning vs LegiMaroc.** LegiMaroc (`https://www.sgg.gov.ma/legimaroc`, checked
2026-12-24) is the SGG's official orientation portal to the Bulletin officiel:
useful for discovery, but its page text is error-prone OCR, it gives no in-force
or consolidated-version status, and no bulk reuse licence was found. MIZAN OS is
therefore positioned as a **complementary private/operational workbench** that
consumes only licensed, curated, versioned official exports once DAJ/SGG authorize
them — not as a competitor to or a re-publication of LegiMaroc, and not as a source
of legal authority itself. B-01 remains BLOCKED.

## 2. Request lifecycle

1. `current_principal()` resolves identity from the configured adapter. Dev header
   is hard-refused outside `MIZAN_AUTH_MODE=dev`; OIDC verifies a locally provisioned
   RS256 public key with issuer/audience/sub and attribute matching; SAML fails closed.
2. Every data endpoint calls `guard(principal, action, resource)`; unknown actions
   deny. Case-scoped actions check jurisdiction/chamber/sealed attributes.
3. Domain services operate on a request-scoped SQLAlchemy `Session`. Writes call
   `audit.record()` with identifiers and hashes only, never document text.
4. The API commits explicitly at the end of each mutating endpoint.

## 3. Document pipeline

- Upload checks extension, MIME, magic bytes and size (`MIZAN_MAX_UPLOAD_BYTES`).
  Rejected files are refused with HTTP 400; accepted files go to `quarantine`.
- SHA-256 is computed over the exact original bytes; original filename is sanitized.
- Provenance JSON records origin, uploader, timestamp, case, extraction backend and
  the synthetic flag. No external service receives the bytes.
- OCR jobs are bounded by `MIZAN_MAX_JOBS_PER_RUN` and `MIZAN_MAX_JOB_ATTEMPTS`,
  keyed by an idempotency hash of (case, sha256, backend). Re-upload of the same
  bytes returns the existing document (`duplicate: true`) and creates no new job.
- The local OCR adapter uses Tesseract with `fra,ara`; if the binary/languages are
  missing it raises `OCRUnavailableError`, the document becomes `ocr_failed` and the
  job records the real error. There is no silent fallback to a model or cloud API.
- Synthetic OCR is available only with `MIZAN_ALLOW_SYNTHETIC_OCR=1` and is labelled
  as a fixture, not a language model.
- Low-confidence spans (< 0.6) set `ocr_low_conf`; missing words are never guessed.
- Spans keep page number, bounding box, original text, SHA-256 and confidence.
  Normalized text is an index-only projection with an offset map back to the original.

## 4. Retrieval and temporal logic

- Exact reference search matches an approved `reference` or `reference/version`.
- Full-text search uses FTS5 `bm25` (SQLite) or `tsvector` rank (Postgres). Query
  terms are tokenized from untrusted input and quoted; FTS operators are not passed
  through. Results are filtered by `visible_case_ids()` before being returned.
- Arabic normalization folds hamza/ya/alef variants, ta-marbuta and tatweel and
  strips diacritics while preserving an index-to-original-offset map. Snippets are
  taken from the original text.
- Temporal candidates compare publication, effective-from, effective-to, repeal and
  transitional notes with the fact date. Overlapping, open-ended or transitional
  versions are returned as `possible_candidate` with explicit uncertainty codes;
  the system does not choose which version applies.

## 5. Controlled workflows

`inventory`, `chronology`, `contradictions`, `checklist` and `draft` are
deterministic rule evaluations over stored data. Document content is treated as
untrusted data: it is copied into outputs verbatim, never interpreted as commands.

Each legal claim must cite an approved source/version, optionally a span in the
same case, an exact quote, a hash and a fact date. An independent verifier checks:

- source and version approval;
- span existence in the case and hash equality;
- quote support after normalization;
- temporal candidacy for the fact date.

Outcomes are `VERIFIED` (structural support only), `REVIEW_REQUIRED`,
`ABSTAIN_MISSING_SOURCE` or `ABSTAIN_ORIENTATION_NOT_AUTHORITY`. The independent
verifier lives in `domain/citation_verifier.py` and is re-exported from
`domain/workflows.py`. Citation existence is explicitly **not** legal correctness.
A draft enters `review`; a different authorized human must approve it; drafts with
any non-`VERIFIED` citation cannot be approved. Export is possible only for an
approved draft whose citations are all `VERIFIED`, and requires elevated clearance.
The export includes source system, class, version date, retrieval method,
verification status, provenance, the review ticket, the recorded approver, a
SHA-256 and a synthetic-data disclaimer.

## 6. Security and audit

- Deny-by-default RBAC (`ACTION_ROLES`) plus ABAC on jurisdiction, chamber, case and
  sealed grants. `admin_tech` has no content access; `auditor` has no content access.
- The sovereign guard patches `socket` DNS/connect calls to allow only loopback, the
  configured DB host and explicitly listed internal hosts. It is installed at app
  creation when `MIZAN_SOVEREIGN=1` and removable only in test teardown.
- Audit rows are append-only (SQLite triggers block UPDATE/DELETE), hash-chained as
  `sha256(prev_hash|ts_utc|actor|action|resource_type|resource_id|details_sha256)`,
  timestamped in UTC, and independently anchored to a local JSON file. A chain alone
  does not make a log inviolable; the anchor and access controls are separate controls.
- Logs and audit details contain identifiers and hashes, not document content or
  secrets. No secrets live in the repository.

## 7. Deployment

`docker-compose.yml` describes Postgres 16, a one-shot migrate/seed service and the
API, on an internal-only network with a file-based secret. The Dockerfile builds the
React app and serves it from the API's static mount. **Compose was not executed**
in the delivery environment (no Docker daemon); see `docs/evidence/COMPOSE.md`.

## 8. Known limits

- No real authorized legal corpus, real case files, institutional IdP metadata or
  MAHAKIM/KHADAMAT contract is present.
- No OCR language model is bundled; Tesseract packages must be staged offline.
- Retention enforcement, encrypted-at-rest storage, key rotation, monitoring stack,
  DPIA/CNDP and security homologation are not implemented or signed.
- The v0.2.0 source repository was not supplied; migration from it is `PENDING`.
- Benchmark numbers are hardware-specific and are not a capacity guarantee.
