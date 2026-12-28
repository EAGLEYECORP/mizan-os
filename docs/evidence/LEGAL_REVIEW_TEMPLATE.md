# G3/G4 — Legal review evidence template (DAJ) — BLANK BY DESIGN

**Status: NOT REVIEWED. No legal validation exists in this repository.**

Required by the dossier §9 (prompt 9: « préparer les éléments de recette pour la
revue juridique ») and §11. Every field below must be completed and signed by the
competent DAJ reviewers. Do not fill them from the synthetic fixtures.

## 1. Authorized corpus

| Field | To be completed by DAJ |
|---|---|
| Licence / authorization reference and date | `______________________` |
| Official source and version manifest (checksums) | `______________________` |
| Sources approved for ingestion (AR / FR) | `______________________` |
| In-force / consolidation reference (abrogation, transitional provisions) | `______________________` |
| Policy for AR/FR divergences (no arbitrary authoritative translation) | `______________________` |
| OCR-quality and human-review rule for page text | `______________________` |
| Reviewer names and roles | `______________________` |

## 2. Rules and citation checks

- [ ] Procedural rules are versioned, reviewed and explainable: `__________`
- [ ] Each legal claim is bound to an approved source span, version, page and SHA-256: `__________`
- [ ] `ABSTAIN_MISSING_SOURCE` and `REVIEW_REQUIRED` behaviour validated on real texts: `__________`
- [ ] Temporal candidates (publication / effective / repeal / transitional) reviewed, with no definitive legal ruling by the software: `__________`
- [ ] Undetected errors and false positives measured during G3: `__________`
- [ ] Legal corrections converted into tickets and regression tests: `__________`

## 3. Decision

- [ ] Favourable / favourable with conditions / unfavourable (circle or state): `__________`
- Conditions and deadlines: `______________________`

## 4. Signatures (DAJ reviewers — never the software)

- Reviewer 1: `__________` Date: `________`
- Reviewer 2: `__________` Date: `________`
- DAJ authority: `__________` Date: `________`

Until signed, no corpus text may be treated as legally authorized and G4 remains BLOCKED.
