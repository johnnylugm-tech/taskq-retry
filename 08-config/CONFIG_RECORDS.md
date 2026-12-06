# CONFIG_RECORDS.md - taskq-retry

> On-demand Lazy Load template.

## 1. Version Information
- Version: vharness-v4-20261204-score99-14-ga574640
- Git Commit: a574640
- Release Date: 2026-12-06

## 2. Runtime Configuration
| Environment | Config |
|-------------|--------|
| Development | `.env.example` values (SQLite `sqlite:///./taskq.db`, pool 5, task timeout 10.0 s, max concurrent 8, drain 30.0 s, rate burst 20 / 5.0 per s, CORS empty = deny all, log INFO/json, listen 127.0.0.1:8000). Migrations: `alembic.ini` points at `sqlite:///.verify-system.db` (used by `make verify-system`). |
| Production | Not provisioned (RELEASE_CHECKLIST PENDING-HUMAN "Production environment provisioned"). Required before deploy: `TASKQ_DB_URL` set to the production DB, `TASKQ_CORS_ORIGINS` set to the explicit allowlist (`*` is refused by `config.cors_origins`), `TASKQ_HOST` set only if the service must listen beyond loopback, and a production `alembic.ini` whose `sqlalchemy.url` points at the production DB (`migrations/env.py` reads only `sqlalchemy.url`, not `TASKQ_DB_URL`). |

## 3. Dependency List
Runtime closure, from `requirements.lock` (direct pins in `requirements.txt`; dev tools in `requirements-dev.txt`):
```
alembic==1.20.0
annotated-doc==0.0.5
annotated-types==0.8.0
anyio==4.15.1
click==8.5.0
fastapi==0.143.0
h11==0.16.0
idna==3.20
mako==1.4.3
markupsafe==3.0.4
opentelemetry-api==1.45.1
pydantic==2.13.5
pydantic-core==2.46.5
sqlalchemy==2.1.4
starlette==1.7.0
typing-extensions==4.16.0
typing-inspection==0.4.4
uvicorn==0.54.0
```

## 4. Environment Variables
Source of truth: `03-development/src/taskq_api/config.py` (readers), SPEC.md §5.1 (defaults), `.env.example` (all 12 declared).

| Variable | Type | Description |
|----------|------|-------------|
| `TASKQ_DB_URL` | secret | DB connection string, may embed a password; must never appear in logs, errors or `/v1/metrics` (NFR-04). Read directly in `app.py:78` and `__main__.py:37`, no default in code (KeyError if unset). |
| `TASKQ_DB_POOL_SIZE` | int | SQLAlchemy pool size, default 5 (FR-06). |
| `TASKQ_TASK_TIMEOUT` | float | Per-run subprocess timeout in seconds. SPEC/.env.example default 10.0; `config.task_timeout()` default 300.0; `executor.py:103` reads it with `os.environ[...]` (no default). |
| `TASKQ_MAX_CONCURRENT` | int | Concurrent background run cap. SPEC/.env.example default 8; `config.max_concurrent()` default 4 (FR-08). |
| `TASKQ_DRAIN_TIMEOUT` | float | Graceful-drain limit on shutdown, default 30.0 s (FR-08). |
| `TASKQ_RATE_BURST` | int | Per-token bucket capacity, default 20 (FR-05). |
| `TASKQ_RATE_PER_SEC` | float | Bucket refill rate, default 5.0 (FR-05). |
| `TASKQ_CORS_ORIGINS` | list | Comma-separated explicit origins; empty denies all; `*` raises (NFR-02). |
| `TASKQ_LOG_LEVEL` | enum | DEBUG / INFO / WARNING / ERROR, default INFO (NFR-04). |
| `TASKQ_LOG_FORMAT` | enum | json / text, default json (NFR-04). |
| `TASKQ_HOST` | string | Listen address, default 127.0.0.1 (not exposed) (NFR-02). |
| `TASKQ_PORT` | int | Listen port 1-65535, default 8000 (NFR-02). |

API keys are not environment variables: they are created by `python -m taskq_api key create --scope <read|write|admin>`, printed once, and stored only as SHA-256 hashes in `api_keys` (FR-03). Feature flags: none exist in this codebase.

