# MIZAN OS — synthetic technical scaffold (v0.2.0-scaffold)

A clean, from-scratch implementation of a FR/AR native-RTL legal document workbench:
three-pane workbench (documents/provenance · chronology+draft · legal-source viewer),
FastAPI backend, SQLite FTS5 local mode and PostgreSQL 16 Compose target, deny-by-default
RBAC+ABAC, deterministic untrusted-content workflows with citation verification and
human approval gates, append-only hash-chained audit, and an in-app sovereign egress
guard.

> **Status:** **technically done** on **clearly labelled synthetic data** (all 8
> sections of [`docs/TECHNICAL_DONE.md`](docs/TECHNICAL_DONE.md)), plus local-only
> hardening: offline RSA/JWKS verification, fail-closed retention purge job,
> AES-256-CBC + HMAC backup encryption, SBOM, and a strictly offline extractive
> local assistant grounded in `VERIFIED_OFFICIAL` versions. Not an approved
> national system. No real law, real case data, credentials or runtime external
> network calls. Handoff boundary: see [`docs/EXECUTIVE_TECHNICAL_SUMMARY.md`](docs/EXECUTIVE_TECHNICAL_SUMMARY.md),
> [`docs/STATUS.md`](docs/STATUS.md) and [`docs/BLOCKED.md`](docs/BLOCKED.md).

## Quick start (local, synthetic)

```bash
cd mizan-os
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/migrate.py
.venv/bin/python scripts/seed.py
cd web && npm install --no-audit --no-fund && npm run build && cd ..
.venv/bin/python scripts/serve.py --port 8000
```

Open `http://127.0.0.1:8000/` and pick a development identity in the top-right
selector. Requests use `-H 'X-Mizan-Dev-User: dev-greffier'` (dev mode only).
Full walkthrough: [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).

## Test / verify

```bash
PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short   # 81 passed
cd web && npm run test                                           # 6 passed
.venv/bin/python scripts/verify_audit.py                         # valid=True
.venv/bin/python scripts/benchmark.py --cases 50000 --queries 200 \
  --report docs/evidence/benchmark.json
```

Recorded outputs: [`docs/evidence/TEST_REPORT.md`](docs/evidence/TEST_REPORT.md)
and [`docs/evidence/TECHNICAL_DONE_EVIDENCE.md`](docs/evidence/TECHNICAL_DONE_EVIDENCE.md).

## Documentation

| Doc | Purpose |
|---|---|
| [`docs/EXECUTIVE_TECHNICAL_SUMMARY.md`](docs/EXECUTIVE_TECHNICAL_SUMMARY.md) | one-page decision-maker technical summary (FR + AR) |
| [`docs/DOSSIER_SAISINE.md`](docs/DOSSIER_SAISINE.md) | authority submission matrix (B-01…B-16 → D1–D8, owner, signed artifact, clearance proof) + cover letter |
| [`docs/evidence/G3_PILOT_CHARTER.md`](docs/evidence/G3_PILOT_CHARTER.md) | G3 pilot entry conditions, session protocol, measurement plan, stop criteria |
| [`docs/TECHNICAL_DONE.md`](docs/TECHNICAL_DONE.md) | checked 8-section technical-completion goal list |
| [`docs/PLAN_GOUVERNEMENT.md`](docs/PLAN_GOUVERNEMENT.md) | government-facing roadmap, decisions D1–D8, G1–G5, RACI, conditional schedule |
| [`docs/STATUS.md`](docs/STATUS.md) | handoff snapshot, gate status, honest boundaries |
| [`docs/BLOCKED.md`](docs/BLOCKED.md) | blocked register (B-01…B-16) + LegiMaroc note |
| [`docs/RISK_REGISTER.md`](docs/RISK_REGISTER.md) | risk register with owners and residual gaps |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | system shape, request lifecycle, controls |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | prioritized slices and acceptance criteria |
| [`docs/API.md`](docs/API.md) / [`docs/openapi.json`](docs/openapi.json) | endpoint spec |
| [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) | scaffold threat assessment |
| [`docs/RETENTION.md`](docs/RETENTION.md) | retention/privacy configuration + fail-closed purge contract |
| [`docs/evidence/SBOM.json`](docs/evidence/SBOM.json) | deterministic SBOM / declarative licence inventory |
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | FR/AR RTL workbench guide |
| [`docs/TESTING.md`](docs/TESTING.md) / [`docs/OPS.md`](docs/OPS.md) | test & offline runbook |
| [`docs/evidence/G1…G5`](docs/evidence/) | baseline evidence, gate templates, blank legal/privacy/security worksheets |

## What is deliberately absent

Real authorized corpus and identities; MAHAKIM/KHADAMAT integration; production
credentials, encryption and monitoring; completed G3/G4/G5 approvals. The legacy
pilot `moroccan-justice-assistant/` was left untouched; migration from v0.2.0 is
`PENDING` because that source repository was not supplied.
