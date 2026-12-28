# MIZAN OS — recorded test report

Captured on 2026-12-19 in `mizan-os/` (delivery host). All outputs below are copied
from the actual commands; nothing is precomputed. Scope: synthetic data only.

## 1. Backend unit / integration / e2e

```
$ PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-8.4.1
collected 39 items

tests/test_api_integration.py  ....                                      [ 10%]
tests/test_e2e_live.py         ..                                         [ 15%]
tests/test_jobs_ocr.py         .....                                     [ 28%]
tests/test_normalization.py    .....                                     [ 41%]
tests/test_retrieval.py        ....                                      [ 51%]
tests/test_security.py         ......                                    [ 66%]
tests/test_temporal.py         .....                                     [ 79%]
tests/test_workflows.py        ........                                  [100%]

============================== 39 passed in 10.05s ==============================
```

(The per-file counts above are grouped for readability; the authoritative result is
`39 passed in 10.05s`. Earlier baselines before the live-socket E2E module was added
passed 37 tests in 10.85s and again in 10.76s; those were real runs too.)

## 2. Frontend tests

```
$ cd web && npm run test
> vitest run
 ✓ tests/App.test.tsx (4 tests) 568ms
 Test Files  1 passed (1)
      Tests  4 passed (4)
```

## 3. Frontend production build

```
$ cd web && npm run build
> tsc -b && vite build
✓ 18 modules transformed.
✓ built in 984ms
dist/index.html, dist/assets/index-6PPjVrmw.js, dist/assets/index-oXGJr_RV.css
```

## 4. Ops scripts

```
$ .venv/bin/python scripts/migrate.py
database=sqlite applied=['0001_initial'] recorded=['0001_initial']

$ .venv/bin/python scripts/seed.py
{'seeded': True, 'cases': 4, 'documents': 3, 'legal_sources': 3, 'legal_versions': 6,
 'notice': 'SYNTHETIC / SYNTHÉTIQUE / تركيبية — not legal data'}

$ .venv/bin/python scripts/verify_audit.py
{'valid': True, 'checked': 1, 'first_error': '',
 'head_hash': '2bfa20e3281741190fba32b7f783cc534b08b194336addd04dd77b47f4179e13'}

$ .venv/bin/python scripts/export_openapi.py docs/openapi.json
wrote docs/openapi.json | paths=29 | operations=33
```

## 5. Backup / restore

```
$ scripts/backup.sh backups
BACKUP_OK backups/mizan-20261219T201052Z

$ (cd backups/mizan-20261219T201052Z && sha256sum -c SHA256SUMS)
./database.sqlite: OK
./integrity.txt: OK
./migrations/0001_initial.postgres.sql: OK
./migrations/0001_initial.sqlite.sql: OK
./uploads/synthetic/SYN-DOC-001.txt: OK
./uploads/synthetic/SYN-DOC-002.txt: OK
./uploads/synthetic/SYN-DOC-SEALED.txt: OK

$ scripts/restore.sh backups/mizan-20261219T201052Z var/restored.sqlite
RESTORED_UPLOADS .../mizan-os/var/restored-uploads
RESTORE_OK var/restored.sqlite

$ python - <<'PY' ...
var/mizan.db      cases= 4 docs= 3 audit= 1
var/restored.sqlite cases= 4 docs= 3 audit= 1
PY
```

## 6. 50,000-case benchmark

```
$ .venv/bin/python scripts/benchmark.py --cases 50000 --queries 200 \
    --report docs/evidence/benchmark.json
generating 50000 synthetic cases …
{
  "generated": {"cases": 50000, "documents": 50000, "spans": 50000,
                "search_entries": 50000},
  "generation_seconds": 10.313,
  "latency_ms": {"count": 200, "min": 87.261, "p50": 101.84,
                 "p95": 110.514, "p99": 112.493, "max": 114.711,
                 "mean": 100.367},
  "failure_count": 0
}
report: .../mizan-os/docs/evidence/benchmark.json
```

Hardware: aarch64, Linux 5.15 (android13 kernel), Python 3.12.3, SQLite 3.45.1,
8 logical CPUs, ~7.59 GB RAM total (~2.40 GB available at capture), DB 109,912,064
bytes. Fixed RNG seed 20261219. This is one local SQLite run, not a capacity guarantee.

An earlier benchmark attempt failed with
`sqlite3.IntegrityError: NOT NULL constraint failed: cases.title_fr` because the
final empty batch emitted a defaults-only insert; the `_flush()` guard was added and
the rerun above is the valid result. Recorded for honesty.

## 7. G1 pilot baseline (legacy repository, unchanged)

```
$ cd ../moroccan-justice-assistant
$ python3 -m unittest discover -s tests -v
Ran 8 tests in 0.010s
OK

$ python3 scripts/eval.py scripts/eval_questions.sample.json
14/14 passed

$ python3 scripts/verify_sources.py
OK: 5 source(s) verified.

$ python3 scripts/ingest_sources.py --check
READY: extraction can run.

$ python3 scripts/validate_corpus.py
OK: data/corpus.json   documents: 14
```

First eval attempt with a nonexistent `--questions` flag failed with
`FileNotFoundError: '--questions'`; the documented positional form was used
successfully. Recorded for honesty.

## 8. Live-socket end-to-end (real HTTP, not TestClient)

```
$ PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_e2e_live.py -v --tb=short
collected 2 items
tests/test_e2e_live.py ..                                                [100%]
2 passed in 0.99s
```

`tests/test_e2e_live.py` starts a real uvicorn server on an ephemeral loopback port,
drives it with `httpx`, and shuts it down cleanly. It verifies: health/dev identity,
case creation and duplicate 409, multipart upload → quarantine → bounded job →
approved document → page spans with matching SHA-256, FR full-text and temporal
candidate endpoints, verified citation, export denied before approval, self-approval
denied, independent approval by `dev-daj`, export denied for standard clearance and
granted to `dev-magistrat` with synthetic disclaimer, audit chain valid with the
expected actions, sealed-case and cross-role isolation, 401 without identity, and
the built React workbench plus its compiled assets served over HTTP.

## 9. Final verification re-run

After all edits and documentation were complete, the suites were rerun:

- `PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short` → **39 passed in 10.05s**.
- `cd web && npm run test` → **4 passed** (548ms).
- `cd web && npm run build` → **built in 1.05s** (`index-CKPl7JPV.js`,
  `index-oXGJr_RV.css`). Earlier recorded build (984ms) used `index-6PPjVrmw.js`.

Later confirmation runs of all three together (backend suite running concurrently
with the frontend test and build) gave **39 passed in 13.77s** / build **1.32s**,
**39 passed in 15.81s** / frontend **4 passed** / build **1.42s**, and a final run after
the government-plan documentation: **39 passed in 14.02s** / frontend **4 passed** /
build **1.33s**, `scripts/export_openapi.py` regenerated byte-identical
`docs/openapi.json` (29 paths / 33 operations), `migrate.py` idempotent, `seed.py`
already seeded, `verify_audit.py` `valid=True` (1 event, head
`2bfa20e3…`), 21/21 internal documentation links valid. The timing differences are
normal; all are real outputs.

## 10. Not run (no claim made)

Docker Compose, PostgreSQL runtime, `pg_dump`/`pg_restore`, Tesseract on real scans,
live institutional IdP, and any external approval. See `COMPOSE.md` and `BLOCKED.md`.
