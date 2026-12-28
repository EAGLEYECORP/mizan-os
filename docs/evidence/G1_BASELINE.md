# G1 — Baseline evidence (reproduced, not copied from the audit)

Gate: baseline pilot behaviour confirmed on the real legacy repository.
Legacy path: `../moroccan-justice-assistant/` (left untouched by this work).

| Check | Exact command | Actual result | Status |
|---|---|---|---|
| Unit tests | `python3 -m unittest discover -s tests -v` | `Ran 8 tests in 0.010s` / `OK` | PASS |
| Golden questions | `python3 scripts/eval.py scripts/eval_questions.sample.json` | `14/14 passed` | PASS |
| Source PDF verification | `python3 scripts/verify_sources.py` | `OK: 5 source(s) verified.` | PASS |
| Extraction readiness | `python3 scripts/ingest_sources.py --check` | `READY: extraction can run.` | PASS |
| Corpus validation | `python3 scripts/validate_corpus.py` | `OK: data/corpus.json` / `documents: 14` | PASS |

Commands were run from `moroccan-justice-assistant/` on 2026-12-19. The first eval
attempt used a nonexistent `--questions` flag and failed with
`FileNotFoundError: '--questions'`; the documented positional form above was then
used successfully. This is recorded to keep the evidence honest.

**Limits:** these results reproduce the pilot's reported numbers; they do not prove
the corpus is legally authoritative, that the pilot is production-ready, or that the
v0.2.0 source repository exists. `migration_from_v0_2_0 = PENDING`.