## 5. Deployment Log
| Date | Version | Method | Executor |
|------|---------|--------|----------|
| 2026-12-06 | harness-v4-20261204-score99-14-ga574640 | Not deployed: release candidate only; no deployment has been executed and no production environment exists yet | None (no deployment performed) |

## 6. Configuration Change Log
| Phase | Change | Rationale |
|-------|--------|----------|
| Phase 8 | No runtime configuration change. This record was filled from `config.py`, `.env.example`, `requirements.lock`, `alembic.ini` and SPEC.md §5.1. | Phase 8 documents the configuration; it does not alter it. |

## 7. Rollback SOP
No production release exists yet, so there is no previous production version to roll back to; the first deploy's rollback is "stop the service and restore the pre-upgrade DB backup".

**Trigger Condition**: after deploy, `GET /readyz` returns 503 (DB unavailable or `alembic current` != head) and does not recover; or `alembic upgrade head` fails; or `/v1/metrics` / row-count checks show `task_results` rows lost or corrupted after the v3 migration (RISK MP-R10).
**Commands**:
```bash
# 1. Stop the running `python -m taskq_api serve` process (process manager is deployment-specific; not defined in this repo).
# 2. Preferred: restore the full DB backup taken immediately before `alembic upgrade head` (MP-R10 step 1; record its backup ID in the deployment log).
# 3. Schema-only rollback of one step (v3 -> v2 keeps every task_results row per RELEASE_NOTES), using an alembic.ini
#    whose sqlalchemy.url points at the production DB:
python -m alembic -c <production-alembic.ini> downgrade v2
python -m alembic -c <production-alembic.ini> current      # expect: v2
# 4. Check out the previous release tag and restart the service, then verify:
curl -sf http://$TASKQ_HOST:$TASKQ_PORT/healthz
curl -sf http://$TASKQ_HOST:$TASKQ_PORT/readyz
```
Do not use `alembic downgrade base` against production: it drops every table.

## 8. Configuration Compliance
- [ ] Phase 7 risk mitigations implemented
- [ ] Monitoring thresholds configured
- [ ] Circuit breaker enabled

## Human Context (P8 append)

Named owners, rotation dates and the audit-log location are not recorded anywhere in this repository. Owners below are the roles defined in `07-risk/RISK_MITIGATION_PLANS.md` (SVC, API, DATA, OPS, SEC); the project owner must assign a named person to each before release.

### Ownership per config item
| Config item | Owner role | Named person |
|-------------|-----------|--------------|
| `TASKQ_DB_URL`, `TASKQ_DB_POOL_SIZE`, `alembic.ini` / migrations | DATA (code), OPS (production values) | Unassigned (PENDING-HUMAN) |
| `TASKQ_TASK_TIMEOUT`, `TASKQ_MAX_CONCURRENT`, `TASKQ_DRAIN_TIMEOUT` | SVC | Unassigned (PENDING-HUMAN) |
| `TASKQ_RATE_BURST`, `TASKQ_RATE_PER_SEC`, `TASKQ_CORS_ORIGINS`, `TASKQ_HOST`, `TASKQ_PORT` | API (values), SEC (approves CORS/host exposure) | Unassigned (PENDING-HUMAN) |
| `TASKQ_LOG_LEVEL`, `TASKQ_LOG_FORMAT` | OPS | Unassigned (PENDING-HUMAN) |
| API keys (`api_keys` table) | SEC (procedure), OPS (execution) per MP-R3 | Unassigned (PENDING-HUMAN) |
| `requirements.txt` / `requirements.lock` | OPS | Unassigned (PENDING-HUMAN) |

### Secret rotation cadence
- Secrets in scope: `TASKQ_DB_URL` credentials and API keys.
- Cadence: not defined by SPEC or the risk plans; requires a decision by SEC (PENDING-HUMAN).
- Constraint: the CLI only implements `key create`; there is no `key revoke` command. Revocation today means setting `api_keys.revoked_at` directly in the DB (lookup excludes revoked keys, `repository/api_keys.py:23`). MP-R3 requires a rotation/revocation runbook in 08-config or 09-maintenance by 2026-12-18; it does not exist yet.

### Access audit log reference
- Not defined: no audit-log location exists in this repository or SPEC. Application logs follow `TASKQ_LOG_LEVEL` / `TASKQ_LOG_FORMAT` with NFR-04 redaction; where they are retained, and the DB access audit trail, are deployment decisions for OPS (PENDING-HUMAN).
