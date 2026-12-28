# User guide — synthetic workbench only

This interface demonstrates a document workflow on **clearly labelled synthetic
data**. It is not an approved judicial system and produces no legal decision.

## Opening the app

1. `npm run build` in `web/` (once), then `python scripts/serve.py` from `mizan-os/`.
2. Open `http://127.0.0.1:8000/`. The banner always reads
   `SYNTHETIC / SYNTHÉTIQUE / تركيبية`.
3. Choose a development identity from the top-right selector. This selector is a
   development-only feature and is rejected in institutional auth modes. The
   **Simulation de rôle** panel immediately shows the selected principal's roles,
   jurisdictions, chambers, clearance, sealed grants and four live capability
   badges (can review / can export / corpus write / read audit), so a demo can
   switch roles and see the effect.
   - `dev-greffier` — normal file work, cannot approve/export.
   - `dev-magistrat` — can read and export (elevated clearance).
   - `dev-juriste` — can prepare drafts.
   - `dev-juriste-sealed` — has the synthetic sealed-case grant.
   - `dev-juriste-other` — another jurisdiction, for isolation checks.
   - `dev-daj` — corpus approval, pack import and review decisions.
   - `dev-auditor` — audit verification only, no case content.
   - `dev-admin` — technical admin with no content access.
   - `dev-operator` — runs OCR jobs only.
4. Use `FR` / `ع` to switch language; Arabic changes the whole page direction to RTL.

## Keyboard

- `Ctrl+K` focuses search; `Enter` searches.
- `Ctrl+1`, `Ctrl+2`, `Ctrl+3` focus the three panes (documents, drafting, sources).
- `Tab` moves through controls; a skip link reaches the workbench.
- Drag the separator between panes to resize them.

## Three-pane workflow

**Left — Pièces & provenance.** Pick a case, see its documents, SHA-256 prefix, OCR
confidence, provenance origin and any error. Import a `.txt/.md/.pdf/.png/.jpg/.tif`
file; it enters quarantine. Click `Exécuter les jobs OCR` to process pending jobs,
then reopen the document to see page-level spans with coordinates and hashes. Click
a span to copy its id, hash and exact text into the draft claim form.

**Centre — Chronologie & rédaction.** Run `inventory`, `chronology`,
`contradictions` or `checklist` to see deterministic candidates. Divergences are
candidates, never established facts. Edit an event by clicking it and changing the
date/title. To prepare a note, fill the source id, version id, span id, exact quote
and fact date, then `Créer le projet`. Each citation shows a colour-coded visual
state — **verified** (`VERIFIED`, structural support only), **orientation**
(`ORIENTATION — non autorité`), **abstain** (`ABSTAIN_MISSING_SOURCE`,
`ABSTAIN_ORIENTATION_NOT_AUTHORITY`) or **needs review** (`REVIEW_REQUIRED`) —
together with the source system, source class, version date, retrieval method and
verification status. The **Pourquoi cette citation est bloquée** panel explains
each machine reason code in FR/AR (e.g. `SOURCE_NOT_APPROVED_OR_MISSING`,
`VERSION_NOT_APPROVED_OR_MISSING`, `SPAN_HASH_MISMATCH`,
`QUOTE_NOT_SUPPORTED_BY_SPAN`, `OCR_LOW_CONF_HUMAN_REVIEW`,
`ORIENTATION_RESULT_NOT_LEGAL_AUTHORITY`, `NO_CANDIDATE_FOR_FACT_DATE`).
Drafts with any non-`VERIFIED` citation cannot be approved or exported. Submit
the draft for review; a different person (`dev-daj` or `dev-magistrat`) must
approve it. Only then, with elevated clearance (`dev-magistrat`), can the export
button be used. The **Export avec provenance et dossier d'approbation** block
shows the exported text with the source system/class/method/verification status,
provenance, review ticket and recorded approver, a SHA-256 and the synthetic
disclaimer.

**Right — Textes & versions.** Search in French or Arabic; exact references and
full-text hits are distinct. Click a case hit to switch case/document, or a corpus
hit to load its source in the viewer. Set a fact date and click
`Versions applicables candidates`: the engine lists candidates with uncertainty
codes such as `OVERLAPPING_CANDIDATE_VERSIONS`, `OPEN_ENDED_INTERVAL`,
`TRANSITIONAL_PROVISION_REVIEW` or `REPEALED_BEFORE_FACT_DATE`. It does not decide
which version legally applies. The citation inspector shows the verified hash,
version, page and temporal status.

**Orientation vs verified sources.** Below search, a distinct amber
`ORIENTATION — non autorité` box runs `Recherche d’orientation (découverte)`
against a labelled synthetic discovery pack (LegiMaroc-style). Results are for
finding leads only; `Tester une citation d’orientation` demonstrates that any
attempt to cite them hard-abstains with `ABSTAIN_ORIENTATION_NOT_AUTHORITY` and
the operator sees the full explanation. The **Packs hors ligne** panel verifies a
pack's `manifest.json` and every file SHA-256 (`Vérifier pack orientation`,
`Vérifier pack curaté`) and allows `dev-daj` to import the curated synthetic pack
into the approved corpus. The provider list shows `ORIENTATION` vs
`VERIFIED_OFFICIAL` with their authority and citation-eligibility flags. Both
shipped packs are synthetic fixtures, not Moroccan law.

**Assistant local hors ligne (extraits vérifiés).** Available to content roles
(`assistant.query`), not to `dev-auditor`, `dev-admin` or `dev-operator`. Enter a
question and a fact date, then `Interroger (hors ligne)`: the deterministic
`synthetic-extractive` provider returns only verbatim excerpts from approved
`VERIFIED_OFFICIAL` versions, each re-checked by the independent citation verifier.
No generation, no model download, no external call, no legal conclusion, no
ranking. If the date is missing or temporal validity is uncertain, it abstains
(`ABSTAIN_FACT_DATE_REQUIRED`, `REVIEW_REQUIRED`); orientation sources are never
cited (`ABSTAIN_ORIENTATION_NOT_AUTHORITY`). Every response carries a FR/AR
disclaimer: `ANSWERED` means structural support only, never legal correctness or
export authority.

**Rétention (B-14).** Visible only to `dev-admin` (technical admin):
`Voir l’état de rétention` and `Simulation de purge (aucune écriture)`. Purge is
**fail-closed** until an approved legal schedule is configured
(`MIZAN_RETENTION_CASE_DAYS > 0`) and B-14 is lifted; audit events and the
approved corpus are never deleted.

## Rules to remember

- A verified citation proves only structural support, not legal correctness.
- The local assistant is extractive and abstains rather than guessing; a human
  still decides everything.
- The system never invents an article, a decision or a date.
- Unreadable OCR is flagged; missing words are not guessed.
- No export occurs without a recorded human approval.
- If you see a real-looking name, number or text in this build, treat it as a
  fixture defect and report it; none is intentionally included.
