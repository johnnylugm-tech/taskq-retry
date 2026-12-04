# BASELINE.md - taskq-retry

> System state snapshot taken at Phase 5 (Verification) entry. All values below were read from
> repository artifacts or re-run commands on 2026-12-04; nothing is estimated.

## 1. Baseline Overview
- Author: P5 verification author (Claude sub-agent, workflow substrate)
- Reviewer: Pending (Agent B / Johnny)
- session_id: Unknown (not exposed to this workflow step)
- Date: 2026-12-04
- Version: no package version is declared (`FastAPI(title="taskq")` in `03-development/src/taskq_api/app.py:87`, no `__version__`, no git tag). Baseline reference is commit `3920279` on `main`.
- Language / runner: python / pytest (`.methodology/state.json`)
- Source tree: `03-development/src/` (46 `.py` files):
  - `taskq_api/`: `__init__`, `__main__`, `app`, `config`, `errors`
  - `taskq_api/api/`: `deps`, `error_handlers`, `middleware`, `routes_health`, `routes_metrics`, `routes_runs`, `routes_tasks`, `schemas`
  - `taskq_api/service/`: `auth`, `executor`, `health`, `keys`, `metrics`, `rate_limit`, `redaction`, `runner`, `tasks`, `validation`
  - `taskq_api/repository/`: `api_keys`, `health`, `rate_buckets`, `results`, `session`, `tasks`, `unit_of_work`
  - `taskq_api/models/`: `api_key`, `base`, `rate_bucket`, `task`, `task_result`
  - `migrations/`: `env`, `versions/v1_initial`, `versions/v2_tags`, `versions/v3_split_results`

## 2. Functional Baseline (maps to SRS FR, 100% complete)

Source: `05-verification/VERIFICATION_REPORT.md` (generated from `.methodology/quality_manifest.json` + `01-requirements/SRS.md`).

| FR ID | Feature Description | Baseline Status | Notes |
|-------|--------------------|-----------------| ------|
| FR-01 | 任務資源 CRUD API | PASS | Gate 1 score 100.0 |
| FR-02 | 任務執行端點 | PASS | Gate 1 score 99.23 |
| FR-03 | API Key 認證 | PASS | Gate 1 score 100.0 |
| FR-04 | Scope 授權 | PASS | Gate 1 score 100.0 |
| FR-05 | 流量控制 (token bucket) | PASS | Gate 1 score 99.68 |
| FR-06 | 持久化層與交易邊界 | PASS | Gate 1 score 100.0 |
| FR-07 | Schema Migration (Alembic v1→v3) | PASS | Gate 1 score 99.7 |
| FR-08 | 非同步執行器 | PASS | Gate 1 score 99.02 |
| FR-09 | 健康檢查與可觀測性 | PASS | Gate 1 score 100.0 |
| FR-10 | 錯誤契約 (RFC 7807) | PASS | Gate 1 score 99.17 |

10/10 FRs PASS (100%).

## 3. Quality Baseline

| Metric | Threshold | Actual | Status |
|--------|-----------|--------|--------|
| Constitution (P5+) | >= 80% | Not measured in this step (no constitution score artifact found) | Unknown |
| Coverage | >= 80% | 100% (839 stmts, 0 missed — `04-testing/COVERAGE_REPORT.md`) | PASS |
| Logic Correctness | >= 90 | Gate 1 FR scores 99.02–100.0 | PASS |
| Gate 3 composite | >= 85 | 98.932 (`.methodology/gate3_result.json`, verdict PASS, 0 failing dimensions) | PASS |
| Test results | 0 failed | 296 passed, 0 failed, 0 skipped, 2 warnings (`04-testing/TEST_RESULTS.md`) | PASS |
| Integration tests (re-run P5) | 0 failed | 12 passed in 2.15s (`03-development/tests/integration/`) | PASS |
| Mutation score (Gate 1/3 artifact) | per gate config | 98.2% (278 killed / 5 survived, `.methodology/mutation_score.json`) | PASS |
| bandit `-ll` (re-run P5) | 0 medium/high | 0 medium, 0 high (1 low: B101 assert, `service/executor.py:164`) | PASS |
| gitleaks (re-run P5) | 0 leaks | no leaks found, 191 commits scanned | PASS |

