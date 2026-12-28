# MIZAN OS — Evidence for "Technically Done"

Recorded on **2026-12-24** in `mizan-os/` (delivery host), with a **2026-12-26**
addendum in §9 for locally addable hardening and the offline assistant. Every command
below was executed; outputs are copied from the terminal, not precomputed. Scope:
**synthetic data only** (`SYNTHETIC / SYNTHÉTIQUE / تركيبية`). Institutional blockers
B-01…B-16 and decisions D1–D8 remain open — see `docs/BLOCKED.md`.

Checklist: `docs/TECHNICAL_DONE.md` · One-page brief: `docs/EXECUTIVE_TECHNICAL_SUMMARY.md`.

---

## 1. Core Workbench Complete

```
$ PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short -rN
..................................................                       [100%]
50 passed in 22.99s
```

- `tests/test_e2e_live.py` (2 tests) drives a real uvicorn server over TCP: case
  creation, upload → OCR → spans, search/temporal, citation verification, review
  and export gates, audit verification, sealed/role isolation, 401 without identity,
  and static workbench assets.
- `tests/test_normalization.py`, `test_retrieval.py`, `test_temporal.py` cover
  FR/AR bilingual search, Arabic normalized offsets, and temporal candidate
  versions with explicit uncertainty.
- `tests/test_jobs_ocr.py` covers ingestion → OCR → normalization, idempotency,
  visible `ocr_failed` on a missing binary, and `ocr_low_conf` flagging.
- Three-pane RTL workbench verified by `web/tests/App.test.tsx` and
  `web/tests/SourceStates.test.tsx`; see §6.

## 2. Official Source Integration Architecture

- `src/mizan_os/domain/sources.py`: `SourceProvider` Protocol,
  `OrientationProvider`, `VerifiedOfficialProvider`, `SourceDescriptor`,
  `verify_pack`, `pack_in_dir`, `descriptor_from_row`, `source_class_of`,
  `provider_summary`, `import_verified_pack`.
- `ORIENTATION` (`authoritative=False`, `citation_eligible=False`,
  `UNVERIFIED_ORIENTATION`) vs `VERIFIED_OFFICIAL` (`REVIEWED_APPROVED`).
- `schemas.py`: `SearchHit` and `CitationOut` carry `source_system`,
  `source_class`, `version_date`, `retrieval_method`, `verification_status`,
  `citation_eligible`.
- API endpoints: `/api/sources/providers`, `/api/orientation/search`,
  `/api/packs/verify`, `/api/packs/import`; `/api/sources` excludes orientation;
  `/api/corpus/sources` and `/api/corpus/versions/{version_id}/approve` reject it.
- Offline packs verified:

```
$ PYTHONPATH=src:. .venv/bin/python -c "from mizan_os.domain import sources; ..."
orientation_synthetic SYN-PACK-ORIENT-001 SYNTHETIC_LEGIMAROC_STYLE_ORIENTATION ORIENTATION \
  3b1953559feefeadef0f80fd618ab63c538460205f7aaf1a66979abf8dfbca94 (2 entries)
curated_synthetic    SYN-PACK-CURATED-001 SYNTHETIC_NATIONAL_LIBRARY_PACK VERIFIED_OFFICIAL \
  ab5e22756d493ca08264fbe1c13aaabed2cf4b9bbb5ea4b5b160fb657cdfe2b9 (2 entries)
```

- `tests/test_sources.py` (5 tests): provider separation, orientation search
  never creates citation authority, manifest + every-file hash verification and
  tamper/path-traversal rejection, curated pack import with full citation fields,
  orientation never approvable or citable.
- Positioning vs LegiMaroc: `docs/ARCHITECTURE.md` §1.1, `docs/BLOCKED.md` B-01,
  `docs/PLAN_GOUVERNEMENT.md` §4, `docs/EXECUTIVE_TECHNICAL_SUMMARY.md`.

## 3. Citation Verification & Safety Gates

