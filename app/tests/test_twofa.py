"""Two-factor login: offline TOTP + Vonage Verify (phone check at setup, SMS recovery).

Vonage is replaced by a fake transport: the tests never open a network connection.
"""

import base64
import time

import pytest
from fastapi.testclient import TestClient

from app import twofa as tf
from app.security import Auth
from app.tests.conftest import PORT
from app.vonage_verify import VonageError, VonageVerify

PIN = "2468"


class FakeVonage:
    """Records the HTTP calls VonageVerify makes and answers like Verify v2."""

    def __init__(self):
        self.calls, self.codes, self.n = [], {}, 0

    def __call__(self, method, url, body, headers):
        self.calls.append((method, url, body, headers))
        if method == "POST" and url.endswith("/v2/verify"):
            self.n += 1
            rid = f"aaaaaaaa-0000-0000-0000-{self.n:012d}"
            self.codes[rid] = "135790"
            return 202, {"request_id": rid}
        if method == "POST" and "/v2/verify/" in url:
            rid = url.rsplit("/", 1)[1]
            if rid not in self.codes:
                return 404, {"title": "Not Found"}
            if body["code"] == self.codes[rid]:
                del self.codes[rid]
                return 200, {"request_id": rid, "status": "completed"}
            return 400, {"title": "Invalid Code"}
        if method == "DELETE":
            return 204, {}
        return 500, {}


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


def test_phone_normalization():
    assert tf.normalize_phone("+49 151 2345-678") == "491512345678"
    assert tf.normalize_phone("0151 2345678") == "491512345678"
    assert tf.normalize_phone("+49 (0)151 2345678") == "491512345678"
    assert tf.normalize_phone("0049 151 2345678") == "491512345678"
    assert tf.mask_phone("491512345678") == "+49 … 678"
    with pytest.raises(ValueError):
        tf.normalize_phone("12")


def test_vonage_client_contract():
    fake = FakeVonage()
    v = VonageVerify("key", "sec", transport=fake)
    rid = v.start("491512345678")
    method, url, body, headers = fake.calls[0]
    assert (method, url) == ("POST", "https://api.nexmo.com/v2/verify")
    assert headers["Authorization"] == "Basic " + base64.b64encode(b"key:sec").decode()
    assert body["brand"] == "Offlinic" and body["locale"] == "de-de"
    assert [w["channel"] for w in body["workflow"]] == ["sms", "voice"]
    assert set(body) == {"brand", "locale", "code_length", "channel_timeout", "workflow"}  # no patient data
    assert v.check(rid, "000000") is False
    bad = VonageVerify("key", "sec", transport=lambda *a: (422, {"title": "Invalid params"}))
    assert bad.check(rid, "") is False  # an empty code is "wrong code", not "number rejected"
    assert v.check(rid, "135790") is True
    with pytest.raises(VonageError) as e:
        v.check(rid, "135790")  # already used -> 404 -> expired
    assert e.value.status == 410


# ---------------------------------------------------------------- API end to end

@pytest.fixture()
def env(tmp_path, offlinic):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    auth.set_pin(PIN)
    fake = FakeVonage()
    two = tf.TwoFactor(tmp_path, auth, vonage_factory=lambda: VonageVerify("k", "s", transport=fake))
    api = create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth, PORT,
                     twofa=two)
    c = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    c.headers["X-Offlinic-Token"] = c.post("/api/login", json={"pin": PIN}).json()["token"]
    return c, two, fake, tmp_path


def _enable(c, two, fake, with_phone=True):
    if with_phone:
        r = c.post("/api/2fa/telefon", json={"telefon": "+49 151 2345678"})
        assert r.status_code == 200, r.text
        assert r.json()["an"] == "+49 … 678"
        assert c.post("/api/2fa/telefon/bestaetigen", json={"code": "999999"}).status_code == 401
        assert c.post("/api/2fa/telefon/bestaetigen", json={"code": "135790"}).status_code == 200
    r = c.post("/api/2fa/einrichten", json={"pin": PIN})
    assert r.status_code == 200
    data = r.json()
    assert data["otpauth"].startswith("otpauth://totp/Offlinic")
    secret = data["secret"].replace(" ", "")
    r = c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret)})
    assert r.status_code == 200, r.text
    assert r.json()["aktiv"] is True
    return secret


def test_login_requires_second_factor_when_enabled(env):
    c, two, fake, tmp = env
    secret = _enable(c, two, fake)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    r = anon.post("/api/login", json={"pin": PIN})
    assert r.status_code == 200
    body = r.json()
    assert "token" not in body and body["zweiter_faktor"] == "totp" and body["wiederherstellung_sms"]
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
    # secret is not in the state file
    assert secret not in (tmp / "twofa.json").read_text()
    assert oct((tmp / "twofa.json").stat().st_mode & 0o777) == "0o600"


