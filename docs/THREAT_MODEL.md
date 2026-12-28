# MIZAN OS — Threat model (scaffold scope)

Scope: the local synthetic vertical slice and its deployment artifacts. This is an
engineering assessment, **not** a security audit, homologation or CNDP filing.

## Assets

- Nominative case documents, OCR spans and chronology (private).
- Approved normative corpus and versions (public but integrity-sensitive).
- Review decisions, export artifacts, audit chain and anchor.
- Institutional identity attributes and any provisioned keys/secrets.

## Trust boundaries

1. Browser → API (untrusted network even on localhost).
2. Uploaded document → ingestion/OCR (untrusted content).
3. Corpus text and claims → retrieval/workflows (untrusted content).
4. API → database and file storage (trusted but must be least-privilege).
5. Runtime → network (must be absent in sovereign mode).

## Threats and controls

| Threat | Control in this scaffold | Residual risk |
|---|---|---|
| Prompt/data injection in documents or claims | Content is copied as data, never evaluated; deterministic workflows; fixed claim schema; tests assert injection strings stay literal | An LLM-based drafter, if added later, would need its own boundary and tests |
| Cross-case / sealed-case leakage | `visible_case_ids()` + per-endpoint ABAC on jurisdiction/chamber/case/sealed; sealed grants explicit; tests cover other-jurisdiction and sealed denials | Query-layer filtering is application-side; DB row-level security is not configured |
| Privilege escalation via dev identity | Dev header accepted only in `MIZAN_AUTH_MODE=dev` and only for `issuer=local-dev` users; OIDC checks token attributes against the provisioned record; SAML fails closed | Deployment must guarantee auth mode and protect the local IdP; no production bypass exists in code |
| Technical admin reading case content | `admin_tech` has no content actions; `audit.read` alone grants no case access | Infrastructure admins can still reach DB files; needs DSI separation and encryption at rest |
| Malicious upload (path traversal, oversize, wrong type) | Filename sanitized, fixed storage ids, magic-byte and extension checks, size cap, quarantine before OCR; test covers `../../../` name | No antivirus/sandbox; PDF/image parsing libraries not yet used, so their parser risk is out of scope |
| Silent OCR failure or invented text | Missing binary/languages raise `OCRUnavailableError`, job and document show the real error; low confidence flagged; no word completion; synthetic backend is gated and labelled | Model licensing, version pinning and offline staging remain external tasks |
| Unsupported or temporally wrong citations | Independent verifier (`domain/citation_verifier.py`) checks source/version approval, span hash, quote support and fact date; uncertainty codes; `ABSTAIN_MISSING_SOURCE`/`REVIEW_REQUIRED` | Structural support is not legal validity; human legal review is mandatory |
| Orientation results mistaken for legal authority (LegiMaroc-style OCR) | `SourceProvider` classes `ORIENTATION` (`authoritative=false`, `citation_eligible=false`, `UNVERIFIED_ORIENTATION`) vs `VERIFIED_OFFICIAL`; `/api/sources` excludes orientation; corpus/approve endpoints reject it; citations hard-abstain with `ABSTAIN_ORIENTATION_NOT_AUTHORITY`; UI shows amber orientation badge and reason | Only effective once real licensed corpus is imported (B-01); operators still need training not to trust discovery snippets |
| Tampered offline corpus pack or manifest | `verify_pack()` checks `manifest.json` SHA-256 and every listed file SHA-256 before `import_verified_pack()`; path traversal outside `data/packs/` rejected; pack import requires `daj_reviewer` | Requires an authenticated, trusted upstream official export and secure transfer channel (external) |
| Export without approval | Draft review ticket, separation of duties, elevated clearance for export, all-citations-verified check, recorded approver and SHA-256 | Approval is a technical gate, not an institutional signature |
| Audit tampering | Append-only triggers, hash chain, UTC timestamps, independent file anchor, verification endpoint and script | A local root can rewrite DB and anchor; independent WORM/annexation is external |
| Runtime egress / cloud exfiltration | Sovereign guard restricts DNS/connect to loopback, DB host and explicit internal hosts; no external calls in code; internal-only Compose network | Guard relies on monkeypatching Python sockets; OS-level egress firewall is still required |
| Secret leakage | No secrets in repo; Compose reads file-based Docker secret; audit details exclude content; logs use identifiers | Examples use `.invalid` hosts; real secret manager integration is pending |
| Staff ranking / misuse of metrics | `/api/stats` returns aggregate counters and explicitly disclaims individual ranking | Governance policy needed beyond code |

## Out of scope / must be supplied externally

- Signed SSO metadata, JWKS/public key, institutional role provisioning.
- Authoritative legal corpus and its approval chain.
- MAHAKIM/KHADAMAT interface contracts and authorizations.
- Encryption at rest, key rotation, backup encryption, OS hardening and egress firewall.
- DPIA (Loi 09-08/CNDP), SSI study (Loi 05-20), DAJ/CSPJ validation, homologation.
