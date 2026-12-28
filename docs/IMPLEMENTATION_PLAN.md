# MIZAN OS — prioritized implementation plan and acceptance criteria

Companion to `docs/STATUS.md`, `docs/ARCHITECTURE.md` and the government-facing
`docs/PLAN_GOUVERNEMENT.md` (roadmap, decisions D1–D8, RACI, risk register
`docs/RISK_REGISTER.md`). Derived from the supplied dossier
(`MIZAN_OS_Dossier_Conception.pdf` / `mizan_dossier.txt`), prompts 1 and 10:
inventory, baseline, plan with acceptance criteria, then three vertical slices, keeping
the application runnable after each.

## Discovery assumptions (recorded, not hidden)

- v0.2.0 source repository absent → clean scaffold; `migration_from_v0_2_0 = pending`.
- Legacy pilot (`../moroccan-justice-assistant/`) preserved unchanged; its baseline was
  reproduced before any new code was judged (`docs/evidence/G1_BASELINE.md`).
- Delivery host: aarch64 Linux, Python 3.12.3, SQLite 3.45.1, Node 20 toolchain.
  Docker/CLI, PostgreSQL client/server and Tesseract language data are absent.
- No real corpus, identity provider, integration contract, hardware sizing or approvals.
  Synthetic-only fixtures labelled `SYNTHETIC / SYNTHÉTIQUE / تركيبية`.

## Slice 1 — complete local synthetic case workflow (priority 1, DONE)

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Runnable FR/AR three-pane workbench, native RTL, keyboard access, loading/error/empty states | MET | `web/src/App.tsx`, `web/tests/App.test.tsx` + `SourceStates.test.tsx` (6 passed) |
| Case creation with authorized upload, provenance, SHA-256, quarantine | MET | `tests/test_jobs_ocr.py`, `tests/test_e2e_live.py` |
| Local OCR adapter fails visibly when binary/languages absent; no invented text; low confidence flagged | MET | `test_missing_local_ocr_model_fails_visibly`, `test_low_confidence_is_flagged_not_inferred` |
| Bounded, idempotent jobs with retry, progress and failure isolation | MET | `src/mizan_os/domain/jobs.py`, `test_upload_ocr_search_and_idempotent_jobs` |
| Search, timeline editing, citation inspection, draft review/export all reachable with no dead buttons | MET | `tests/test_e2e_live.py` (real HTTP), `docs/API.md` |
| OpenAPI + typed schemas + migrations applied idempotently | MET | `docs/openapi.json` (29 paths/33 operations), `test_migrations_and_seed_are_idempotent` |

## Slice 2 — retrieval, temporal and controlled workflows (priority 2, DONE)

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Exact reference + bilingual full-text, ABAC filter before results | MET | `tests/test_retrieval.py` (FR/AR, jurisdiction, sealed, injection) |
| Arabic normalization preserves original offsets; snippets use source text | MET | `tests/test_normalization.py` |
| Publication/effective/repeal/transitional modelling; candidate versions with explicit uncertainty, no legal ruling | MET | `tests/test_temporal.py`, `SYN-SRC-AMB-003` overlap fixture |
| Corpus ingestion needs provenance + reviewer approval before indexing | MET | `test_corpus_ingestion_requires_provenance_and_reviewer_approval` |
| Deterministic inventory/chronology/contradictions/checklist/draft; untrusted content; versioned explainable rules | MET | `src/mizan_os/domain/workflows.py`, `tests/test_workflows.py` |
| Independent verification of span/hash/version/support; `ABSTAIN_MISSING_SOURCE` / `REVIEW_REQUIRED` | MET | `test_missing_source_returns_abstain`, `test_hash_mismatch_is_abstention`, `test_quote_not_supported_requires_review` |
| Human approval, separation of duties, elevated clearance for export, review history preserved | MET | `test_export_requires_human_approval_and_separation_of_duties` |
| Zero invented references in tests; no external legal data | MET | synthetic fixtures only; `docs/evidence/TEST_REPORT.md` |

## Slice 3 — security and operational hardening (priority 3, DONE within scaffold)

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Deny-by-default at every endpoint and query; RBAC + jurisdiction/chamber/case; sealed isolation | MET | `tests/test_security.py`, `tests/test_e2e_live.py` |
| Institutional SSO adapter + dev-only local identity, no production bypass | MET | `test_oidc_adapter_verifies_local_signed_token_and_refuses_dev_header`, `test_saml_adapter_fails_closed` |
| Append-only hash-chained UTC audit, independent anchor interface, verification, minimized details | MET | `test_audit_chain_detects_tampering_and_anchor_records_head`, `test_audit_details_minimize_personal_data` |
| No runtime external network in sovereign mode; no secrets in repo | MET | `test_sovereign_mode_blocks_external_dns_and_connections`; source grep found only `urllib.parse` |
| Health checks, migrations, seed, backup/restore scripts, offline runbook | MET (SQLite) | `docs/OPS.md`, `docs/evidence/TEST_REPORT.md` §5 |
| Docker Compose health/migrations/seed/backup-restore | NOT RUN — BLOCKED B-04 | no Docker/PostgreSQL in delivery host; `docs/evidence/COMPOSE.md` |
| Monitoring stack and alerting | CONTRACT ONLY — BLOCKED B-13 | metric/log contract in `docs/OPS.md`; no Prometheus/Grafana bundled |
| 50,000 synthetic cases benchmark with hardware, p50/p95/p99, failures | MET | `docs/evidence/benchmark.json` |

## Gate sequence (from the dossier)

G1 baseline reproduced → G2 technical pilot (this package) → G3 supervised métier pilot
(template) → G4 external approvals (template) → G5 phased rollout (template). G3–G5
require real professionals, signed external evidence and infrastructure; see
`docs/BLOCKED.md`. No compliance, certification or national-readiness claim is made.

## Next command after handoff (for the receiving DSI, once unblocked)

```bash
# In an environment with Docker + an internal image/package mirror:
cd mizan-os && docker compose config && docker compose up -d --build \
  && curl -fsS http://127.0.0.1:8000/api/health
```

Until B-01…B-16 are satisfied by their named authorities, the next step is external,
not a further code task.
