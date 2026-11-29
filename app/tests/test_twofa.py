"""Two-factor login: offline TOTP + one-time recovery codes. Nothing here touches the network."""

import base64
import time

import pytest
from fastapi.testclient import TestClient

from app import twofa as tf
from app.security import Auth
from app.tests.conftest import PORT

PIN = "2468"


# ---------------------------------------------------------------- TOTP primitives

def test_totp_rfc6238_vector():
    # RFC 6238 appendix B, SHA1 seed "12345678901234567890", T=59 -> 94287082 (8 digits)
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert tf.totp(secret, at=59, digits=8) == "94287082"
    assert tf.totp(secret, at=1111111109, digits=8) == "07081804"
    assert tf.totp(secret, at=59) == "287082"


def test_totp_window_and_replay():
    s = tf.new_secret()
    now = 1_800_000_000
    code = tf.totp(s, at=now)
    step = tf.totp_match(s, code, at=now)
    assert step == now // 30
    assert tf.totp_match(s, tf.totp(s, at=now - 30), at=now) is not None  # clock drift ±1 step
    assert tf.totp_match(s, tf.totp(s, at=now - 90), at=now) is None
    assert tf.totp_match(s, code, after_step=step, at=now) is None  # same code twice: rejected
    assert tf.totp_match(s, "12ab56", at=now) is None


def test_recovery_code_format_and_normalization():
    codes = {tf.new_recovery_code() for _ in range(50)}
    assert len(codes) == 50  # random, no repeats
    for c in codes:
        assert len(c) == 11 and c[5] == "-"
        assert all(ch in tf.RECOVERY_ALPHABET for ch in c.replace("-", ""))
    assert tf.normalize_recovery(" ABCDE-fghjk ") == "abcdefghjk"
    salt = b"s" * 16
    assert tf._recovery_hash("abcde-fghjk", salt) == tf._recovery_hash("ABCDE FGHJK", salt)


# ---------------------------------------------------------------- API end to end

@pytest.fixture()
def env(tmp_path, offlinic):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    auth.set_pin(PIN)
    two = tf.TwoFactor(tmp_path, auth)
    api = create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth, PORT,
                     twofa=two)
    c = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    c.headers["X-Offlinic-Token"] = c.post("/api/login", json={"pin": PIN}).json()["token"]
    return c, two, tmp_path


def _enable(c):
    """Turn 2FA on; return (TOTP secret, the recovery codes shown once)."""
    r = c.post("/api/2fa/einrichten", json={"pin": PIN})
    assert r.status_code == 200
    data = r.json()
    assert data["otpauth"].startswith("otpauth://totp/Offlinic")
    secret = data["secret"].replace(" ", "")
    r = c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret)})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["aktiv"] is True and out["wiederherstellungscodes_uebrig"] == tf.RECOVERY_N
    assert len(out["wiederherstellungscodes"]) == tf.RECOVERY_N
    return secret, out["wiederherstellungscodes"]


def test_login_requires_second_factor_when_enabled(env):
    c, two, tmp = env
    secret, codes = _enable(c)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    r = anon.post("/api/login", json={"pin": PIN})
    assert r.status_code == 200
    body = r.json()
    assert "token" not in body and body["zweiter_faktor"] == "totp" and body["wiederherstellung"]
    # the ticket is not a session token
    assert anon.get("/api/heute", headers={"X-Offlinic-Token": body["ticket"]}).status_code == 401
    assert anon.post("/api/login/2fa", json={"ticket": body["ticket"], "code": "000000"}).status_code == 401
    code = tf.totp(secret, at=time.time() + 30)  # next step (activation consumed the current one)
    r = anon.post("/api/login/2fa", json={"ticket": body["ticket"], "code": code})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert anon.get("/api/heute", headers={"X-Offlinic-Token": tok}).status_code == 200
    # ticket is single-use and the same code cannot be replayed
    assert anon.post("/api/login/2fa", json={"ticket": body["ticket"], "code": code}).status_code == 401
    t2 = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    assert anon.post("/api/login/2fa", json={"ticket": t2, "code": code}).status_code == 401
    # neither the secret nor any recovery code is in the state file (only scrypt hashes)
    state = (tmp / "twofa.json").read_text()
    assert secret not in state
    assert not any(code in state or code.replace("-", "") in state for code in codes)
    assert oct((tmp / "twofa.json").stat().st_mode & 0o777) == "0o600"


