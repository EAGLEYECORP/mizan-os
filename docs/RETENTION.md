# Data retention and privacy configuration

**Status:** configuration contract + fail-closed purge job implemented (`src/mizan_os/domain/retention.py`, `scripts/purge.py`, `/api/retention/status`, `/api/retention/purge`). **B-14 remains BLOCKED** because no approved legal retention schedule, DPIA/CNDP validation or tested production deletion evidence exists. The code never purges unless a positive `MIZAN_RETENTION_CASE_DAYS` (or `--case-days`) is explicitly configured.

## Data categories

| Category | Store | Proposed default | Legal basis / owner to confirm |
|---|---|---|---|
| Original uploaded bytes | `MIZAN_UPLOAD_DIR` | retain for case duration + 30 days quarantine of rejects | DAJ / greffe; Loi 09-08 |
| OCR pages, spans, confidence | DB `doc_pages`, `spans` | same as original | DAJ |
| Case chronology and drafts | DB `events`, `drafts` | case duration; export keeps approver record | greffe / magistrat |
| Review tickets and decisions | DB `review_tickets` | case duration + audit period | DAJ |
| Audit chain | DB `audit_events` | 5 years (to be confirmed by SSI/legal) | SSI / Loi 05-20 |
| Audit anchor | `MIZAN_AUDIT_ANCHOR` | same as audit chain, in separate storage | SSI |
| Search index | `search_entries`, `fts_entries` | delete with source case/version | DSI |
| Backups | `backups/` | encrypted, 35-day rotation (proposed) | DSI |
| Synthetic fixtures | `var/uploads/synthetic`, DB | disposable, rebuild via `scripts/seed.py` | engineering |

## Configuration keys (read by code; approval still required)

```
MIZAN_RETENTION_CASE_DAYS=0            # 0 = fail closed, no deletion
MIZAN_RETENTION_AUDIT_DAYS=1825        # warning only; audit_events are never deleted/rewritten
MIZAN_RETENTION_BACKUP_DAYS=35         # informational policy target
MIZAN_BACKUP_ENCRYPTION=required       # off | optional | required (backup.sh/restore.sh)
MIZAN_BACKUP_KEY_FILE=/run/secrets/... # key file outside repo, AES-256-CBC + HMAC-SHA256
```

`purge_expired()` checks `retention.purge` (admin_tech only), verifies the hash chain
before and after, deletes only expired cases and their dependent rows in FK-safe order
(including `search_entries`/FTS rows and strictly in-scope upload files), never touches
`legal_sources`, `legal_versions`, `users` or `audit_events`, and writes one count-only
audit event. `dry_run=True` performs zero writes. If audits older than
`MIZAN_RETENTION_AUDIT_DAYS` exist, it warns
`AUDIT_OLDER_THAN_POLICY_REQUIRES_LEGAL_DECISION` and does not alter them.

Run `scripts/purge.py --dry-run` first; `--apply` is refused without a positive
schedule. Pseudonymization alone is not anonymization; cross-case anonymization must
be reviewed by the CNDP referent.

## Privacy controls that do exist

- Audit `details_json` stores identifiers and hashes only; a test asserts no quoted
  document text or password-like keys appear in it.
- `/api/stats` returns aggregate counters and explicitly disclaims individual ranking.
- Uploads are quarantined before OCR and duplicate bytes are not stored twice.
- No runtime external network calls in sovereign mode; no content is sent to a cloud API.
- All fixture data is labelled `SYNTHETIC / SYNTHÉTIQUE / تركيبية`.

## Gaps (external, B-14)

DPIA (Loi 09-08/CNDP), SSI study (Loi 05-20), approved retention schedules,
production key management/rotation and tested deletion evidence all require the
competent authorities. `docs/evidence/SBOM.json` is declarative licence metadata
for review, not a licence approval.