Gate 3 dimension breakdown: linting 100, type_safety 100, test_coverage 100, security 99.0, secrets_scanning 100,
license_compliance 100, mutation_testing 98.2, integration_coverage 95.0, architecture 100, readability 96.2,
error_handling 95.0, documentation 100, test_assertion_quality 98.6, performance 100,
execute_verification_target 100, traceability 100, adversarial_review 100.

Note: the CLAUDE.md harness header shows Gate 3 = 97.9 (an earlier run at 1473f3b); the current
`gate3_result.json` records 98.932. This baseline uses the file value.

## 4. Performance Baseline (A/B monitoring)

| Metric | Baseline Value |
|--------|---------------|
| Response Time — `GET /v1/tasks/{id}` @ 10k rows | 1.6944 ms (benchmark mean; NFR-01 target p95 < 30 ms) |
| Response Time — `GET /v1/tasks?limit=50` @ 10k rows | 2.5482 ms (benchmark mean; NFR-01 target p95 < 80 ms) |
| Memory | Not measured (no memory benchmark in the test suite) |
| Error Rate | 0% in test suite (296/296 passed); no production traffic measurement |

Source: `04-testing/TEST_RESULTS.md`. Caveat: TEST_RESULTS records benchmark means, not p95; the means are
>10x under the p95 targets, but a p95 figure itself is not recorded.

## 5. Known Issues
| Severity | Count | Description |
|----------|-------|-------------|
| HIGH | 0 | Bug hunt (`.methodology/bug_hunt_report.json`, 2026-12-04): 4 high findings — 1 resolved (b56a51e, executor reap race), 3 refuted. 0 open. |
| MEDIUM | 12 | Confirmed, status `open` in bug_hunt_report.json (accepted by Gate 3 adversarial_review = 100; not blocking). |
| LOW | 11 | 10 confirmed bug-hunt findings `open`; 1 bandit B101 (`assert` in `service/executor.py:164`). |
| INFO | 3 | SRS NFR-99 spec gaps: injection-character blacklist undefined (AC-1.5), `interrupted` status absent from FR-02 state machine (AC-8.1), metrics percentile set unspecified (AC-9.5). |

> HIGH severity count must be 0 before establishing baseline — satisfied (0 open HIGH).

## 6. Change Log

| Date | Change | Commit / Ref |
|------|--------|--------------|
| 2026-12-04 | feat(FR-10): Gate1 PASS — score=99.2 [phase=5] | 3920279 |
| 2026-12-04 | feat(FR-09): Gate1 PASS — score=100.0 [phase=5] | 985ee71 |
| 2026-12-04 | feat(FR-08): Gate1 PASS — score=99.0 [phase=5] | 5c801aa |
| 2026-12-04 | feat(FR-07): Gate1 PASS — score=99.7 [phase=5] | afe1e6e |
| 2026-12-04 | feat(FR-06): Gate1 PASS — score=100.0 [phase=5] | 3113181 |
| 2026-12-04 | feat(FR-05): Gate1 PASS — score=99.7 [phase=5] | 2052081 |
| 2026-12-04 | feat(FR-04): Gate1 PASS — score=100.0 [phase=5] | 2807339 |
| 2026-12-04 | feat(FR-03): Gate1 PASS — score=100.0 [phase=5] | 500cc7f |
| 2026-12-04 | feat(FR-02): Gate1 PASS — score=99.2 [phase=5] | ef2fe9c |
| 2026-12-04 | feat(FR-01): Gate1 PASS — score=100.0 [phase=5] | ac15339 |

## 7. Acceptance Sign-off
- Agent A: P5 verification author (Claude sub-agent; session_id Unknown) - 2026-12-04
- Approver: Pending — Johnny / Agent B review (not signed by this step)