def test_recovery_code_login_is_one_time(env):
    c, two, _ = env
    _, codes = _enable(c)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    path = "/api/login/2fa/wiederherstellung"
    assert anon.post(path, json={"ticket": ticket, "code": "zzzzz-zzzzz"}).status_code == 401
    r = anon.post(path, json={"ticket": ticket, "code": codes[0].upper()})  # case and dash do not matter
    assert r.status_code == 200 and r.json()["token"]
    assert anon.get("/api/heute", headers={"X-Offlinic-Token": r.json()["token"]}).status_code == 200
    # the same code never works twice; the others still do
    t2 = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    assert anon.post(path, json={"ticket": t2, "code": codes[0]}).status_code == 401
    assert anon.post(path, json={"ticket": t2, "code": codes[1]}).status_code == 200
    assert c.get("/api/2fa").json()["wiederherstellungscodes_uebrig"] == tf.RECOVERY_N - 2
    # without the PIN (no ticket) a recovery code is useless
    assert anon.post(path, json={"ticket": "x" * 20, "code": codes[2]}).status_code == 401


def test_new_recovery_codes_need_pin_and_code_and_void_the_old_ones(env):
    """Someone at an unlocked, logged-in Mac must not mint fresh recovery codes for themselves."""
    c, two, _ = env
    secret, old = _enable(c)
    path = "/api/2fa/wiederherstellungscodes"
    assert c.post(path, json={"pin": PIN, "code": "000000"}).status_code == 401
    assert c.post(path, json={"pin": "0000", "code": tf.totp(secret, at=time.time() + 30)}).status_code == 401
    r = c.post(path, json={"pin": PIN, "code": tf.totp(secret, at=time.time() + 30)})
    assert r.status_code == 200, r.text
    new = r.json()["wiederherstellungscodes"]
    assert len(new) == tf.RECOVERY_N and not set(new) & set(old)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    assert anon.post("/api/login/2fa/wiederherstellung", json={"ticket": ticket, "code": old[0]}).status_code == 401
    assert anon.post("/api/login/2fa/wiederherstellung", json={"ticket": ticket, "code": new[0]}).status_code == 200


def test_wrong_recovery_codes_count_against_the_lockout(env):
    c, two, _ = env
    _enable(c)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    tries = 0
    while tries < 5:
        ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
        for _ in range(2):
            anon.post("/api/login/2fa/wiederherstellung", json={"ticket": ticket, "code": "zzzzz-zzzzz"})
            tries += 1
    assert anon.post("/api/login", json={"pin": PIN}).status_code == 429


def test_wrong_codes_share_the_pin_lockout(env):
    c, two, _ = env
    _enable(c)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    codes = 0
    while codes < 5:
        ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
        for _ in range(2):
            anon.post("/api/login/2fa", json={"ticket": ticket, "code": "000000"})
            codes += 1
    r = anon.post("/api/login", json={"pin": PIN})
    assert r.status_code == 429  # locked out even with the right PIN


def test_ticket_attempt_limit(env):
    c, two, _ = env
    _enable(c)
    two.auth.note_failure = lambda: None  # isolate the per-ticket limit from the global lockout
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    for _ in range(tf.TICKET_MAX_TRIES):
        assert anon.post("/api/login/2fa", json={"ticket": ticket, "code": "000000"}).status_code == 401
    good = tf.totp(two_secret(two))
    r = anon.post("/api/login/2fa", json={"ticket": ticket, "code": good})
    assert r.status_code == 401 and "PIN erneut" in r.json()["fehler"]


def two_secret(two):
    from app import keystore

    return keystore.secret_get(two.data_dir, "totp")


def test_disable_needs_pin_and_code(env):
    c, two, tmp = env
    secret, _ = _enable(c)
    assert c.post("/api/2fa/deaktivieren", json={"pin": "0000", "code": "123456"}).status_code == 401
    r = c.post("/api/2fa/deaktivieren", json={"pin": PIN, "code": tf.totp(secret, at=time.time() + 30)})
    assert r.status_code == 200 and r.json()["aktiv"] is False
    assert "recovery" not in (tmp / "twofa.json").read_text()  # recovery codes go with it
    assert "token" in TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}").post(
        "/api/login", json={"pin": PIN}).json()


def test_2fa_settings_require_session(env):
    c, *_ = env
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    for path, body in (("/api/2fa/einrichten", {"pin": PIN}), ("/api/2fa/aktivieren", {"code": "123456"}),
                       ("/api/2fa/wiederherstellungscodes", {"pin": PIN, "code": "123456"})):
        assert anon.post(path, json=body).status_code == 401
    assert anon.get("/api/2fa").status_code == 401


