# Risk Status Report — taskq-retry

> Phase: 7 — Risk Management | Report date: 2026-12-06 | Baseline commit: b813ae4
> Sources: 07-risk/RISK_REGISTER.md, 07-risk/RISK_MITIGATION_PLANS.md, .methodology/gate4_result.json, .methodology/bug_hunt_report.json, .methodology/deferred_fixes.md

## 1. Executive summary

- **22 risks** tracked: 12 seeded from SPEC.md §9 (R1–R12), 10 identified from the Gate 3/4 adversarial bug hunt and SAD threat model (R13–R22).
- **8 HIGH** (score ≥ 9): R16 (15), R10 (12), R14 (12), R15 (12), R1 (10), R3 (10), R17 (10), R19 (9). All 8 have formal plans (MP-*) with owner and target date.
- **Status:** Open 9, InProgress 1, Mitigated 7, Closed 5.
- **Quality gates:** Gate 4 PASS, composite 98.922, `quality_complete=true`; all 16 dimensions at or above effective threshold (security 99.0, mutation_testing 98.2, error_handling 95.0, integration_coverage 95.0). Gate 3 adversarial_review deferred fix resolved 2026-12-04.
- **Assessment:** passing gates do not cover the 22 still-open bug-hunt findings (12 medium, 10 low; 1 high resolved, 3 high refuted). Six HIGH risks (R10, R14, R15, R16, R17, R19) need code changes under full TDD before production release. R1 and R3 are mitigated in code and need operational procedures before first deploy.

## 2. Status by risk

| ID | Risk (short) | Score | Band | Status | Owner | Target date | Next action |
|----|-------------|-------|------|--------|-------|-------------|-------------|
| R16 | Status vocabulary mismatch in list filter | 15 | HIGH | Open | API | 2026-12-11 | MP-R16 TDD-RED test over all model statuses |
| R10 | DB pool exhaustion → 30 s hang + 500 | 12 | HIGH | InProgress | DATA | 2026-12-16 | MP-R10 pool validation + fast 503 |
| R14 | Executor failure paths strand runs / drop output | 12 | HIGH | Open | SVC | 2026-12-11 | MP-R14 try/finally kill + terminal status |
| R15 | Redaction gaps (truncation, Bearer merge, DB schemes) | 12 | HIGH | Open | SVC / SEC | 2026-12-16 | Owner spec decision on NFR-04 scope by 2026-12-11 |
| R1 | v3 migration data loss | 10 | HIGH | Mitigated | DATA / OPS | 2026-12-18 | Backup + rehearsal procedure in P8 checklist |
| R3 | API key leakage | 10 | HIGH | Mitigated | SEC / OPS | 2026-12-18 | Rotation runbook + log-scrub test |
| R17 | Bogus `finished_at` on unfinished runs | 10 | HIGH | Open | DATA / API | 2026-12-16 | Nullable column + Alembic revision |
| R19 | Unbounded executor queue / run history | 9 | HIGH | Open | SVC / DATA | 2026-12-18 | Owner decision on queue bound and pagination contract |
| R8 | Orphan processes on timeout | 8 | MEDIUM | Mitigated | SVC | Monitor | Fixed b56a51e; keep orphan suites mandatory |
| R9 | Migration not run after deploy | 8 | MEDIUM | Mitigated | OPS | Monitor | `/readyz` fail-closed; add to P8 checklist |
| R13 | Non-finite / missing numeric config | 8 | MEDIUM | Open | SVC | 2026-12-23 | `isfinite` + range validation at startup |
| R7 | `CancelledError` swallowed on shutdown | 6 | MEDIUM | Mitigated | SVC | Monitor | NFR-03 tests stay green |
| R18 | Rate limiter clock reset / token before scope check | 6 | MEDIUM | Open | SVC | 2026-12-23 | Monotonic/clamped refill; reorder scope check |
| R20 | Sync DB I/O inside async `run_task` | 6 | MEDIUM | Open | API | 2026-12-23 | Offload to threadpool |
| R21 | Correlation id missing on traceback log (T-17) | 6 | MEDIUM | Open | API | 2026-12-23 | Include correlation id in exception log |
| R22 | Gate scanner blind spots on async code | 6 | MEDIUM | Mitigated | OPS | Monitor | Keep adversarial bug hunt in every gate cycle |
| R2 | SQL injection | 5 | MEDIUM | Closed | DATA | — | None (T-07 verified) |
| R12 | Rate-bucket race over-admits | 4 | LOW | Mitigated | DATA | Monitor | PostgreSQL `FOR UPDATE` in prod; SQLite serialization only in dev |
| R5 | N+1 queries | 4 | LOW | Closed | DATA | — | None (NFR-01, performance 100.0) |
| R4 | 403 existence leak | 3 | LOW | Closed | API | — | None (T-04 verified) |
| R6 | Error body leaks internals | 3 | LOW | Closed | API | — | None (T-14 verified) |
| R11 | Incompatible transitive license | 3 | LOW | Closed | OPS | — | None (license_compliance 100.0) |

