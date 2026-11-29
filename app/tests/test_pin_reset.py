"""Forgot PIN: reset only after macOS confirmed the Mac's owner (Touch ID / Mac password). Offline.

The macOS dialog itself is replaced by a stub here (tests must not wait for a finger); the real
helper is checked by hand (docs/security/SECURITY.md).
"""

import time

import pytest
from fastapi.testclient import TestClient

from app import deviceauth
from app import twofa as tf
from app.security import Auth
from app.tests.conftest import PORT

PIN, NEW = "2468", "13579"


@pytest.fixture()
def env(tmp_path, offlinic, monkeypatch):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    auth.set_pin(PIN)
    two = tf.TwoFactor(tmp_path, auth)
    api = create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth, PORT, twofa=two)
    c = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    calls = []
    state = {"ok": True, "available": True}
    monkeypatch.setattr(deviceauth, "available", lambda: state["available"])
    monkeypatch.setattr(deviceauth, "confirm", lambda reason: calls.append(reason) or state["ok"])
    return c, auth, two, state, calls


def test_reset_after_owner_confirmed(env):
    c, auth, _, _, calls = env
    tok = c.post("/api/login", json={"pin": PIN}).json()["token"]
    assert c.get("/api/status").json()["pin_reset"] is True
    r = c.post("/api/pin/reset", json={"pin": NEW})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "zweiter_faktor": False}
    assert "token" not in r.json()  # no session from a reset: log in normally
    assert len(calls) == 1  # macOS was asked exactly once
    assert c.get("/api/heute", headers={"X-Offlinic-Token": tok}).status_code == 401  # old session ended
    assert c.post("/api/login", json={"pin": PIN}).status_code == 401  # old PIN gone
    assert "token" in c.post("/api/login", json={"pin": NEW}).json()


def test_not_confirmed_leaves_pin_unchanged(env):
    c, _, _, state, _ = env
    state["ok"] = False
    r = c.post("/api/pin/reset", json={"pin": NEW})
    assert r.status_code == 401
    assert "token" in c.post("/api/login", json={"pin": PIN}).json()
    assert c.post("/api/login", json={"pin": NEW}).status_code == 401


def test_invalid_pin_is_rejected_before_asking_macos(env):
    c, _, _, _, calls = env
    assert c.post("/api/pin/reset", json={"pin": "12ab"}).status_code in (400, 422)
    assert calls == []


def test_unavailable_without_helper(env):
    c, _, _, state, calls = env
    state["available"] = False
    assert c.get("/api/status").json()["pin_reset"] is False
    assert c.post("/api/pin/reset", json={"pin": NEW}).status_code == 503
    assert calls == []


def test_dialog_already_open(env, monkeypatch):
    c, *_ = env

    def busy(reason):
        raise deviceauth.Busy()
    monkeypatch.setattr(deviceauth, "confirm", busy)
    assert c.post("/api/pin/reset", json={"pin": NEW}).status_code == 409


def test_reset_clears_lockout(env):
    c, auth, _, _, _ = env
    for _ in range(5):
        c.post("/api/login", json={"pin": "0000"})
    assert c.post("/api/login", json={"pin": PIN}).status_code == 429  # locked out
    assert c.post("/api/pin/reset", json={"pin": NEW}).status_code == 200
    assert "token" in c.post("/api/login", json={"pin": NEW}).json()


def test_reset_does_not_bypass_2fa(env):
    c, _, two, _, _ = env
    c.headers["X-Offlinic-Token"] = c.post("/api/login", json={"pin": PIN}).json()["token"]
    secret = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()["secret"].replace(" ", "")
    assert c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret)}).status_code == 200
    del c.headers["X-Offlinic-Token"]
    r = c.post("/api/pin/reset", json={"pin": NEW})
    assert r.status_code == 200 and r.json()["zweiter_faktor"] is True
    body = c.post("/api/login", json={"pin": NEW}).json()
    assert "token" not in body and body["zweiter_faktor"]  # still needs the authenticator
    code = tf.totp(secret, at=time.time() + 30)
    assert c.post("/api/login/2fa", json={"ticket": body["ticket"], "code": code}).status_code == 200


def test_no_reset_before_first_pin(tmp_path, offlinic, monkeypatch):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    api = create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth, PORT)
    c = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    monkeypatch.setattr(deviceauth, "available", lambda: True)
    monkeypatch.setattr(deviceauth, "confirm", lambda reason: True)
    assert c.post("/api/pin/reset", json={"pin": NEW}).status_code == 409  # first run: enrollment code path only
    assert not auth.pin_set()


def test_helper_missing_means_not_available(monkeypatch, tmp_path):
    monkeypatch.setattr(deviceauth, "HELPER", tmp_path / "nope")
    assert deviceauth.available() is False
    assert deviceauth.confirm("x") is False
