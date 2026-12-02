"""Bug-hunt repro: POST /run must go through the bounded Executor and a safe timeout.

Findings:
  - service/executor.py (+ api/routes_runs.py)#1, service/executor#3,
    api/routes_runs.py#1, service/executor.py#4:
    run_task spawned each run with asyncio.ensure_future(executor.execute(...)), bypassing
    app.state.executor.submit(). The TASKQ_MAX_CONCURRENT semaphore and graceful drain never
    applied, so N concurrent /run calls spawned N unbounded subprocesses (T-13 DoS).
  - api/routes_runs.py#2: with the direct call, execute() read os.environ["TASKQ_TASK_TIMEOUT"]
    with a bare [] after setting the run to 'running'; a missing env var raised KeyError into
    the orphan Future, stranding the run in 'running' forever.
"""
import hashlib
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from taskq_api.app import create_app
from taskq_api.models.api_key import ApiKey
from taskq_api.models.base import Base

KEYS = {"read": "read-key-0000000000000000", "write": "write-key-000000000000000"}
TERMINAL = {"done", "failed", "timeout", "interrupted"}


def _hdr(scope):
    return {"X-API-Key": KEYS[scope]}


def _prepare_db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'runexec.db'}"
    monkeypatch.setenv("TASKQ_DB_URL", url)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        for scope, raw in KEYS.items():
            s.add(ApiKey(id=str(uuid.uuid4()), key_hash=hashlib.sha256(raw.encode()).hexdigest(), scope=scope))
        s.commit()
    engine.dispose()
    return url


def _make_task(client, command, name):
    r = client.post("/v1/tasks", json={"name": name, "command": command}, headers=_hdr("write"))
    assert r.status_code == 201
    return r.json()["id"]


def _runs(client, task_id):
    r = client.get(f"/v1/tasks/{task_id}/runs", headers=_hdr("read"))
    assert r.status_code == 200
    return r.json()["items"]


def test_bughunt_run_path_respects_concurrency_cap(tmp_path, monkeypatch):
    _prepare_db(tmp_path, monkeypatch)
    monkeypatch.setenv("TASKQ_MAX_CONCURRENT", "2")
    monkeypatch.setenv("TASKQ_TASK_TIMEOUT", "10.0")
    with TestClient(create_app()) as client:
        task_id = _make_task(client, "sleep 0.5", "cap-task")
        for _ in range(5):
            assert client.post(f"/v1/tasks/{task_id}/run", headers=_hdr("write")).status_code == 202

        deadline = time.monotonic() + 7.0
        while time.monotonic() < deadline:
            items = _runs(client, task_id)
            if len(items) == 5 and all(i["status"] in TERMINAL for i in items):
                break
            time.sleep(0.05)

        items = _runs(client, task_id)
        assert len(items) == 5 and all(i["status"] == "done" for i in items)
        # The configured Executor must have actually run the work (bypass leaves it at 0)
        # and must never have exceeded the cap.
        peak = client.app.state.executor.peak_running
        assert peak >= 1  # runs went through app.state.executor, not a bare ensure_future
        assert peak <= 2  # TASKQ_MAX_CONCURRENT honoured


def test_bughunt_run_without_task_timeout_env_is_not_stranded(tmp_path, monkeypatch):
    _prepare_db(tmp_path, monkeypatch)
    monkeypatch.delenv("TASKQ_TASK_TIMEOUT", raising=False)
    with TestClient(create_app()) as client:
        task_id = _make_task(client, "echo ok", "notimeout-task")
        assert client.post(f"/v1/tasks/{task_id}/run", headers=_hdr("write")).status_code == 202

        final = None
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            items = _runs(client, task_id)
            if items and items[0]["status"] in TERMINAL:
                final = items[0]["status"]
                break
            time.sleep(0.05)
        assert final == "done"  # a missing env var must not strand the run in 'running'
