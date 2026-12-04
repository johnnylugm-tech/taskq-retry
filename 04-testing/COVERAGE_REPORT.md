# Coverage Report

Command: `.venv/bin/python -m pytest 03-development/tests --cov=03-development/src --cov-report=term-missing -q` (raw: `04-testing/coverage_raw.txt`)

`python -m coverage report --format=total` → **100**

Pytest summary: `294 passed, 2 warnings in 23.58s`

## Overall
| Metric | Value |
|---|---|
| Statements | 837 |
| Missed | 0 |
| Coverage | **100%** |
| Gate 3 threshold | ≥80% — met |

Coverage scope note: setup.cfg `[coverage:run]` omits `03-development/src/taskq_api/__main__.py`.

## Per-module breakdown
| Module | Stmts | Miss | Cover |
|---|---|---|---|
| migrations/__init__.py | 0 | 0 | 100% |
| migrations/env.py | 22 | 0 | 100% |
| migrations/versions/__init__.py | 0 | 0 | 100% |
| migrations/versions/v1_initial.py | 12 | 0 | 100% |
| migrations/versions/v2_tags.py | 16 | 0 | 100% |
| migrations/versions/v3_split_results.py | 56 | 0 | 100% |
| taskq_api/__init__.py | 0 | 0 | 100% |
| taskq_api/api/__init__.py | 0 | 0 | 100% |
| taskq_api/api/deps.py | 2 | 0 | 100% |
| taskq_api/api/error_handlers.py | 10 | 0 | 100% |
| taskq_api/api/middleware.py | 19 | 0 | 100% |
| taskq_api/api/routes_health.py | 9 | 0 | 100% |
| taskq_api/api/routes_metrics.py | 9 | 0 | 100% |
| taskq_api/api/routes_runs.py | 36 | 0 | 100% |
| taskq_api/api/routes_tasks.py | 21 | 0 | 100% |
| taskq_api/api/schemas.py | 19 | 0 | 100% |
| taskq_api/app.py | 49 | 0 | 100% |
| taskq_api/config.py | 42 | 0 | 100% |
| taskq_api/errors.py | 31 | 0 | 100% |
| taskq_api/models/__init__.py | 0 | 0 | 100% |
| taskq_api/models/api_key.py | 13 | 0 | 100% |
| taskq_api/models/base.py | 2 | 0 | 100% |
| taskq_api/models/rate_bucket.py | 8 | 0 | 100% |
| taskq_api/models/task.py | 14 | 0 | 100% |
| taskq_api/models/task_result.py | 17 | 0 | 100% |
| taskq_api/repository/__init__.py | 0 | 0 | 100% |
| taskq_api/repository/api_keys.py | 10 | 0 | 100% |
| taskq_api/repository/health.py | 10 | 0 | 100% |
| taskq_api/repository/rate_buckets.py | 13 | 0 | 100% |
| taskq_api/repository/results.py | 13 | 0 | 100% |
| taskq_api/repository/session.py | 28 | 0 | 100% |
| taskq_api/repository/tasks.py | 28 | 0 | 100% |
| taskq_api/repository/unit_of_work.py | 20 | 0 | 100% |
| taskq_api/service/__init__.py | 0 | 0 | 100% |
| taskq_api/service/auth.py | 32 | 0 | 100% |
| taskq_api/service/executor.py | 122 | 0 | 100% |
| taskq_api/service/health.py | 22 | 0 | 100% |
| taskq_api/service/keys.py | 11 | 0 | 100% |
| taskq_api/service/metrics.py | 24 | 0 | 100% |
| taskq_api/service/rate_limit.py | 36 | 0 | 100% |
| taskq_api/service/redaction.py | 8 | 0 | 100% |
| taskq_api/service/runner.py | 5 | 0 | 100% |
| taskq_api/service/tasks.py | 41 | 0 | 100% |
| taskq_api/service/validation.py | 7 | 0 | 100% |

## Uncovered lines
None — every module reports 0 missed statements (`Missing` column empty for all rows).
