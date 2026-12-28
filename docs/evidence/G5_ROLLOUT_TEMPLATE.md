# G5 — Phased rollout — EVIDENCE TEMPLATE ONLY

**Gate status: NOT STARTED. G3 and G4 are not satisfied, so rollout must not begin.**

## Prerequisites (all must be checked before phase 1)

- [ ] G3 signed métier pilot evidence filed.
- [ ] G4 signed external approvals filed.
- [ ] Authorized corpus loaded and approved through `/api/corpus/*`.
- [ ] Institutional SSO active; all dev identities removed from the environment.
- [ ] Encryption at rest, secret manager, key rotation and encrypted backups live.
- [ ] OS-level egress firewall verified in addition to the app sovereign guard.
- [ ] Monitoring, alerting and incident runbook exercised.
- [ ] Retention/deletion job tested with legal sign-off.

## Phase plan (to be filled with real sites and dates)

| Phase | Sites / volumes | Start | Exit criteria | Actual result | Signed by |
|---|---|---|---|---|---|
| 1 |  |  |  |  |  |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |

## Metrics to report from each phase

- Requests and latency by endpoint; p50/p95/p99 from real measurements.
- OCR failure and low-confidence rates; citation ABSTAIN/REVIEW rates.
- Human approvals recorded before export; any override attempts.
- Unauthorized-access attempts and audit verification results.
- Measured time impact — never presented as a promise before measurement.

No rollout numbers are recorded here because no phase has run.
