# MIZAN OS — handoff package

This is the handoff boundary. Everything verifiable in the delivery environment was
verified; everything requiring real law, real data, real identities, real
infrastructure or a signature is listed in `docs/BLOCKED.md` and stops here.

## Included

- **Code:** `src/mizan_os/` (FastAPI API, domain: ingestion/jobs/ocr/normalization/
  sources/citation_verifier/retrieval/temporal/workflows/export; security:
  identity/authorization/audit/sovereign), `web/` (React/TS FR/AR RTL workbench +
  5 vitest tests), `migrations/`, `scripts/`.
- **Config & data:** `requirements.txt` (pinned), `pyproject.toml`, `.env.example`,
  `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `data/packs/` (two hash-verified
  synthetic orientation / curated packs).
- **Evidence:** `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` (current 2026-12-24
  results), `TEST_REPORT.md` (2026-12-19 historical log), `benchmark.json`,
  `COMPOSE.md`, `G1_BASELINE.md`, `G2_TECHNICAL_PILOT.md`, templates G3/G4/G5, and
  blank worksheets for legal review, privacy assessment and security audit.
- **Governance docs:** `EXECUTIVE_TECHNICAL_SUMMARY.md` (one-page FR/AR brief),
  `DOSSIER_SAISINE.md` (authority submission matrix B-01…B-16 / D1–D8 with
  clearance proofs and blank cover letter), `evidence/G3_PILOT_CHARTER.md`
  (G3 entry conditions, protocol, measurements, stop criteria),
  `TECHNICAL_DONE.md` (checked 38/38 goal list), `PLAN_GOUVERNEMENT.md` (feuille
  de route pour les autorités, décisions D1–D8, jalons, seuils à convenir,
  responsabilités), `STATUS.md`, `BLOCKED.md`, `RISK_REGISTER.md`,
  `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `API.md`, `THREAT_MODEL.md`,
  `RETENTION.md`, `USER_GUIDE.md`, `TESTING.md`, `OPS.md`, `openapi.json`, `README.md`.

## Verified results (exact, 2026-12-26; baseline 2026-12-24 logged in `TECHNICAL_DONE_EVIDENCE.md`)

- Python: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short -rN` → **81 passed in 29.60s**
  (includes 2 live-socket E2E, 5 source-model tests, 6 edge-case tests, 31 local-hardening
  and offline-assistant tests).
- Frontend: `npm run test` → **6 passed**; `npm run build` → **built in 1.10s**.
- Ops: migrate/seed/audit-verify/OpenAPI all succeeded (`paths=37 | operations=41`,
  audit `valid=True, checked=1`); backup checksums `OK`, SQLite integrity `ok`,
  restore reproduced 4 cases / 3 documents / 1 audit event; `scripts/purge.py --dry-run`
  fails closed while no legal schedule is configured; SBOM generated (10 components).
- Benchmark: 50,000 synthetic cases, 200 queries, p50 **103.858 ms**, p95 **113.532 ms**,
  p99 **116.57 ms**, **0 failures** (hardware in `benchmark.json`).
- G1 baseline reproduced unchanged from `moroccan-justice-assistant/`: 8 tests OK,
  14/14 eval, 5 sources verified, READY extraction, 14 corpus documents.
- Full command log: `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`.

## Received by (to be completed by the receiving authority)

- Technical acceptance (DSI): `__________________` Date: `________`
- Métier acceptance (greffe/magistrat/DAJ): `__________________` Date: `________`
- Security/privacy acceptance (SSI/CNDP): `__________________` Date: `________`
- Steering authority: `__________________` Date: `________`

## Conditions attached to the handoff

1. Do not represent this technically complete scaffold as an approved or production system.
2. Keep all data synthetic until B-01/B-02 are resolved with signed artifacts.
3. Do not remove `MIZAN_SOVEREIGN=1` or introduce runtime external calls.
4. Do not enable any dev identity outside `MIZAN_AUTH_MODE=dev`.
5. Never treat `ORIENTATION` discovery results as legal authority or citable sources.
6. Complete and sign G3 → G4 → G5 in order; no phase may precede its gate.
7. Verify Compose/Postgres, real OCR and SSO in the DSI environment before any pilot.

Full register: `docs/BLOCKED.md`. Snapshot: `docs/STATUS.md`. Goal list: `docs/TECHNICAL_DONE.md`.
