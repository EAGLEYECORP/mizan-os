# MIZAN OS — Technically Done Checklist

**Scope:** software, documentation and engineering evidence only. No institutional approvals,
real corpus licences or production infrastructure are claimed here. All data is labelled
`SYNTHETIC / SYNTHÉTIQUE / تركيبية`. See `BLOCKED.md` for the external register and
`PLAN_GOUVERNEMENT.md` for decisions D1–D8.

**Updated:** 2026-12-26 · **Progress:** 38 / 38 checked — **technically done** on synthetic data
(+ local-only hardening & offline extractive assistant, §9 of the evidence file) ·
**Evidence:** `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` · **One-page brief:** `docs/EXECUTIVE_TECHNICAL_SUMMARY.md`

---

## 1. Core Workbench Complete

- [x] Three-pane workbench fully functional (documents/provenance · chronology/draft · legal source viewer)
- [x] Bilingual (FR/AR) + RTL support polished and consistent
- [x] Document ingestion → OCR → normalization → retrieval pipeline stable on synthetic + sample data
- [x] Temporal/version awareness for legal texts working end-to-end

## 2. Official Source Integration Architecture

- [x] Clean `SourceProvider` abstraction implemented
- [x] Explicit distinction between `ORIENTATION` (LegiMaroc-style search hits) and `VERIFIED_OFFICIAL` (authorized, versioned, reviewed source)
- [x] Citation objects always carry: source system, version/date, retrieval method, verification status
- [x] Support for offline curated/versioned document packs (national library style) with manifest + hash
- [x] No path that treats orientation results as final legal authority

## 3. Citation Verification & Safety Gates

- [x] Independent citation verifier (source/version approval, span hash, quote support, fact date)
- [x] Mandatory abstain codes (`ABSTAIN_MISSING_SOURCE`, `REVIEW_REQUIRED`, etc.) working
- [x] Human approval gate required before any export
- [x] Separation of duties on export (technical enforcement)
- [x] Zero invented references possible in the tested flows

## 4. Security & Sovereignty Controls

- [x] Deny-by-default RBAC + ABAC fully enforced
- [x] Append-only hash-chained audit log verified
- [x] Sovereign egress guard active and tested
- [x] No external network calls in sovereign mode
- [x] Audit verification script and endpoint reliable

## 5. Evaluation & Evidence Package

- [x] Full automated test suite green (backend + frontend)
- [x] Realistic synthetic benchmark (scale + latency) recorded
- [x] Edge-case suite covering: missing source, version mismatch, low OCR confidence, unauthorized access, export without approval
- [x] Backup / restore verified
- [x] Clear evidence folder ready for institutional review

## 6. Operator Experience

- [x] Clear visual states for: verified / orientation / abstain / needs review
- [x] Operator can easily see why a citation is blocked or requires human review
- [x] Export package includes full provenance and approval record
- [x] Dev identity selector + realistic role simulation for demos

## 7. Documentation & Positioning

- [x] Architecture updated with official source integration model
- [x] Explicit positioning vs LegiMaroc (complementary workbench, not competitor)
- [x] Updated STATUS / BLOCKED / PLAN_GOUVERNEMENT reflecting technical completion
- [x] One-page executive technical summary for decision-makers
- [x] Operator guide + threat model still accurate

## 8. Packaging & Reproducibility

- [x] Clean local run path (SQLite)
- [x] Docker Compose path ready (even if not fully exercised)
- [x] All scripts (migrate, seed, serve, verify_audit, benchmark) working
- [x] OpenAPI up to date
- [x] Reproducible test + benchmark commands documented

---

## Success Criteria

| Criterion | Target | Where verified |
|---|---|---|
| Core flows | All main user journeys work end-to-end on synthetic data | `tests/test_e2e_live.py`, `docs/evidence/G2_TECHNICAL_PILOT.md` |
| Safety properties | Citation inventing impossible; unauthorized access blocked; export gated | `tests/test_workflows.py`, `tests/test_edge_cases.py`, `tests/test_security.py` |
| Source model | Orientation vs Verified clearly separated and enforced | `src/mizan_os/domain/sources.py`, `tests/test_sources.py` |
| Tests | Full suite green + edge cases covered | **81 Python passed, 6 frontend passed**; `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Evidence | Benchmark + audit + backup results recorded | **50k cases, p50 103.858 ms, 0 failures**; `docs/evidence/benchmark.json`, `docs/evidence/TECHNICAL_DONE_EVIDENCE.md` |
| Positioning | Documents clearly state relationship to LegiMaroc / official sources | `docs/ARCHITECTURE.md` §1.1, `docs/EXECUTIVE_TECHNICAL_SUMMARY.md` |
| Handoff quality | A new technical team can run and evaluate it without the original author | `README.md`, `docs/TESTING.md`, `docs/OPS.md` |

## Explicitly Out of Scope (unchanged)

Real Moroccan legal corpus licence · live institutional SSO · real OCR accuracy on production scans ·
MAHAKIM / KHADAMAT integration · DPIA / SSI / DAJ-CSPJ approvals · production deployment.
These remain blocked in `docs/BLOCKED.md` (B-01…B-16) until the named external authorities act.
The authority submission matrix and G3 pilot charter are in `docs/DOSSIER_SAISINE.md`
and `docs/evidence/G3_PILOT_CHARTER.md`; both are blank by design.
