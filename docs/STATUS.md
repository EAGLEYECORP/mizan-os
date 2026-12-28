# MIZAN OS — STATUS (technically done snapshot, 2026-12-26)

**One-line status:** Technically complete synthetic-data vertical slice and
government handoff package — all 8 sections of `docs/TECHNICAL_DONE.md` satisfied,
plus local-only hardening (retention purge job, offline JWKS loader, encrypted
backups, SBOM, offline extractive assistant). Institutional corpus, identities,
infrastructure and approvals remain BLOCKED.

See `docs/EXECUTIVE_TECHNICAL_SUMMARY.md` for the one-page decision-maker brief,
`docs/TECHNICAL_DONE.md` for the checked 8-section goal list,
`docs/evidence/TECHNICAL_DONE_EVIDENCE.md` for recorded results, and
`docs/BLOCKED.md` for the external register.

## What is done and verified here

| Area | State | Evidence |
|---|---|---|
| Backend API + domain + security + source model | Implemented | `src/mizan_os/`, `docs/API.md`, `docs/openapi.json` (37 paths / 41 operations) |
| Official-source abstraction (ORIENTATION vs VERIFIED_OFFICIAL) | Implemented & tested | `src/mizan_os/domain/sources.py`, `tests/test_sources.py` |
| Independent citation verifier + abstain gates | Implemented & tested | `src/mizan_os/domain/citation_verifier.py`, `tests/test_edge_cases.py` |
| Offline curated/versioned packs (manifest + SHA-256) | Verified & importable | `data/packs/`, `tests/test_sources.py` |
| Offline extractive local assistant (non-generative, grounded, abstains) | Implemented & tested | `src/mizan_os/domain/assistant.py`, `tests/test_assistant.py` |
| Retention purge job (fail-closed, audit-chain safe) | Code half implemented; B-14 legal schedule still BLOCKED | `src/mizan_os/domain/retention.py`, `scripts/purge.py`, `docs/RETENTION.md` |
| Offline JWKS / public-key verifier loader | Implemented & tested | `src/mizan_os/security/jwks.py`, `security/identity.py`, `tests/test_jwks.py` |
| Backup at-rest encryption + HMAC verification | Implemented & tested | `scripts/backup.sh`, `scripts/restore.sh`, `tests/test_backup_encryption.py` |
| SBOM + declarative licence inventory | Generated & tested | `scripts/sbom.py`, `docs/evidence/SBOM.json`, `tests/test_sbom.py` |
| Migrations + seed (SQLite) | Applied, idempotent | `docs/evidence/TEST_REPORT.md` §4 |
| Python tests (incl. 2 live-socket E2E + edge cases) | **81 passed** | `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Frontend tests (workbench + source-model states) | **6 passed** | `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Frontend production build | OK | `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Audit chain verification | `valid=True` | `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Backup / restore (SQLite, plaintext + encrypted) | Checksums + integrity OK | `docs/evidence/TEST_REPORT.md` §5, `tests/test_backup_encryption.py` |
| 50k synthetic benchmark | p50 103.858 / p95 113.532 / p99 116.57 ms, 0 failures | `docs/evidence/benchmark.json` |
| G1 pilot baseline | Reproduced: 8 tests OK, 14/14 eval, 5 sources verified | `docs/evidence/G1_BASELINE.md` |
| Docs: architecture / source positioning / summary / guide / threat / ops | Written & updated | `docs/*.md` |
| Docker Compose + Dockerfile artifacts | Provided, **not executed** | `docs/evidence/COMPOSE.md` |

## Gate status

- **G1 Baseline — PASS** (legacy pilot reproduced; v0.2.0 migration still PENDING).
- **G2 Technical pilot — PASS (synthetic only)** — `docs/evidence/G2_TECHNICAL_PILOT.md`.
- **G3 Supervised métier pilot — NOT STARTED / BLOCKED** — template only.
- **G4 External approvals — NOT OBTAINED / BLOCKED** — template only.
- **G5 Phased rollout — NOT STARTED / BLOCKED** — template only.

## Honest boundaries

- No real Moroccan law, case data, credentials or external runtime network calls.
  All data is labelled `SYNTHETIC / SYNTHÉTIQUE / تركيبية`.
- `MIZAN_AUTH_MODE=dev` here; OIDC needs a provisioned local RSA public key or offline JWKS, SAML fails closed.
- The local assistant is deliberately extractive and offline: no model download, no generation, no legal conclusion, no ranking, no runtime network call, and every excerpt passes the independent citation verifier or abstains.
- Sovereign mode is enforced in-app (socket egress guard); OS-level firewall still required.
- Compose/PostgreSQL, real OCR on real scans, live SSO and external approvals were not exercised here.
- **Not** an approved national system; no compliance, certification, homologation or
  national-readiness claim. LegiMaroc is an official orientation source only;
  it does not resolve B-01.

## Remaining / needs

See `docs/BLOCKED.md` (B-01…B-16) for the full register,
`docs/DOSSIER_SAISINE.md` for the authority submission matrix and cover-letter
template, and `docs/PLAN_GOUVERNEMENT.md` for the government roadmap and
decisions D1–D8.
In short: authorized corpus, institutional identity, integration contracts, DSI
infrastructure (Docker/Postgres/OCR/staging/monitoring/encryption), v0.2.0 source,
and signed G3–G5 evidence. The handoff stops here; those items require the named
external authorities.

## Directory

```
mizan-os/
  README.md                       entry point
  docs/EXECUTIVE_TECHNICAL_SUMMARY.md  one-page decision-maker brief
  docs/DOSSIER_SAISINE.md         authority submission matrix (B-01…B-16 / D1–D8)
  docs/TECHNICAL_DONE.md          checked 8-section goal list
  docs/STATUS.md                  this file
  docs/BLOCKED.md                 blocked register (B-01…B-16)
  docs/PLAN_GOUVERNEMENT.md       government roadmap, decisions, G1–G5, RACI
  docs/ARCHITECTURE.md            system design + official source model
  docs/RISK_REGISTER.md           risk register + residual gaps
  docs/IMPLEMENTATION_PLAN.md     prioritized slices + acceptance criteria
  docs/API.md                     endpoint spec
  docs/THREAT_MODEL.md            scaffold threat assessment
  docs/RETENTION.md               retention/privacy config + purge contract
  docs/USER_GUIDE.md              FR/AR workbench guide
  docs/TESTING.md                 how to run tests
  docs/OPS.md                     offline runbook
  docs/openapi.json               generated spec (37 paths / 41 operations)
  docs/evidence/*                 G1–G5 templates, G3 charter, SBOM + recorded results
  src/mizan_os/                   FastAPI app, domain, security
  data/packs/                     hash-verified offline synthetic packs
  migrations/                     0001_initial (SQLite + Postgres)
  tests/                          81 pytest tests (incl. live-socket E2E + edge cases)
  web/                            React/TS RTL workbench + 6 vitest tests
  scripts/                        migrate/seed/serve/audit/openapi/backup/restore/purge/sbom/benchmark
  Dockerfile, docker-compose.yml, .env.example, requirements.txt
```
