import os
import signal
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import pytest  # noqa: E402

# NFR-01 tests use the `benchmark` fixture. Mutation testing runs with
# PYTEST_DISABLE_PLUGIN_AUTOLOAD=1, which drops pytest-benchmark; register it explicitly then.
# (`pytest_plugins` is not usable here: pytest rejects it outside the rootdir conftest.)
def pytest_addoption(parser, pluginmanager):
    if not pluginmanager.hasplugin("benchmark"):
        pluginmanager.import_plugin("pytest_benchmark.plugin")


@pytest.fixture(autouse=True)
def _generous_rate_limit(monkeypatch):
    """[FR-05] Keep other FRs' tests clear of the rate limiter; test_fr05 overrides these."""
    monkeypatch.setenv("TASKQ_RATE_BURST", "100000")
    monkeypatch.setenv("TASKQ_RATE_PER_SEC", "100000")


def pytest_configure(config):
    """NFR-08: under mutation testing one failing test already kills the mutant, so stop at the first."""
    if os.environ.get("HARNESS_MUTATION_BASELINE") == "1":
        config.option.maxfail = 1


@pytest.fixture(autouse=True)
def _hang_guard():
    """NFR-08: turn a hung test into a failure after 8s so a broken executor cannot stall the suite."""
    def _expired(signum, frame):
        raise TimeoutError("test exceeded 8s")

    previous = signal.signal(signal.SIGALRM, _expired)
    signal.setitimer(signal.ITIMER_REAL, 8, 1)  # repeat: a sibling task may still spin after the first alarm is absorbed
    yield
    signal.setitimer(signal.ITIMER_REAL, 0)
    signal.signal(signal.SIGALRM, previous)


def stamp_head(engine):
    """[FR-09] Mark a `create_all` test DB as migrated to head, so /readyz (which fails
    closed on a missing/old `alembic_version`, SPEC.md:157/160) reports ready."""
    from sqlalchemy import text

    from taskq_api.service.health import head_revision

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)"))
        conn.execute(text("DELETE FROM alembic_version"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": head_revision()})