def test_sms_recovery_via_vonage(env):
    c, two, fake, _ = env
    _enable(c, two, fake)
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    ticket = anon.post("/api/login", json={"pin": PIN}).json()["ticket"]
    n = len(fake.calls)
    r = anon.post("/api/login/2fa/sms", json={"ticket": ticket})
    assert r.status_code == 200 and r.json()["an"] == "+49 … 678"
    assert fake.calls[n][2]["workflow"][0]["to"] == "491512345678"
    assert anon.post("/api/login/2fa/sms/pruefen", json={"ticket": ticket, "code": "111111"}).status_code == 401
    r = anon.post("/api/login/2fa/sms/pruefen", json={"ticket": ticket, "code": "135790"})
    assert r.status_code == 200 and r.json()["token"]
    # without PIN (no ticket) no SMS can be triggered: nobody can spam the owner's phone
    assert anon.post("/api/login/2fa/sms", json={"ticket": "x" * 20}).status_code == 401


def test_wrong_codes_share_the_pin_lockout(env):
    c, two, fake, _ = env
    _enable(c, two, fake, with_phone=False)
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
    c, two, fake, _ = env
    _enable(c, two, fake, with_phone=False)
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
    c, two, fake, _ = env
    secret = _enable(c, two, fake, with_phone=False)
    assert c.post("/api/2fa/deaktivieren", json={"pin": "0000", "code": "123456"}).status_code == 401
    r = c.post("/api/2fa/deaktivieren", json={"pin": PIN, "code": tf.totp(secret, at=time.time() + 30)})
    assert r.status_code == 200 and r.json()["aktiv"] is False
    assert "token" in TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}").post(
        "/api/login", json={"pin": PIN}).json()


def test_2fa_settings_require_session(env):
    c, *_ = env
    anon = TestClient(c.app, base_url=f"http://127.0.0.1:{PORT}")
    for path, body in (("/api/2fa/telefon", {"telefon": "+491512345678"}), ("/api/2fa/einrichten", {"pin": PIN}),
                       ("/api/2fa/aktivieren", {"code": "123456"})):
        assert anon.post(path, json=body).status_code == 401
    assert anon.get("/api/2fa").status_code == 401


def test_without_vonage_totp_still_works_and_phone_step_says_why(tmp_path, offlinic):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    auth.set_pin(PIN)
    two = tf.TwoFactor(tmp_path, auth, vonage_factory=lambda: None)
    c = TestClient(create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth,
                              PORT, twofa=two), base_url=f"http://127.0.0.1:{PORT}")
    c.headers["X-Offlinic-Token"] = c.post("/api/login", json={"pin": PIN}).json()["token"]
    assert c.get("/api/2fa").json()["vonage_verfuegbar"] is False
    r = c.post("/api/2fa/telefon", json={"telefon": "+491512345678"})
    assert r.status_code == 503 and "Authenticator" in r.json()["fehler"]
    secret = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()["secret"].replace(" ", "")
    r = c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret)})
    assert r.json()["aktiv"] and r.json()["ohne_wiederherstellung"]


def test_vonage_module_not_loaded_by_the_app_hot_path():
    import ast
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1]
    for f in app_dir.glob("*.py"):
        if f.name in ("twofa.py", "vonage_verify.py"):
            continue
        tree = ast.parse(f.read_text())
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert "app.vonage_verify" not in mods, f.name
    src = (app_dir / "twofa.py").read_text()
    assert "\nfrom app.vonage_verify" not in src and "\nimport urllib.request" not in src


def test_changing_recovery_number_needs_pin_and_code_while_2fa_is_on(env):
    """Someone at an unlocked, logged-in Mac must not redirect SMS recovery to their own phone."""
    c, two, fake, _ = env
    secret = _enable(c, two, fake)  # 2FA on, number +49 … 678 verified
    n = len(fake.calls)
    attacker = {"telefon": "+49 170 9999999"}
    assert c.post("/api/2fa/telefon", json=attacker).status_code == 401
    assert c.post("/api/2fa/telefon", json={**attacker, "pin": PIN}).status_code == 401
    assert c.post("/api/2fa/telefon", json={**attacker, "pin": PIN, "code": "000000"}).status_code == 401
    assert c.post("/api/2fa/telefon", json={**attacker, "pin": "0000", "code": tf.totp(secret)}).status_code == 401
    assert len(fake.calls) == n  # no SMS was sent to the new number
    assert c.get("/api/2fa").json()["telefon"] == "+49 … 678"
    # the owner, with PIN + current code, can change it (then proves the new phone by SMS)
    r = c.post("/api/2fa/telefon", json={"telefon": "+49 170 1234567", "pin": PIN,
                                         "code": tf.totp(secret, at=time.time() + 30)})
    assert r.status_code == 200, r.text
    assert c.post("/api/2fa/telefon/bestaetigen", json={"code": "135790"}).status_code == 200
    assert c.get("/api/2fa").json()["telefon"] == "+49 … 567"
