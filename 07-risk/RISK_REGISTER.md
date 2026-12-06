# Risk Register — taskq-retry

> Phase: 7 — Risk Management | Date: 2026-12-06 | Baseline commit: b813ae4
> Inputs: SPEC.md §9 risk matrix (SPEC.md#L387-L402), SAD threat model T-01..T-17 (02-architecture/SAD.md#L534-L672),
> Gate 3 deferred fixes (.methodology/deferred_fixes.md#L1-L20), Gate 4 result (.methodology/gate4_result.json, composite 98.922, quality_complete=true),
> bug-hunt report (.methodology/bug_hunt_report.json, generated 2026-12-04T04:50Z @ 3c0f4f3: 38 raw / 24 confirmed / 14 refuted; 1 resolved, 22 open).

## 1. Scoring method

- **Likelihood (L)** 1–5: 1 rare, 2 unlikely, 3 possible, 4 likely, 5 certain/deterministic (triggers on normal use).
- **Impact (I)** 1–5: 1 negligible, 2 minor (cosmetic/contract wart), 3 moderate (wrong data or degraded service for some clients), 4 major (outage, security exposure, stranded state), 5 severe (irreversible data loss or credential compromise).
- **Score = L × I.** Bands: **HIGH ≥ 9** (formal plan in RISK_MITIGATION_PLANS.md), MEDIUM 5–8, LOW ≤ 4.
- L and I are **residual** values: they reflect mitigations already in the code at b813ae4. The SPEC §9 qualitative rating (高/中/低) is kept as "SPEC rating" for traceability.
- Status vocabulary: **Open** (no mitigation in code), **InProgress** (partial mitigation; known gap), **Mitigated** (mitigation in code and verified by tests/gate; monitor), **Closed** (verified, no residual action).

### Seed-source note
The P7 task text described SPEC §9 as "R1 concurrent write / R2 subprocess hang / R3 breaker deadlock / R4 stale cache". The actual SPEC.md §9 (SPEC.md#L387-L402) lists R1–R12 as reproduced below, and the codebase contains no circuit breaker or cache (`grep -riE "breaker|cache"` over 03-development/src and SPEC.md returns no matches). The register is seeded from the actual SPEC. The concepts in the task text map to: concurrent write → R12; subprocess hang → R8/R14; breaker deadlock → R7 (shutdown hang, the closest analogue); stale cache → not applicable.

## 2. Register

### 2.1 Seeded from SPEC.md §9

| ID | Risk | Category | SPEC rating (I/L) | L | I | Score | Band | Status | Mitigation approach | Evidence |
|----|------|----------|------------------|---|---|-------|------|--------|---------------------|----------|
| R1 | v3 data migration (`v3_split_results`) loses result data on upgrade/downgrade | Data integrity | 高 / 中 | 2 | 5 | 10 | HIGH | Mitigated | Real-DB column-by-column round-trip test (FR-07, §8 #12); multi-result downgrade test; pre-deploy backup + rehearsal (see plan MP-R1) | SPEC.md#L389; bug-hunt `migrations/versions/v3_split_results.py#1` refuted (v3_split_results.py:64,70-74); high-risk module per CLAUDE.md |
| R2 | SQL injection | Security | 高 / 低 | 1 | 5 | 5 | MEDIUM | Closed | No string concatenation; ORM/parameterized queries; grep gate (NFR-02); SQLAlchemy confined to repository (import-linter contract) | SPEC.md#L390; T-07 refuted (repository/tasks.py:33-37); Gate 4 security 99.0 |
| R3 | API key leakage | Security | 高 / 中 | 2 | 5 | 10 | HIGH | Mitigated | SHA-256 hashed storage, constant-time compare, plaintext printed once (FR-03); add key-rotation runbook and log-scrub check (MP-R3) | SPEC.md#L391; T-01/T-02/T-03/T-08 refuted (service/auth.py:28,40-45; repository/api_keys.py:16,23) |
| R4 | 403 leaks resource existence | Security | 中 / 中 | 1 | 3 | 3 | LOW | Closed | Authorization decided before resource lookup (FR-04, §8 #6) | SPEC.md#L392; T-04 refuted (service/auth.py:51) |
| R5 | N+1 queries collapse on large tables | Performance | 高 / 高 | 1 | 4 | 4 | LOW | Closed | Explicit eager loading + SQL-count assertions (NFR-01, §8 #14) | SPEC.md#L393; Gate 4 performance 100.0 |
| R6 | Error body leaks internal structure | Security | 中 / 高 | 1 | 3 | 3 | LOW | Closed | RFC 7807 fixed fields + detail whitelist (FR-10) | SPEC.md#L394; T-14 refuted (api/error_handlers.py:22-23; errors.py:52) |
| R7 | `CancelledError` swallowed → hang on shutdown | Reliability | 中 / 中 | 2 | 3 | 6 | MEDIUM | Mitigated | Explicit ban + test assertions (NFR-03); session rollback on BaseException (repository/session.py:40-42) | SPEC.md#L395; Gate 4 error_handling 95.0 |
| R8 | Task timeout leaves orphan processes | Reliability / DoS | 中 / 中 | 2 | 4 | 8 | MEDIUM | Mitigated | `start_new_session=True` + `os.killpg(pgid, SIGKILL)` with pgid captured at spawn (FR-08, §8 #25) | SPEC.md#L396; `service/executor#3` resolved in b56a51e (repro tests/test_bughunt_executor_reap_race.py); `service/executor#4` refuted |
| R9 | Migration not run after deploy | Operations | 高 / 中 | 2 | 4 | 8 | MEDIUM | Mitigated | `/readyz` fails closed when schema head is not current (FR-09, §8 #11) | SPEC.md#L397 |
| R10 | DB connection-pool exhaustion | Reliability / DoS | 中 / 中 | 3 | 4 | 12 | HIGH | InProgress | `pool_pre_ping` + executor concurrency cap exist; gaps: no `pool_timeout`/`max_overflow`, unvalidated `TASKQ_DB_POOL_SIZE`, exhaustion surfaces as ~30 s hang + 500 instead of fast 503 (MP-R10) | SPEC.md#L398; open findings `repository/session.py#1/#2/#3` (session.py:20-25) |
| R11 | Transitive dependency with incompatible license | Legal | 中 / 中 | 1 | 3 | 3 | LOW | Closed | Lock file + full-tree scan (NFR-07) | SPEC.md#L399; Gate 4 license_compliance 100.0 |
| R12 | Rate-bucket race over-admits | Security / DoS | 低 / 中 | 2 | 2 | 4 | LOW | Mitigated | Single transaction + row-level lock (FR-05); SQLite relies on `BEGIN IMMEDIATE` serialization (no row locks) | SPEC.md#L400; SAD.md#L672 residual note |

### 2.2 Identified during development (Gate 3/4 bug hunt and threat model)

| ID | Risk | Category | L | I | Score | Band | Status | Mitigation approach | Source findings (file:lines) |
|----|------|----------|---|---|-------|------|--------|---------------------|------------------------------|
| R13 | Non-finite / missing numeric config disables task timeout or crashes the rate limiter | Configuration / Reliability | 2 | 4 | 8 | MEDIUM | Open | Validate numeric getters with `math.isfinite` and > 0, fail fast at startup; give default-timeout read a fallback consistent with config.py | `config#1` medium (config.py:10-32, `float(os.environ.get(...))` with no finiteness check); `service/executor.py#2` low (executor.py:95-96, KeyError) |
| R14 | Executor failure paths strand runs in `running`, leak the subprocess, or discard captured output on timeout | Reliability / Data integrity | 3 | 4 | 12 | HIGH | Open | Wrap output collection in try/finally that kills the group and writes a terminal status; persist partial tails on timeout (MP-R14) | `service/executor.py#1` medium (executor.py:110-126); `service/executor#1` medium (executor.py:111-126) |
| R15 | Secret redaction gaps in persisted/returned run output (NFR-04) | Security | 3 | 4 | 12 | HIGH | Open | Redact before truncation; fix line-merge on trailing `Bearer`; decide (spec change) on non-postgres DB URL schemes and case-insensitive tokens (MP-R15) | `service/executor#2` medium (executor.py:29-31); `service.redaction#1` medium (redaction.py:10-17); `service/redaction#1` high, refuted as spec-scoped (SPEC.md#L210 regex is postgres-only) — residual risk retained here |
| R16 | Task status vocabulary mismatch: list filter rejects real statuses (`done`/`timeout`/`interrupted`) and accepts nonexistent `succeeded` | Functional correctness / API contract | 5 | 3 | 15 | HIGH | Open | Align `TaskStatus` Literal with the model status set; contract test over every real status (MP-R16) | `api/schemas.py#1` medium (schemas.py:13: `Literal["pending","running","succeeded","failed"]`); `api/routes_tasks#1` medium (routes_tasks.py:34-35) |
| R17 | `finished_at` defaults to creation time, so unfinished runs report a bogus finish timestamp | Data integrity / API contract | 5 | 2 | 10 | HIGH | Open | Make `finished_at` nullable with no default; set only on terminal transition; Alembic revision + API null handling (MP-R17) | `models/task_result.py#1` medium (task_result.py:30); `api.routes_runs#1` medium (routes_runs.py:40) |
| R18 | Rate-limiter semantics: wall-clock refill can be reset by a forward clock step; scope-denied requests consume tokens (429 instead of 403) | Security / DoS | 3 | 2 | 6 | MEDIUM | Open | Use a monotonic/DB-consistent time source with clamped refill; run scope check before token consumption | `service/rate_limit.py#1/#2/#3` low (rate_limit.py:44-49, `time.time()`); `service/auth.py#1/#2` low (auth.py:46-53) |
| R19 | Unbounded resource growth: executor queues unbounded coroutines; run-history listing has no LIMIT | Performance / DoS | 3 | 3 | 9 | HIGH | Open | Bounded submit queue with 503/429 on overflow; paginate `list_for_task` (MP-R19) | `taskq_api/service/executor.py#1` medium (executor.py:150-159, T-13 partial); `repository/results.py#1` low (results.py:25-29) |
| R20 | Blocking synchronous DB I/O inside async `run_task` stalls the event loop | Performance | 2 | 3 | 6 | MEDIUM | Open | Move sync DB calls to a thread (`run_in_threadpool`) or keep them outside the coroutine hot path | `api.routes_runs#2` low (routes_runs.py:51-60) |
| R21 | Correlation id missing from the traceback log line; a client 500 cannot be linked to server logs (T-17 repudiation) | Observability | 3 | 2 | 6 | MEDIUM | Open | Log the exception with the request correlation id in `extra=` / message | `taskq_api.api.error_handlers ... (T-17)#1` medium (error_handlers.py:20-23) |
| R22 | Quality-gate scanner blind spots on async code (`ast-error-handling`, `ast-assertions` first used on async) | Process / Verification | 2 | 3 | 6 | MEDIUM | Mitigated | Adversarial bug hunt as independent check; record any scanner miss as a bug-hunt finding, never silently bypass (SPEC §10 rule) | SPEC.md#L425-L427 (async note); Gate 3 adversarial_review resolved 2026-12-04 (deferred_fixes.md#L9) |

## 3. Summary counts

| Band | Count | IDs |
|------|-------|-----|
| HIGH (≥ 9) | 8 | R1, R3, R10, R14, R15, R16, R17, R19 |
| MEDIUM (5–8) | 9 | R2, R7, R8, R9, R13, R18, R20, R21, R22 |
| LOW (≤ 4) | 5 | R4, R5, R6, R11, R12 |
| **Total** | **22** | |

| Status | Count | IDs |
|--------|-------|-----|
| Open | 9 | R13, R14, R15, R16, R17, R18, R19, R20, R21 |
| InProgress | 1 | R10 |
| Mitigated | 7 | R1, R3, R7, R8, R9, R12, R22 |
| Closed | 5 | R2, R4, R5, R6, R11 |
| **Total** | **22** | |

## 4. Coverage of open bug-hunt findings

All 23 non-refuted findings (22 open + 1 resolved) in `.methodology/bug_hunt_report.json` map to a register entry:
`config#1`→R13; `repository/session.py#1,#2,#3`→R10; `service/auth.py#1,#2`→R18; `service/executor#1`→R14; `service/executor#2`→R15; `service/executor#3` (resolved)→R8; `service/executor.py#1`→R14; `service/executor.py#2`→R13; `service/rate_limit.py#1,#2,#3`→R18; `service.redaction#1`→R15; `api.routes_runs#1`→R17; `api.routes_runs#2`→R20; `api/routes_tasks#1`→R16; `api/schemas.py#1`→R16; `models/task_result.py#1`→R17; `repository/results.py#1`→R19; `taskq_api/service/executor.py#1`→R19; T-17 `error_handlers`→R21.
Refuted high findings whose residual exposure is still tracked: `service/redaction#1`→R15, `service/rate_limit.py#4`→R10 (pool exhaustion under authenticated flood).

## 5. Verification of "Open" status (spot-checked at b813ae4, 2026-12-06)

| Finding | Check | Result |
|---------|-------|--------|
| rate_limit wall clock | `grep -n time.time service/rate_limit.py` | line 44 `now = time.time()` — still present |
| status Literal | `grep -n Literal api/schemas.py` | line 13 contains `"succeeded"`, lacks `done`/`timeout`/`interrupted` — still present |
| non-finite config | `grep -n "float(\|isfinite" config.py` | lines 12, 22, 32 `float(...)`, no `isfinite` — still present |
| finished_at default | `grep -n finished_at models/task_result.py` | line 30 `default=_now` — still present |
| pool limits | `grep -n "pool_timeout\|max_overflow" repository/session.py` | none; line 25 sets only `pool_size` + `pool_pre_ping` — still present |
| redaction scheme | `grep -n postgres service/redaction.py` | line 10 postgres-only pattern — still present |

Commits after the bug-hunt SHA (3c0f4f3..b813ae4) are Gate 1 re-evaluations and phase bookkeeping only; none record a `fix_commit` for the open findings.