- Independent verifier: `src/mizan_os/domain/citation_verifier.py`; re-exported
  from `domain/workflows.py` for compatibility. Abstain codes include
  `ABSTAIN_MISSING_SOURCE`, `ABSTAIN_ORIENTATION_NOT_AUTHORITY`,
  `REVIEW_REQUIRED`, `ABSTAIN_ORIENTATION`, etc.
- `workflows.decide_review` blocks approval unless **every** citation is `VERIFIED`.
- `tests/test_edge_cases.py` (6 tests): missing source, version mismatch (wrong
  source / hash mismatch / no candidate for fact date), low OCR confidence,
  unauthorized access, export without approval (draft → submitted → rejected →
  approved with separation of duties), zero invented references (4 fabricated
  claims, all abstain and unapprovable).

## 4. Security & Sovereignty Controls

- `tests/test_security.py` (6 tests): deny-by-default RBAC+ABAC, dev identity
  hard-refused outside `MIZAN_AUTH_MODE=dev`, local RS256 OIDC, SAML fail-closed,
  audit tamper detection, sovereign egress block.
- `tests/test_edge_cases.py::test_edge_unauthorized_access_is_denied` confirms
  cross-jurisdiction, sealed-case, audit-read and pack-import denials.
- Audit chain verification on the local database:

```
$ .venv/bin/python scripts/verify_audit.py
{'valid': True, 'checked': 1, 'first_error': '',
 'head_hash': '2bfa20e3281741190fba32b7f783cc534b08b194336addd04dd77b47f4179e13'}
```

- `GET /api/audit/verify` and `scripts/verify_audit.py` both exercised by the
  test suite. No external network calls in sovereign mode.

## 5. Evaluation & Evidence Package

- Full backend suite: **50 passed in 22.99s** (§1).
- Frontend suite: **5 passed**, production build OK (§6).
- Edge cases: `tests/test_edge_cases.py` (§3).
- Benchmark, refreshed on 2026-12-24:

```
$ .venv/bin/python scripts/benchmark.py --cases 50000 --queries 200 --report docs/evidence/benchmark.json
generating 50000 synthetic cases …
{
  "generated": {"cases": 50000, "documents": 50000, "spans": 50000, "search_entries": 50000},
  "generation_seconds": 10.311,
  "latency_ms": {"count": 200, "min": 87.79, "p50": 103.858, "p95": 113.532,
                 "p99": 116.57, "max": 138.466, "mean": 102.593},
  "failure_count": 0
}
report: .../mizan-os/docs/evidence/benchmark.json
```

- Backup / restore (SQLite):

```
$ scripts/backup.sh backups
BACKUP_OK backups/mizan-20261224T203319Z
$ (cd backups/mizan-20261224T203319Z && sha256sum -c SHA256SUMS)
./database.sqlite: OK
./integrity.txt: OK
./migrations/0001_initial.postgres.sql: OK
./migrations/0001_initial.sqlite.sql: OK
./uploads/synthetic/SYN-DOC-001.txt: OK
./uploads/synthetic/SYN-DOC-002.txt: OK
./uploads/synthetic/SYN-DOC-SEALED.txt: OK
$ scripts/restore.sh backups/mizan-20261224T203319Z var/restored2.sqlite
...
RESTORE_OK var/restored2.sqlite
# sqlite3 check restored DB: cases 4, documents 3, audit_events 1, integrity ok
```

- Historical 2026-12-19 evidence remains in `docs/evidence/TEST_REPORT.md`
  (including G1 baseline in `G1_BASELINE.md`). Evidence folder contents:
  `TEST_REPORT.md`, `TECHNICAL_DONE_EVIDENCE.md`, `G1_BASELINE.md`,
  `G2_TECHNICAL_PILOT.md`, `G3_METIER_PILOT_TEMPLATE.md`,
  `G4_EXTERNAL_APPROVALS_TEMPLATE.md`, `G5_ROLLOUT_TEMPLATE.md`,
  `LEGAL_REVIEW_TEMPLATE.md`, `PRIVACY_ASSESSMENT_TEMPLATE.md`,
  `SECURITY_AUDIT_TEMPLATE.md`, `COMPOSE.md`, `benchmark.json`.

