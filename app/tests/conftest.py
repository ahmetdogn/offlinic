"""Test fixtures: an isolated Offlinic instance (temp data dir, mocked models, real SQLite + chDB)."""

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="offlinic-test-"))
os.environ["OFFLINIC_DATA_DIR"] = str(_TMP / "var")
os.environ["OFFLINIC_INBOX_DIR"] = str(_TMP / "inbox")
os.environ.setdefault("OFFLINIC_MOCK", "1")
os.environ["OFFLINIC_KEYCHAIN"] = "0"  # tests use var/db.key, never the login Keychain
os.environ["OFFLINIC_ALLOW_FILE_KEY"] = "1"  # explicit opt-in to the insecure file key (tests only)

PORT = 47811
PIN = "4711"


@pytest.fixture(scope="session")
def offlinic():
    from app.main import App

    a = App(port=PORT, mock=os.environ.get("OFFLINIC_MOCK") == "1", seed=True, watch=False)
    a.load_models()
    a.auth.set_pin(PIN)
    yield a
    a.ingest.stop()


@pytest.fixture(scope="session")
def client(offlinic):
    from fastapi.testclient import TestClient

    c = TestClient(offlinic.api, base_url=f"http://127.0.0.1:{PORT}")
    token = c.post("/api/login", json={"pin": PIN}).json()["token"]
    c.headers["X-Offlinic-Token"] = token
    return c


@pytest.fixture(scope="session")
def anon(offlinic):
    from fastapi.testclient import TestClient

    return TestClient(offlinic.api, base_url=f"http://127.0.0.1:{PORT}")


def wait_job(client, job_id, timeout=120):
    import time

    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/job/{job_id}").json()
        if j["status"] in ("fertig", "fehler"):
            return j
        time.sleep(0.1)
    raise TimeoutError(job_id)
