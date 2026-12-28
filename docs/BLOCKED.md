# BLOCKED register — MIZAN OS handoff

Items below cannot be satisfied in the delivery environment. Each is stated plainly;
none is disguised as done. The handoff stops at this boundary.

| ID | Item | Why blocked | Needed from | Effect / gate |
|---|---|---|---|---|
| B-01 | Authorized, authoritative legal corpus | Only synthetic fixtures are present; no licensed/approved Moroccan legal texts exist in the repo. LegiMaroc (SGG) checked 2026-12-24 is an official orientation search engine, not a licensed bulk corpus — see note below | DAJ + SGG/rights holder: signed corpus licence, version manifest, reviewer list | Production retrieval/corpus cannot be populated; G3/G4 |
| B-02 | Institutional SSO (OIDC/SAML) | No IdP metadata, JWKS/public key, attribute mapping or real identities. Offline RSA JWKS/PEM loader is implemented (`security/jwks.py`), but no institutional keys exist; `saml` fails closed | IdP owner + DSI: signed metadata, public key/JWKS, role/jurisdiction mapping | `MIZAN_AUTH_MODE=dev` only here; real auth blocked; G4/G5 |
| B-03 | MAHAKIM / KHADAMAT integration | No interface contract, endpoint spec or authorization | Judicial system owner: signed interface contract + credentials | No external integration implemented; G4 |
| B-04 | Docker / PostgreSQL verification | `command -v docker` → unavailable; `pg_dump` absent; no DB server | DSI environment with Docker + internal image/package mirror | Compose/migrations/tsvector/backup on Postgres unverified; see `evidence/COMPOSE.md` |
| B-05 | OCR language models on real scans | No Tesseract `fra,ara` data or real scanned documents staged; only the gated synthetic backend ran | DSI: offline-staged Tesseract packages + language data; authorized scans | Real OCR accuracy unmeasured; G2 partial |
| B-06 | Migration from v0.2.0 | v0.2.0 source repository was not supplied; legacy pilot preserved but not migrated | Owner of v0.2.0 repo: source access + data mapping | `migration_from_v0_2_0 = PENDING` |
| B-07 | DPIA / CNDP (Loi 09-08) | No filing or referent decision | CNDP referent + legal | G4 not obtained |
| B-08 | SSI study / homologation (Loi 05-20) | No SSI study or homologation decision | SSI / competent authority | G4 not obtained |
| B-09 | DAJ / CSPJ validation | No signed legal or judicial validation | DAJ, CSPJ | G3/G4 not obtained |
| B-10 | Supervised métier pilot | No real professionals, authorized cases or signed sessions | Court/greffe: pilot authorization + supervisors | G3 not started; template only |
| B-11 | Phased rollout | Cannot start before G3 + G4 | Steering authority | G5 not started; template only |
| B-12 | Encryption at rest, key rotation, secret manager | Backup encryption (AES-256-CBC + HMAC) is implemented in `scripts/backup.sh`/`restore.sh`, but DB/volume encryption, KMS, rotation and secret manager are not; prod secrets must not be in repo | DSI: KMS/secret manager, encrypted volumes, key policy | Production deployment blocked |
| B-13 | OS-level egress firewall & monitoring stack | App-level sovereign guard exists, but no OS firewall, Prometheus/Grafana or alerts | DSI: network + monitoring team | Sovereign guarantee incomplete; G5 |
| B-14 | Retention/deletion enforcement | Fail-closed purge job implemented (`domain/retention.py`, `scripts/purge.py`), but no approved legal schedule exists so deletion is disabled by default; production deletion evidence untested | Legal + CNDP + DSI: approved schedule, tested deletion | See `RETENTION.md` |
| B-15 | Real production credentials & hardware | None supplied; benchmark hardware is the delivery host only | Infrastructure owner: sized, provisioned environment | Capacity/homologation evidence missing |
| B-16 | Time-savings hypothesis (2–3 h/day) | Not measured; no pilot occurred | Métier pilot supervisors | Must be measured, not promised; G3 |

### B-01 note — LegiMaroc checked 2026-12-24

`https://www.sgg.gov.ma/legimaroc` is the Secrétariat général du gouvernement's
full-text search engine for the Bulletin officiel du Royaume, announced 2026-12-22.
Its own homepage reports 13 497 issues since 1912, 816 424 pages and 392 039
official-summary texts across four BO series (general, official French translation,
legal/judicial/administrative notices, land-registration notices), in AR and FR.
It is a useful **official orientation/discovery source**, but it does **not** clear B-01:

- The SGG states that only the published Bulletin officiel has legal force and that
  search results serve solely to orient users toward the official text.
- Official-summary titles are authoritative metadata, while full page text is OCR
  and explicitly acknowledged to contain reading errors (including in older issues).
- The engine does **not** indicate whether a text is still in force; it presents texts
  as published. It provides no consolidated versions, abrogation timeline or
  version manifest of the kind MIZAN's temporal citation check requires.
- Its browser API (`api/fulltext`, `api/liste`, `api/sommaire`, `api/suggest`, `api/info`)
  is rate-limited and has no published bulk-licence / reuse terms found. No runtime
  external call is permitted in sovereign mode regardless.

What is still needed from SGG + DAJ: written authorization/licence for offline
ingestion and reuse, a versioned authoritative export or approved BO snapshot with
checksums, an OCR-quality / human-review policy for page text, and a consolidation
or in-force status source reviewed by named DAJ validators. Nothing from LegiMaroc
has been imported into this repository.

### Source architecture is ready, authority is not

The software now enforces the split between `ORIENTATION` (discovery only, never
citable, `ABSTAIN_ORIENTATION_NOT_AUTHORITY`) and `VERIFIED_OFFICIAL` (licensed,
versioned, reviewed), and can import an offline curated pack only after its
`manifest.json` and every file SHA-256 are verified. The two shipped packs
(`data/packs/orientation_synthetic`, `data/packs/curated_synthetic`) are synthetic
demonstration fixtures. They prove the mechanism; they do **not** clear B-01.
MIZAN OS is positioned as a complementary operational workbench to LegiMaroc, not
a competitor or a re-publication of it. See `docs/ARCHITECTURE.md` §1.1.

## Rule for the receiving team

Nothing marked BLOCKED above may be reported as complete or as compliant. The
software package is a technically complete scaffold with synthetic data. Every gate
that requires real law, real data, real identities, real infrastructure or a
signature remains with the named authority.

For a ready-to-send authority submission, `docs/DOSSIER_SAISINE.md` maps every
row B-01…B-16 to its decision D1–D8, the owning authority, the exact signed
artifact needed, the objective proof of clearance, and a blank cover letter.
The G3 entry conditions, session protocol, measurement plan and stop criteria are
in `docs/evidence/G3_PILOT_CHARTER.md`.