## 6. Operator Experience

```
$ (cd web && npm run test)
 ✓ tests/SourceStates.test.tsx (1 test) 477ms
   ✓ source model visual states > shows orientation results and explains blocked citations without authority
 ✓ tests/App.test.tsx (4 tests) 668ms
 Test Files  2 passed (2)
      Tests  5 passed (5)

$ (cd web && npm run build)
vite v5.4.19 building for production...
✓ 33 modules transformed.
dist/index.html                   0.48 kB │ gzip:  0.34 kB
dist/assets/index-p3Tjwt5O.css    5.54 kB │ gzip:  1.65 kB
dist/assets/index-HoN1plcT.js   178.19 kB │ gzip: 57.20 kB
✓ built in 1.01s
```

- `web/src/App.tsx`, `api.ts`, `types.ts`, `i18n.ts`, `styles.css`: colour-coded
  verified / orientation / abstain / needs-review states, FR/AR explanation of
  every blocked-citation reason, amber orientation search + "test an orientation
  citation" demo, pack verification/import controls, export package with
  provenance + review ticket + approver, and a live role-simulation panel next to
  the dev identity selector.
- `web/tests/SourceStates.test.tsx` asserts orientation results, abstention,
  blocked-reason explanation, and curated pack class display.

## 7. Documentation & Positioning

- `docs/ARCHITECTURE.md` §1.1 (official source model + LegiMaroc complementary
  positioning), §5 (independent verifier + export provenance).
- `docs/STATUS.md`, `docs/BLOCKED.md`, `docs/PLAN_GOUVERNEMENT.md` updated to the
  technically-done boundary without claiming institutional completion.
- `docs/EXECUTIVE_TECHNICAL_SUMMARY.md` — one-page FR + AR decision-maker brief.
- `docs/USER_GUIDE.md`, `docs/THREAT_MODEL.md`, `docs/API.md`, `docs/TESTING.md`,
  `README.md` updated to match the implemented UI, endpoints and numbers.

## 8. Packaging & Reproducibility

```
$ .venv/bin/python scripts/migrate.py
database=sqlite applied=[] recorded=['0001_initial']
$ .venv/bin/python scripts/seed.py
{'seeded': False, 'reason': 'already seeded', 'notice': 'SYNTHETIC / SYNTHÉTIQUE / تركيبية — not legal data'}
$ .venv/bin/python scripts/export_openapi.py docs/openapi.json
wrote docs/openapi.json | paths=33 | operations=37
```

- Clean SQLite local path documented in `README.md` and `docs/OPS.md`.
- `Dockerfile` and `docker-compose.yml` ready but **not executed** here (no Docker
  daemon; B-04, `docs/evidence/COMPOSE.md`).
- `scripts/`: `migrate.py`, `seed.py`, `serve.py`, `verify_audit.py`,
  `export_openapi.py`, `backup.sh`, `restore.sh`, `benchmark.py` — all exercised.
- Reproducible commands: `docs/TESTING.md`, `README.md`.

---

## 9. Addendum (2026-12-26) — local hardening + offline extractive assistant

All additions run strictly offline on synthetic data; none lifts an institutional
blocker (B-02 and B-14 remain BLOCKED pending signed IdP artifacts and an approved
legal retention schedule).

Full suites after all additions:

```
$ PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short -rN
........................................................................ [ 88%]
.........                                                                [100%]
81 passed in 29.60s

$ (cd web && npm run test && npm run build)
 Test Files  2 passed (2)
      Tests  6 passed (6)
✓ built in 1.10s

$ PYTHONPATH=src:. .venv/bin/python scripts/export_openapi.py docs/openapi.json
wrote docs/openapi.json | paths=37 | operations=41
$ .venv/bin/python scripts/verify_audit.py
{'valid': True, 'checked': 1, 'first_error': '',
 'head_hash': '2bfa20e3281741190fba32b7f783cc534b08b194336addd04dd77b47f4179e13'}
# internal Markdown links: 30, broken: 0
```

