# Coverage Report

Command: `.venv/bin/python -m pytest 03-development/tests --cov=03-development/src --cov-report=term-missing -q`
(TESTS=`03-development/tests`, SRC=`03-development/src` from .sessi-work/phase4_ctx.json).
Raw output: `04-testing/coverage_raw.txt`. Run date: 2026-12-04.
Pytest summary: `296 passed, 2 warnings in 25.77s`.

## Overall
`python -m coverage report --format=total` → **100**

| Statements | Missed | Coverage | Gate 3 threshold |
|---|---|---|---|
| 839 | 0 | 100% | ≥ 80% — PASS |

## Per-module breakdown (verbatim from term-missing)
```
Name                                                         Stmts   Miss  Cover   Missing
------------------------------------------------------------------------------------------
03-development/src/migrations/__init__.py                        0      0   100%
03-development/src/migrations/env.py                            22      0   100%
03-development/src/migrations/versions/__init__.py               0      0   100%
03-development/src/migrations/versions/v1_initial.py            12      0   100%
03-development/src/migrations/versions/v2_tags.py               16      0   100%
03-development/src/migrations/versions/v3_split_results.py      56      0   100%
03-development/src/taskq_api/__init__.py                         0      0   100%
03-development/src/taskq_api/api/__init__.py                     0      0   100%
03-development/src/taskq_api/api/deps.py                         2      0   100%
03-development/src/taskq_api/api/error_handlers.py              10      0   100%
03-development/src/taskq_api/api/middleware.py                  19      0   100%
03-development/src/taskq_api/api/routes_health.py                9      0   100%
03-development/src/taskq_api/api/routes_metrics.py               9      0   100%
03-development/src/taskq_api/api/routes_runs.py                 36      0   100%
03-development/src/taskq_api/api/routes_tasks.py                21      0   100%
03-development/src/taskq_api/api/schemas.py                     19      0   100%
03-development/src/taskq_api/app.py                             49      0   100%
03-development/src/taskq_api/config.py                          42      0   100%
03-development/src/taskq_api/errors.py                          31      0   100%
03-development/src/taskq_api/models/__init__.py                  0      0   100%
03-development/src/taskq_api/models/api_key.py                  13      0   100%
03-development/src/taskq_api/models/base.py                      2      0   100%
03-development/src/taskq_api/models/rate_bucket.py               8      0   100%
03-development/src/taskq_api/models/task.py                     14      0   100%
03-development/src/taskq_api/models/task_result.py              17      0   100%
03-development/src/taskq_api/repository/__init__.py              0      0   100%
03-development/src/taskq_api/repository/api_keys.py             10      0   100%
03-development/src/taskq_api/repository/health.py               10      0   100%
03-development/src/taskq_api/repository/rate_buckets.py         13      0   100%
03-development/src/taskq_api/repository/results.py              13      0   100%
03-development/src/taskq_api/repository/session.py              28      0   100%
03-development/src/taskq_api/repository/tasks.py                28      0   100%
03-development/src/taskq_api/repository/unit_of_work.py         20      0   100%
03-development/src/taskq_api/service/__init__.py                 0      0   100%
03-development/src/taskq_api/service/auth.py                    32      0   100%
03-development/src/taskq_api/service/executor.py               124      0   100%
03-development/src/taskq_api/service/health.py                  22      0   100%
03-development/src/taskq_api/service/keys.py                    11      0   100%
03-development/src/taskq_api/service/metrics.py                 24      0   100%
03-development/src/taskq_api/service/rate_limit.py              36      0   100%
03-development/src/taskq_api/service/redaction.py                8      0   100%
03-development/src/taskq_api/service/runner.py                   5      0   100%
03-development/src/taskq_api/service/tasks.py                   41      0   100%
03-development/src/taskq_api/service/validation.py               7      0   100%
------------------------------------------------------------------------------------------
TOTAL                                                          839      0   100%

--------------------------------------------------------------------------------------------------- benchmark: 2 tests ---------------------------------------------------------------------------------------------------
Name (time in ms)                                                Min               Max              Mean            StdDev            Median               IQR            Outliers       OPS            Rounds  Iterations
--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
test_nfr01_get_task_p95_under_30ms_at_10k_rows                1.5602 (1.0)      1.8873 (1.0)      1.6944 (1.0)      0.0621 (1.0)      1.6901 (1.0)      0.0719 (1.0)          25;3  590.1915 (1.0)         100           1
test_nfr01_list_tasks_limit_50_p95_under_80ms_at_10k_rows     2.4171 (1.55)     2.8620 (1.52)     2.5482 (1.50)     0.0756 (1.22)     2.5353 (1.50)     0.0821 (1.14)         23;4  392.4265 (0.66)        100           1
--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Legend:
  Outliers: 1 Standard Deviation from Mean; 1.5 IQR (InterQuartile Range) from 1st Quartile and 3rd Quartile.
  OPS: Operations Per Second, computed as 1 / Mean
296 passed, 2 warnings in 25.77s
```

## Uncovered lines
None. Every module reports 0 missed statements.

## High-risk modules (per CLAUDE.md)
| Module | Stmts | Miss | Cover |
|---|---|---|---|
| taskq_api.service.runner | 5 | 0 | 100% |
| taskq_api.service.auth | 32 | 0 | 100% |
| taskq_api.repository.session | 28 | 0 | 100% |
| migrations.versions.v3_split_results | 56 | 0 | 100% |
