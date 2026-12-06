# RELEASE_CHECKLIST — taskq-retry

> Release **candidate** at commit `a574640`, rendered by the framework on 2026-12-06
> from its own records. The first table states what the framework measured; the
> PENDING-HUMAN items are not verified by the framework, and this document does not
> claim the release was approved or deployed.

## Framework-verified

| Item | State | Source |
|------|-------|--------|
| Phases P1–P7 completed | missing P7 | `.methodology/state.json` phase_completed |
| Gate 4 | PASS (composite 98.922) | `.methodology/gate4_result.json` |
| Confirmed critical/high findings | 0 unresolved | `.methodology/bug_hunt_report.json` |
| CI green on the release commit | enforced at the P8 exit: advance-phase refuses Phase 8 until push-milestone p8 has landed on a green build (exit 51) | `.methodology/state.json` last_milestone_head.p8 |
| Residual risks | listed and dispositioned by the project, not judged here | `07-risk/RISK_REGISTER.md` |

## PENDING-HUMAN — not verified by the framework

- [ ] Final sign-off approved by a named person
- [ ] Production environment provisioned
- [ ] Rollback plan exercised

## Human Context (P8 append)

None of the items below are recorded in this repository; each is left for the named owner to fill. Role keys are those of `07-risk/RISK_MITIGATION_PLANS.md`.

| Item | State | Owner role |
|------|-------|-----------|
| Deployment runbook URL | Not defined (PENDING-HUMAN). In-repo reference: rollback steps in `08-config/CONFIG_RECORDS.md` §7; pre-upgrade DB backup + rehearsal per MP-R10 | OPS |
| Rollback owner + on-call | Not assigned (PENDING-HUMAN) | OPS |
| Post-release monitoring dashboard | Not defined (PENDING-HUMAN). Signals available from the service: `GET /healthz`, `GET /readyz` (503 on DB down or migration not at head), `GET /v1/metrics` (admin scope: task counts by status, run latency quantiles, rate-limit rejections) | OPS |
| Customer comms template | Not defined (PENDING-HUMAN). Source material: `RELEASE_NOTES.md` | Project owner |