New test suites (31 tests):

```
$ PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_backup_encryption.py \
    tests/test_assistant.py tests/test_retention.py tests/test_jwks.py tests/test_sbom.py -v -rN
tests/test_backup_encryption.py ....                                     [ 12%]
tests/test_assistant.py .........                                        [ 41%]
tests/test_retention.py ......                                           [ 61%]
tests/test_jwks.py .........                                            [ 90%]
tests/test_sbom.py ...                                                   [100%]
============================== 31 passed in 6.59s ==============================
```

- **Offline JWKS / public-key verifier** (`security/jwks.py`, `security/identity.py`,
  `config.py` `MIZAN_OIDC_JWKS_PATH`): local RSA-only JWKS/PEM loading, rejects
  private/EC keys, no runtime network fetch. `tests/test_jwks.py` (9 tests).
- **Fail-closed retention purge** (`domain/retention.py`, `scripts/purge.py`,
  `/api/retention/status`, `/api/retention/purge`, `authorization.py`): verifies the
  audit chain before/after, FK-safe deletion of expired cases only, strictly in-scope
  upload paths, never touches `audit_events`, `legal_sources`, `legal_versions` or
  `users`, dry-run is zero-write. Recorded refusal with default config:

```
$ PYTHONPATH=src:. .venv/bin/python scripts/purge.py --dry-run
{"ok": false, "error": "Refused: no approved legal schedule (case_days <= 0). Set an explicit positive schedule before purge.", "dry_run": true}
```

- **Backup encryption** (`scripts/backup.sh`, `scripts/restore.sh`,
  `MIZAN_BACKUP_ENCRYPTION=off|optional|required`, `MIZAN_BACKUP_KEY_FILE`):
  AES-256-CBC + PBKDF2 + HMAC-SHA256, private temp decrypt, wrong key fails closed;
  plaintext behavior preserved when off/no key. `tests/test_backup_encryption.py`
  (4 tests).
- **SBOM** (`scripts/sbom.py`, `docs/evidence/SBOM.json`): deterministic inventory of
  10 pinned components with declarative licences (`unknown_licenses: []`); not a
  licence approval. `tests/test_sbom.py` (3 tests).

```
$ PYTHONPATH=src:. .venv/bin/python scripts/sbom.py docs/evidence/SBOM.json
Wrote SBOM with 10 components to .../mizan-os/docs/evidence/SBOM.json
```

- **Offline extractive assistant** (`domain/assistant.py`, `schemas.py`, `api.py`,
  `web/src/App.tsx`): provider fixed to `synthetic-extractive`; selects verbatim
  excerpts from approved `VERIFIED_OFFICIAL` versions only and requires every excerpt
  to pass the independent citation verifier. Abstain codes
  `ABSTAIN_FACT_DATE_REQUIRED`, `ABSTAIN_MISSING_SOURCE`,
  `ABSTAIN_ORIENTATION_NOT_AUTHORITY`, `REVIEW_REQUIRED`; requires `fact_date` and
  human review; FR/AR disclaimer on every response; `assistant.query` RBAC action.
  `tests/test_assistant.py` (9 tests) includes a socket monkeypatch asserting zero
  network calls. `ANSWERED` means structural support only, never legal correctness
  or export authority.

---

## Explicitly not claimed

No real Moroccan legal corpus or licence, no real case data or credentials, no
live institutional SSO, no MAHAKIM/KHADAMAT integration, no real OCR accuracy
measurement, no Docker/PostgreSQL execution, no DPIA/SSI/DAJ-CSPJ approval,
no production deployment, no compliance/certification/national-readiness claim.