def test_twofa_is_fully_offline():
    """2FA (incl. recovery) uses no network: no HTTP client, no socket, no SMS provider."""
    import ast
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1]
    assert not (app_dir / "vonage_verify.py").exists()
    src = (app_dir / "twofa.py").read_text()
    tree = ast.parse(src)
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
           {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not mods & {"socket", "urllib.request", "http.client", "requests", "httpx", "ssl"}
    assert not any(w in src.lower() for w in ("vonage", "nexmo", "twilio", "sms"))


def test_login_reports_when_recovery_codes_run_low(env):
    """After login the UI gets the remaining count and a 'low' flag at <= RECOVERY_LOW codes."""
    c, two, _ = env
    _, codes = _enable(c)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    path = "/api/login/2fa/wiederherstellung"
    for i in range(tf.RECOVERY_N):
        ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
        r = anon.post(path, json={"ticket": ticket, "code": codes[i]}).json()
        left = tf.RECOVERY_N - i - 1
        assert r["wiederherstellungscodes_uebrig"] == left
        assert r["wiederherstellungscodes_knapp"] is (left <= tf.RECOVERY_LOW)
    info = c.get("/api/2fa").json()
    assert info["wiederherstellungscodes_uebrig"] == 0 and info["wiederherstellungscodes_knapp"] is True


def test_reenable_reuses_kept_entry_no_new_scan(env):
    """Offline, Offlinic cannot delete entries in the phone app and apps add one per scan: turning
    2FA off keeps the secret, turning it on again reuses it, so the app entry keeps working."""
    c, two, _ = env
    r1 = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()
    r1b = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()
    assert r1b["secret"] == r1["secret"] and r1b["otpauth"] == r1["otpauth"]  # no extra dead entry
    assert r1["app_eintrag"].startswith("Offlinic – Praxis (") and r1["eintrag_vorhanden"] is False
    assert ":" not in r1["app_eintrag"].split("Praxis", 1)[1] and r1["alter_app_eintrag"] is None
    secret = r1["secret"].replace(" ", "")
    now = time.time()
    out = c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret, at=now - 30)}).json()
    assert out["app_eintrag"] == r1["app_eintrag"] and out["alter_app_eintrag"] is None

    off = c.post("/api/2fa/deaktivieren", json={"pin": PIN, "code": tf.totp(secret, at=now)}).json()
    assert off["aktiv"] is False and off["app_eintrag_behalten"] == r1["app_eintrag"]
    assert off["behaltener_app_eintrag"] == r1["app_eintrag"]

    r2 = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()
    assert r2["secret"] == r1["secret"] and r2["app_eintrag"] == r1["app_eintrag"]
    assert r2["eintrag_vorhanden"] is True and r2["alter_app_eintrag"] is None
    # an already used code cannot be replayed for the reactivation
    assert c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret, at=now)}).status_code == 401
    on = c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret, at=now + 30)}).json()
    assert on["aktiv"] is True and on["alter_app_eintrag"] is None and len(on["wiederherstellungscodes"]) == 10
    assert c.get("/api/2fa").json()["behaltener_app_eintrag"] is None


def test_new_key_voids_old_entry_and_names_it(env):
    c, two, _ = env
    r1 = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()
    old_secret = r1["secret"].replace(" ", "")
    now = time.time()
    c.post("/api/2fa/aktivieren", json={"code": tf.totp(old_secret, at=now)})
    c.post("/api/2fa/deaktivieren", json={"pin": PIN, "code": tf.totp(old_secret, at=now + 30)})

    c.post("/api/2fa/einrichten", json={"pin": PIN})  # reused first, then the user ticks "new key"
    r2 = c.post("/api/2fa/einrichten", json={"pin": PIN, "neu": True}).json()
    assert r2["secret"] != r1["secret"] and r2["eintrag_vorhanden"] is False
    assert r2["alter_app_eintrag"] == r1["app_eintrag"]
    r2b = c.post("/api/2fa/einrichten", json={"pin": PIN, "neu": True}).json()
    assert r2b["secret"] == r2["secret"]  # showing the new QR again: still no extra entry
    new_secret = r2["secret"].replace(" ", "")
    out = c.post("/api/2fa/aktivieren", json={"code": tf.totp(new_secret)}).json()
    assert out["alter_app_eintrag"] == r1["app_eintrag"]  # UI asks to delete this one in the app
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    tk = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    nxt = time.time() + 30
    if tf.totp(old_secret, at=nxt) != tf.totp(new_secret, at=nxt):
        assert anon.post("/api/login/2fa", json={"ticket": tk, "code": tf.totp(old_secret, at=nxt)}).status_code == 401
    assert anon.post("/api/login/2fa", json={"ticket": tk, "code": tf.totp(new_secret, at=nxt)}).status_code == 200


def test_new_entry_name_unique_per_setup_time(monkeypatch):
    assert tf.new_account_label().startswith("Praxis (")
    assert tf._entry_name(None) == "Offlinic – Praxis"  # setups from before unique names
