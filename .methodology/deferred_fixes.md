# Gate 3 — deferred fixes

Date: 2026-12-02 | Last-known Gate 3 composite score: 98.938 (quality_complete=false, rounds_used=3, open_critical=0, open_high=0)

Gate 3 verdict: BLOCKED after 3 rounds (source: `.methodology/last_block.md`, `.methodology/gate_verify.jsonl`).

## Failing dimensions

- [x] **adversarial_review** — current score 0.0, required threshold 100.0 (gap 100.0). Framework-owned: close each bug-hunt finding in `.methodology/bug_hunt_report.json` (48 findings, none carry a `fix_commit`: 14 high, 13 medium, 21 low) by fixing the defect and recording `fix_commit`. Re-running the gate without changing code re-rolls the same judgement. High-severity findings first: v3_split_results downgrade data loss, executor empty/mis-quoted command and unbounded output buffering, routes_runs bypassing the Executor semaphore and missing TASKQ_TASK_TIMEOUT, runner pending->interrupted, rate_limit concurrency/429 path, redaction case-sensitivity. Several of these were fixed in recent commits (5fde407, c5b2349, 8a00b0b, ea95419) but are not recorded in the report. — RESOLVED 2026-12-04: full re-hunt recorded 2026-12-03T16:19Z (36 raw / 22 confirmed; high: 2 resolved, 2 refuted, 0 open); `verify_bug_hunt_report` ok=True, reasons=[]; Gate 3 PASS score=97.9 (1473f3b), verify-gate PASS at 05be4ef (gate_verify.jsonl 2026-12-03T16:51:55Z).

## Informational checks (not failing)

- [x] **D4 spec-coverage** — current 100.0% (170/170), required threshold 80.0%, RC=0. Passing, so no fix is needed. Side note: 3 TEST_SPEC.md rows (lines 686-688: TC-N09-06, TC-N10-03, TC-N12-02) name no test function and are outside the denominator (degradation logged). — CLOSED: passing check (spec_coverage_rc=0 in Gate 3 verify-gate PASS rows, 1473f3b and 05be4ef).
- [x] **CRG architecture** — current architecture_score 100.0, required threshold 80, RC=0. Passing, so no fix is needed. — CLOSED: passing check (crg_rc=0 in Gate 3 verify-gate PASS rows, 1473f3b and 05be4ef).

Per-dimension scores were not persisted in `quality_manifest.json` (`dimensions` is empty), so `adversarial_review` is the only failing dimension identified from `last_block.md`.

Next step: Resolve every item → re-run Phase 4 Gate 3 → advance-phase
