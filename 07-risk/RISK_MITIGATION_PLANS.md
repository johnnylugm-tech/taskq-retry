# Risk Mitigation Plans — taskq-retry

> Phase: 7 — Risk Management | Date: 2026-12-06 | Baseline commit: b813ae4
> Scope: every risk in 07-risk/RISK_REGISTER.md with residual score L × I ≥ 9 (HIGH): **R1, R3, R10, R14, R15, R16, R17, R19**.
> MEDIUM/LOW risks carry their mitigation approach in the register and are tracked in RISK_STATUS_REPORT.md.

## Ground rules for every plan

1. **Code changes follow full TDD** (phase7_plan.md#L26): `run-fr-step --step TDD-RED` (failing repro test first) → TDD-GREEN → TDD-IMPROVE → GATE1 for the owning FR. No change lands without a repro test that failed before the fix.
2. **Record closure in the bug-hunt report**: set `resolution.status=resolved`, `fix_commit`, `repro_test` on each mapped finding, then `verify_bug_hunt_report` must stay `ok=True`.
3. **No workaround suppressions**: no threshold lowering, no test skips (NFR-09), no edits under `harness/` (HR-17).
4. **Owners are roles**, not individuals; the project owner assigns a named person when the work is scheduled. Deadlines are **proposed targets** and require owner confirmation.

Role key: **SVC** = service-layer maintainer (`taskq_api.service`), **API** = API-layer maintainer (`taskq_api.api`, schemas), **DATA** = persistence/migration maintainer (`taskq_api.repository`, `models`, `migrations`), **OPS** = release/operations owner, **SEC** = security reviewer (approves R3/R15 changes).

---

## MP-R16 — Task status vocabulary mismatch (score 15)

| Field | Value |
|-------|-------|
| Risk | `GET /v1/tasks?status=` rejects real statuses `done`/`timeout`/`interrupted` with 422 and accepts nonexistent `succeeded` |
| Findings | `api/schemas.py#1` (schemas.py:13), `api/routes_tasks#1` (routes_tasks.py:34-35) |
| Owning FR | FR-01 (task CRUD API) |
| Owner | API |
| Deadline | 2026-12-11 |
| Strategy | Reduce likelihood to 1 (eliminate defect) |

Steps:
1. TDD-RED: parametrized test `test_fr01_list_filter_accepts_every_model_status` over the status set defined in the model layer; assert 200 for each real status and 422 for `succeeded`.
2. TDD-GREEN: derive `TaskStatus` Literal from the single authoritative status set (model/SPEC §5.2) so the API and persistence vocabularies cannot drift.
3. Contract test asserting `set(get_args(TaskStatus)) == model status set`.

Exit criteria: tests above green; Gate 1 FR-01 PASS; findings marked resolved.

## MP-R14 — Executor failure paths strand runs / leak subprocess / drop output (score 12)

| Field | Value |
|-------|-------|
| Risk | Unexpected exception during output collection leaves run in `running` and the process alive; timeout path persists empty stdout/stderr tails |
| Findings | `service/executor.py#1` (executor.py:110-126), `service/executor#1` (executor.py:111-126) |
| Owning FR | FR-08 (async executor), FR-02 (run endpoint) |
| Owner | SVC |
| Deadline | 2026-12-11 |
| Strategy | Reduce likelihood and impact |

Steps:
1. TDD-RED: inject a failure into output collection (monkeypatched reader raising) → assert process group is killed (no surviving PID) and run status becomes a terminal state (`failed`), never `running`.
2. TDD-RED: task that prints then sleeps past timeout → assert persisted tail contains the printed output (redacted).
3. TDD-GREEN: single try/finally around communicate/collect: on any exit path call `_kill_process_group(proc, pgid)` and write terminal status; read buffered partial output before kill on timeout.
4. Re-run existing orphan suites (`test_bughunt_executor_orphan.py`, `test_bughunt_executor_reap_race.py`) and FR-08 tests to confirm no regression of R8.

Exit criteria: new tests green; no orphan regression; Gate 1 FR-08 PASS; mutation score on `service.executor` not below current level (Gate 4 mutation_testing 98.2).

## MP-R15 — Secret redaction gaps (score 12)

| Field | Value |
|-------|-------|
| Risk | Secret straddling the 4096-byte tail cut leaks a fragment (truncate-then-redact); trailing `Bearer` merges/destroys the next line; non-postgres DB URLs and case variants are not redacted |
| Findings | `service/executor#2` (executor.py:29-31), `service.redaction#1` (redaction.py:10-17), `service/redaction#1` (refuted as spec-scoped; residual) |
| Owning FR / NFR | NFR-04, FR-08 |
| Owner | SVC; approval SEC |
| Deadline | 2026-12-16 (code); spec decision 2026-12-11 |
| Strategy | Reduce likelihood; spec change for scope expansion |

Steps:
1. TDD-RED: output whose `sk-...` token spans the truncation boundary → assert no partial token in persisted tail.
2. TDD-RED: `"... Bearer\nnext line"` → assert `next line` survives intact.
3. TDD-GREEN: redact the full buffer first, then truncate; anchor `Bearer\s+\S+` to not cross newlines (`[ \t]+`).
4. Spec decision (requires owner approval, not an implementation choice): whether NFR-04 regex (SPEC.md#L210) is extended to `mysql|mariadb|mongodb(\+srv)?|redis|amqp` URLs with credentials and case-insensitive `bearer`/`token=`. If approved: change SPEC first, then TDD the new patterns.

Exit criteria: tests green; SEC sign-off recorded in decision log; NFR-04 tests updated if spec changes.

## MP-R10 — DB connection-pool exhaustion (score 12)

| Field | Value |
|-------|-------|
| Risk | Pool exhaustion presents as ~30 s hang then HTTP 500; `TASKQ_DB_POOL_SIZE` unvalidated (0 or huge removes the T-10 bound); no `max_overflow`/`pool_timeout` |
| Findings | `repository/session.py#1/#2/#3` (session.py:20-25); residual of refuted `service/rate_limit.py#4` |
| Owning FR | FR-06 (persistence and transaction boundary) |
| Owner | DATA |
| Deadline | 2026-12-16 |
| Strategy | Reduce impact (fail fast) and likelihood (bounded config) |

Steps:
1. TDD-RED: `TASKQ_DB_POOL_SIZE=0` and `=-1` and non-integer → startup fails with a clear config error.
2. TDD-RED: hold all pooled connections, issue a request → expect RFC 7807 503 within the configured `pool_timeout`, not a 500.
3. TDD-GREEN: validate pool size range in config; pass explicit `max_overflow` and `pool_timeout` to `create_engine`; map SQLAlchemy `TimeoutError` to a 503 problem response in the repository→errors boundary (keeping SQLAlchemy out of api/service per NFR-06 forbidden contract).
4. Declare any new env key in `.env.example` (SPEC §8 #26 counts `TASKQ_` keys: a new key requires a spec update to that count — owner decision).

Exit criteria: tests green; import-linter contracts unchanged and passing; Gate 1 FR-06 PASS.

## MP-R1 — v3 data migration data loss (score 10)

| Field | Value |
|-------|-------|
| Risk | `v3_split_results` upgrade/downgrade loses or corrupts result rows (irreversible) |
| Findings | None open; T-09 refuted (v3_split_results.py:64,70-74); high-risk module |
| Owning FR | FR-07 |
| Owner | DATA (code), OPS (deploy procedure) |
| Deadline | 2026-12-18 (before first production migration) |
| Strategy | Reduce impact (recoverability); keep likelihood low |

Steps:
1. OPS: release checklist item — full DB backup and restore-test immediately before `alembic upgrade head`; record backup ID.
2. OPS: rehearse upgrade → downgrade → upgrade on a production-sized snapshot; compare row counts and per-column checksums.
3. DATA: keep the real-DB round-trip test (FR-07, §8 #12) and multi-result test (`test_bughunt_migration_multiresult.py`) mandatory, zero-skip (NFR-09).

Exit criteria: rehearsal evidence attached to P8 RELEASE_CHECKLIST; round-trip tests green on PostgreSQL.

## MP-R3 — API key leakage (score 10)

| Field | Value |
|-------|-------|
| Risk | Plaintext key exposure via logs, task output, or operator handling |
| Findings | None open; T-01/T-02/T-03/T-08 refuted |
| Owning FR | FR-03 |
| Owner | SEC (procedure), OPS (execution) |
| Deadline | 2026-12-18 |
| Strategy | Reduce impact (fast revocation) |

Steps:
1. Document a key-rotation/revocation runbook (revoke sets `revoked_at`; revoked lookup excluded per api_keys.py:23).
2. Add a log-scrub test: issue a key and run an authenticated request; assert the plaintext key never appears in captured logs.
3. Keep gitleaks at threshold 100 (Gate 4 secrets_scanning 100.0).

Exit criteria: runbook in 08-config / 09-maintenance; log-scrub test green.

## MP-R17 — Bogus `finished_at` on unfinished runs (score 10)

| Field | Value |
|-------|-------|
| Risk | `finished_at` defaults to creation time; pending/running runs report a finish timestamp |
| Findings | `models/task_result.py#1` (task_result.py:30), `api.routes_runs#1` (routes_runs.py:40) |
| Owning FR | FR-02, FR-07 (schema change) |
| Owner | DATA (model + migration), API (response) |
| Deadline | 2026-12-16 |
| Strategy | Eliminate defect |

Steps:
1. TDD-RED: create a run, read it before completion → assert `finished_at is None`.
2. TDD-GREEN: nullable column without default; set on terminal transition only; `RunOut.finished_at: Optional[datetime]`.
3. New Alembic revision (nullable change) with round-trip test; existing rows keep their values. Touches a high-risk area (migrations) — DATA reviews.

Exit criteria: tests green including migration round-trip; Gate 1 FR-02 and FR-07 PASS.

## MP-R19 — Unbounded resource growth (score 9)

| Field | Value |
|-------|-------|
| Risk | `submit()` creates unbounded asyncio Tasks (semaphore bounds subprocesses only); `list_for_task` returns full history |
| Findings | `taskq_api/service/executor.py#1` (executor.py:150-159), `repository/results.py#1` (results.py:25-29) |
| Owning FR | FR-08, FR-02 |
| Owner | SVC (queue), DATA (pagination) |
| Deadline | 2026-12-18 |
| Strategy | Reduce likelihood (bounded queues) |

Steps:
1. TDD-RED: submit N > queue bound → assert overflow is rejected with a problem response, pending-task count stays ≤ bound.
2. TDD-RED: task with > page-size runs → listing returns at most the limit and a cursor.
3. TDD-GREEN: bounded pending counter checked in `submit()`; LIMIT + cursor in `list_for_task`, reusing the tasks-list cursor pattern.
4. Queue bound value and API pagination shape are contract changes — confirm with owner before implementation.

Exit criteria: tests green; NFR-01 performance tests still pass.

---

## Plan schedule summary

| Plan | Risk | Score | Owner | Deadline | Depends on |
|------|------|-------|-------|----------|-----------|
| MP-R16 | R16 | 15 | API | 2026-12-11 | — |
| MP-R14 | R14 | 12 | SVC | 2026-12-11 | — |
| MP-R15 | R15 | 12 | SVC / SEC | 2026-12-16 (spec decision 2026-12-11) | Owner spec decision |
| MP-R10 | R10 | 12 | DATA | 2026-12-16 | Owner decision on new env key count |
| MP-R17 | R17 | 10 | DATA / API | 2026-12-16 | — |
| MP-R1 | R1 | 10 | DATA / OPS | 2026-12-18 | P8 release checklist |
| MP-R3 | R3 | 10 | SEC / OPS | 2026-12-18 | — |
| MP-R19 | R19 | 9 | SVC / DATA | 2026-12-18 | Owner decision on queue bound / pagination contract |

Tracking: status per plan is updated in RISK_STATUS_REPORT.md; finding-level closure in `.methodology/bug_hunt_report.json`.
