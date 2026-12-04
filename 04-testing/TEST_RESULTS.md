# Test Results

Scope: `03-development/tests` (test_target from .sessi-work/phase4_ctx.json), run with
`.venv/bin/python -m pytest 03-development/tests --cov=03-development/src --cov-report=term-missing -q`.
Raw output: `04-testing/coverage_raw.txt`. Run date: 2026-12-04.

## Pytest summary line (verbatim)
```
296 passed, 2 warnings in 25.59s
```

## Summary
| Metric | Count |
|---|---|
| Cases run | 296 |
| Passed | 296 |
| Failed | 0 |
| Skipped | 0 |
| Warnings | 2 |

## Per-file case counts (from `--collect-only`)
| Test file | Cases |
|---|---|
| tests/test_fr01.py | 23 |
| tests/test_fr02.py | 25 |
| tests/test_fr03.py | 17 |
| tests/test_fr04.py | 6 |
| tests/test_fr05.py | 16 |
| tests/test_fr06.py | 9 |
| tests/test_fr07.py | 10 |
| tests/test_fr08.py | 15 |
| tests/test_fr09.py | 13 |
| tests/test_fr10.py | 17 |
| tests/test_config_keys.py | 23 |
| tests/test_logging_and_serve.py | 15 |
| tests/test_nfr02_cors.py | 8 |
| tests/test_nfr08_guards.py | 22 |
| tests/test_bughunt_command_parse.py | 2 |
| tests/test_bughunt_drain_pending.py | 2 |
| tests/test_bughunt_executor_orphan.py | 4 |
| tests/test_bughunt_executor_reap_race.py | 2 |
| tests/test_bughunt_migration_multiresult.py | 1 |
| tests/test_bughunt_output_buffer.py | 2 |
| tests/test_bughunt_run_executor.py | 2 |
| tests/integration/test_nfr10_integration.py | 12 |
| tests/nfr/test_nfr_declared_integration.py | 17 |
| tests/nfr/test_nfr_declared_static.py | 33 |
| **Total** | **296** |

Includes 2 NFR-01 benchmarks (get_task p95 at 10k rows: mean 1.6803 ms; list_tasks limit 50 at 10k rows: mean 2.5187 ms); both passed.

## Warnings (non-failing)
1. `StarletteDeprecationWarning` from `fastapi/testclient.py` (third-party: httpx with starlette.testclient deprecated).
2. `SAWarning` in `test_fr09.py::test_sec_t16_db_url_password_absent_from_logs`: the test intentionally builds a pysqlite URL with a `password` query arg; the driver ignores it. Expected by test design.

## Deferred issues
None. Coverage is 100% (see COVERAGE_REPORT.md).
