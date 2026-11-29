"""SMS login code via Vonage when online; the authenticator stays the offline path.

Vonage is replaced by a fake client here: no test touches the network.
"""

import ast
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import twofa as tf
from app.security import Auth
from app.sms2fa import SmsLogin, masked
from app.tests.conftest import PORT
from app.vonage_verify import VonageError

PIN = "2468"
PHONE = "491511234567"


class FakeVonage:
    def __init__(self):
        self.sent, self.cancelled, self.code, self.offline = [], [], "424242", False

    def start(self, to):
        if self.offline:
            raise VonageError(502, "Keine Verbindung zu Vonage. Die Anmeldung mit der Authenticator-App geht offline.")
        self.sent.append(to)
        return f"req-{len(self.sent):04d}-abcdef"

    def check(self, rid, code):
        return code == self.code

    def cancel(self, rid):
        self.cancelled.append(rid)


@pytest.fixture()
def env(tmp_path, offlinic):
    from app.server import create_app

    auth = Auth(tmp_path / "pin.json")
    auth.set_pin(PIN)
    two = tf.TwoFactor(tmp_path, auth)
    fake = FakeVonage()
    cfg = {"on": True}
    sms = SmsLogin(two, client_factory=lambda creds: fake,
                   creds=lambda: ("key", "secret") if cfg["on"] else None, phone_fn=lambda: PHONE)
    api = create_app(offlinic.engine, offlinic.store, offlinic.analytics, offlinic.ingest, auth, PORT,
                     twofa=two, sms=sms)
    c = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    c.headers["X-Offlinic-Token"] = c.post("/api/login", json={"pin": PIN}).json()["token"]
    secret = c.post("/api/2fa/einrichten", json={"pin": PIN}).json()["secret"].replace(" ", "")
    assert c.post("/api/2fa/aktivieren", json={"code": tf.totp(secret)}).status_code == 200
    anon = TestClient(api, base_url=f"http://127.0.0.1:{PORT}")
    return anon, fake, cfg, secret


def _ticket(anon):
    body = anon.post("/api/login", json={"pin": PIN}).json()
    assert "token" not in body
    return body


def test_every_login_asks_for_second_factor_and_offers_sms(env):
    anon, *_ = env
    for _ in range(2):  # every login, not only the first
        body = _ticket(anon)
        assert body["zweiter_faktor"] == "totp" and body["sms"] is True


def test_sms_code_logs_in(env):
    anon, fake, _, _ = env
    t = _ticket(anon)["ticket"]
    r = anon.post("/api/login/2fa/sms", json={"ticket": t})
    assert r.status_code == 200 and r.json() == {"gesendet": True, "an": masked(PHONE)}
    assert fake.sent == [PHONE]
    assert anon.post("/api/login/2fa/sms/pruefen", json={"ticket": t, "code": "000000"}).status_code == 401
    r = anon.post("/api/login/2fa/sms/pruefen", json={"ticket": t, "code": "424242"})
    assert r.status_code == 200
    assert anon.get("/api/heute", headers={"X-Offlinic-Token": r.json()["token"]}).status_code == 200
    # ticket used up
    assert anon.post("/api/login/2fa/sms/pruefen", json={"ticket": t, "code": "424242"}).status_code == 401


def test_offline_sms_fails_clearly_and_authenticator_still_works(env):
    anon, fake, _, secret = env
    fake.offline = True
    t = _ticket(anon)["ticket"]
    r = anon.post("/api/login/2fa/sms", json={"ticket": t})
    assert r.status_code == 502 and "Authenticator" in r.json()["fehler"]
    code = tf.totp(secret, at=time.time() + 30)  # activation consumed the current step
    assert anon.post("/api/login/2fa", json={"ticket": t, "code": code}).status_code == 200


def test_resend_cancels_previous_code(env):
    anon, fake, _, _ = env
    t = _ticket(anon)["ticket"]
    anon.post("/api/login/2fa/sms", json={"ticket": t})
    anon.post("/api/login/2fa/sms", json={"ticket": t})
    assert len(fake.sent) == 2 and fake.cancelled == ["req-0001-abcdef"]


def test_check_without_send_and_bad_ticket(env):
    anon, *_ = env
    t = _ticket(anon)["ticket"]
    assert anon.post("/api/login/2fa/sms/pruefen", json={"ticket": t, "code": "424242"}).status_code == 400
    assert anon.post("/api/login/2fa/sms", json={"ticket": "x" * 20}).status_code == 401


def test_not_configured(env):
    anon, fake, cfg, _ = env
    cfg["on"] = False
    body = _ticket(anon)
    assert body["sms"] is False
    assert anon.post("/api/login/2fa/sms", json={"ticket": body["ticket"]}).status_code == 503
    assert fake.sent == []


def test_wrong_sms_codes_count_towards_lockout(env):
    anon, _, _, _ = env
    t = _ticket(anon)["ticket"]
    anon.post("/api/login/2fa/sms", json={"ticket": t})
    codes = [anon.post("/api/login/2fa/sms/pruefen", json={"ticket": t, "code": "111111"}).status_code
             for _ in range(6)]
    assert 429 in codes or codes.count(401) == len(codes)  # lockout or ticket exhausted, never a token


def test_network_module_is_lazy_and_bounded():
    """app/vonage_verify.py is imported only inside a function of app/sms2fa.py: starting the app,
    sorting, transcription, chat and the authenticator login never load it."""
    app_dir = Path(__file__).resolve().parents[1]
    importers = []
    for f in app_dir.glob("*.py"):
        tree = ast.parse(f.read_text())
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "app.vonage_verify":
                importers.append((f.name, n.col_offset))
    assert importers and all(name == "sms2fa.py" and col > 0 for name, col in importers)  # inside a function


def test_vonage_client_maps_errors_without_network():
    from app.vonage_verify import VonageVerify

    calls = []

    def transport(method, url, body, headers):
        calls.append((method, url))
        assert url.startswith("https://api.nexmo.com/")
        assert "Basic " in headers["Authorization"]
        return (202, {"request_id": "abcd1234-ef56"}) if method == "POST" and url.endswith("/v2/verify") \
            else (200, {"status": "completed"})

    v = VonageVerify("k", "s", transport=transport)
    rid = v.start(PHONE)
    assert rid == "abcd1234-ef56" and v.check(rid, "123456") is True
    assert [m for m, _ in calls] == ["POST", "POST"]