Role key: API / SVC / DATA / OPS / SEC as defined in RISK_MITIGATION_PLANS.md. Target dates are proposed and require owner confirmation.

## 3. Trend since Gate 3

| Item | Gate 3 (2026-12-02) | Now (2026-12-06) |
|------|--------------------|------------------|
| adversarial_review dimension | 0.0 (BLOCKED) | Resolved 2026-12-04, Gate 3 PASS 97.9 |
| High-severity bug-hunt findings open | 14 (old report, no `fix_commit`) | 0 open (1 resolved b56a51e, others refuted) |
| Medium findings open | 13 (old report) | 12 (re-hunt @ 3c0f4f3) |
| Low findings open | 21 (old report) | 10 (re-hunt @ 3c0f4f3) |
| Gate 4 composite | — | 98.922 PASS |

The Gate 3 and current counts come from different hunt runs (re-hunt 2026-12-03/04), so the decrease reflects both fixes and a re-baselined hunt; it is not a pure burn-down.

## 4. Escalations and decisions required from the project owner

1. **R15 / NFR-04 scope** — extend the mandated redaction regex (SPEC.md#L210) to non-postgres DB URL schemes and case-insensitive tokens? Needed by 2026-12-11.
2. **R10 / R19 contract changes** — new env keys (`pool_timeout`, queue bound) change the SPEC §8 #26 `TASKQ_` key count (12); pagination of run history changes the API response shape. Approve before implementation.
3. **Release gating** — recommend that HIGH risks R14, R15, R16 and R17 are closed (or explicitly accepted in writing) before the P8 release checklist is signed.
4. **Seed discrepancy** — the P7 task text named a different SPEC §9 matrix (concurrent write / subprocess hang / breaker deadlock / stale cache) than SPEC.md actually contains; the register follows SPEC.md. Confirm that no other spec revision is authoritative.

## 5. Tracking mechanism

- Finding level: `.methodology/bug_hunt_report.json` `resolution.status` + `fix_commit` + `repro_test`; `verify_bug_hunt_report` must remain `ok=True`.
- FR level: each code fix goes through `run-fr-step` TDD-RED → GREEN → IMPROVE → GATE1 (phase7_plan.md#L26) with Gate 1 sentinel per FR.
- Risk level: update the Status and score columns in RISK_REGISTER.md and this report at each plan deadline; a risk moves to Closed only when its exit criteria in RISK_MITIGATION_PLANS.md are met with linked evidence.

## 6. Known limitations of this assessment

- Likelihood/impact values are expert judgement derived from code inspection and finding severity, not from production telemetry (no production deployment exists yet).
- Open-status verification was spot-checked for 6 findings by grep on b813ae4; the remaining open findings are taken from the bug-hunt report without re-running repro.
- Owners are roles; named assignees are not yet set.
