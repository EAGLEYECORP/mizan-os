# G4 — Security audit and homologation input template (Loi 05-20, SSI) — BLANK BY DESIGN

**Status: NOT AUDITED. No SSI study, security audit or homologation exists in this repository.**

Required by the dossier §8/§9/§11 and `docs/THREAT_MODEL.md`. The threat model in this
package is an engineering assessment of the synthetic scaffold, **not** an audit. All
fields below are to be completed by the SSI / independent auditor / DSI.

## 1. Scope and environment

| Field | To be completed |
|---|---|
| Audited version / image digests | `______________________` |
| Target infrastructure, network zones and hosting | `______________________` |
| Identity provider and role/jurisdiction mapping | `______________________` |
| Approved corpus and OCR model versions / licences | `______________________` |
| Backup, recovery site and RPO/RTO targets | `______________________` |

## 2. Control verification checklist (evidence reference required for each)

- [ ] Deny-by-default authorization at every endpoint and query; RBAC+ABAC; sealed isolation; no DB-level bypass.
- [ ] Institutional SSO; dev identity disabled; no production bypass; separation of duties.
- [ ] Upload validation, quarantine, local OCR only, no invented text, untrusted-content handling.
- [ ] Citation verification, human approval before export, tamper-evident review history.
- [ ] Append-only hash-chained audit, UTC timestamps, independent anchor, verification run.
- [ ] Sovereign mode: no runtime external calls, OS egress firewall, internal-only container network.
- [ ] Encryption at rest/in transit, secret manager, key rotation, encrypted backups.
- [ ] Monitoring, alert thresholds and incident runbook exercised.
- [ ] Restore from checksum-verified backup on PostgreSQL; failover tested.
- [ ] Dependency pinning, vulnerability scan, offline staging of packages and model artifacts.

## 3. Findings and residual risks

| ID | Finding | Severity | Owner | Remediation | Retest result |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## 4. Recovery and continuity exercise

- Scenario and date: `__________` RPO measured: `__________` RTO measured: `________`
- Result / gaps: `______________________`

## 5. Homologation decision

- SSI study reference: `__________` Audit report reference: `________`
- Decision (homologated / homologated with conditions / refused): `______________________`
- Conditions, expiry and renewal: `______________________`

- SSI authority: `__________` Date: `________`
- Independent auditor: `__________` Date: `________`

Until signed, no production operation or G5 rollout may begin.
