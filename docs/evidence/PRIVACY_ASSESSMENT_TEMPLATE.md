# G4 — Privacy assessment / DPIA input template (Loi 09-08, CNDP) — BLANK BY DESIGN

**Status: NOT FILED. No DPIA, legal basis or CNDP decision exists in this repository.**

Required by the dossier §8/§9/§11 and `docs/RETENTION.md`. This worksheet prepares the
elements for the competent authority; it does **not** constitute a DPIA or a CNDP
authorization. Every field must be supplied and validated by legal, DSI and the CNDP
referent.

## 1. Processing description (to be completed)

| Field | To be completed |
|---|---|
| Controller / competent authority | `______________________` |
| Purpose of processing (documentary assistance only) | `______________________` |
| Legal basis (as determined by legal — do not assume) | `______________________` |
| Categories of data subjects and data | `______________________` |
| Case/jurisdiction perimeter and authorized users | `______________________` |
| Recipients and sub-processors | `______________________` |
| Retention periods per category (approved schedule) | `______________________` |
| Deletion / anonymization procedure and evidence | `______________________` |
| Transfers, external services and egress controls | `______________________` |

## 2. Controls to verify with the DSI

- [ ] Public normative corpus separated from private nominative cases.
- [ ] Deny-by-default RBAC+ABAC before search, retrieval, generation and export; sealed-case isolation.
- [ ] No runtime external network calls in sovereign mode; OS-level egress firewall active.
- [ ] Encryption in transit and at rest; secret manager and key rotation live.
- [ ] Content-free logs; minimized audit details; append-only hash-chained audit with independent anchor.
- [ ] No individual magistrate ranking from `/api/stats` or any derived report.
- [ ] Backup encryption, restoration test and incident procedure exercised.

## 3. Risk and privacy assessment (to be completed by the competent body)

| Risk | Likelihood / impact | Measure | Residual | Accepted by |
|---|---|---|---|---|
|  |  |  |  |  |

## 4. Referent / CNDP decision

- DPIA reference: `__________` Filing date: `________`
- Referent opinion / CNDP decision: `______________________`
- Conditions: `______________________`

- Referent: `__________` Date: `________`
- DSI security lead: `__________` Date: `________`

Until filed and decided, no nominative judicial data may be processed and G4 remains BLOCKED.
