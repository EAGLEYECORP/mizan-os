# G2 — Technical pilot evidence (synthetic vertical slice)

Gate: a runnable local slice with a complete synthetic case workflow.

## Implemented and actually run

| Slice | Evidence | Result |
|---|---|---|
| Local app boots, migrations + seed | `scripts/migrate.py`, `scripts/seed.py` | `applied=['0001_initial']`; 4 cases / 3 documents / 3 sources / 6 versions |
| Health/auth/search/audit smoke | FastAPI `TestClient` | `status=ok`, auth 200, 2 visible cases, 3 search hits, audit `valid=True`, admin 403 |
| Backend tests | `PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short -rN` | **50 passed in 22.99s** (incl. 2 live-socket E2E, source model, edge cases) |
| Frontend tests | `npm run test` (web/) | **5 passed** |
| Frontend build | `npm run build` (web/) | TypeScript + Vite build OK (1.01s) |
| OpenAPI | `python scripts/export_openapi.py docs/openapi.json` | `paths=33 | operations=37` |
| Audit verification | `python scripts/verify_audit.py` | `valid=True, checked=1` |
| Backup/restore | `scripts/backup.sh` then `scripts/restore.sh` | all SHA-256 OK, integrity `ok`, 4/3/1 rows restored |
| 50k benchmark | `scripts/benchmark.py --cases 50000 --queries 200` | 50,000 cases, p50 103.858 ms, p95 113.532 ms, p99 116.57 ms, 0 failures |

Historical 2026-12-19 run (39 Python / 4 frontend / 29 paths / p50 101.84 ms):
[`TEST_REPORT.md`](TEST_REPORT.md). Current 2026-12-24 run:
[`TECHNICAL_DONE_EVIDENCE.md`](TECHNICAL_DONE_EVIDENCE.md). Detailed method and
hardware: [`benchmark.json`](benchmark.json).

## Behaviours demonstrated by tests

- FR/AR RTL workbench with three resizable panes and keyboard access.
- Upload → quarantine → local OCR → spans with SHA-256, page and coordinates.
- Missing OCR binary fails visibly (`ocr_failed`, real error text), no cloud fallback.
- Exact and full-text bilingual retrieval with access filtering and Arabic offsets.
- Temporal candidates with explicit uncertainty; no automatic legal choice.
- Citation verification with `VERIFIED` / `REVIEW_REQUIRED` / `ABSTAIN_MISSING_SOURCE` /
  `ABSTAIN_ORIENTATION_NOT_AUTHORITY`; orientation hits are never citable.
- Hash-verified offline packs (`ORIENTATION` vs `VERIFIED_OFFICIAL`).
- Human approval, separation of duties, elevated clearance for export.
- Deny-by-default RBAC/ABAC, sealed isolation, local OIDC verification, SAML fail-closed.
- Append-only hash chain detects tampering; sovereign guard blocks external DNS.

## Not demonstrated here

PostgreSQL runtime, Docker Compose, institutional SSO, real corpus, real scans,
OS-level encryption/egress controls and any external approval. These are not claimed
as passed. G2 is a **technical** gate only; no métier validation has occurred.
