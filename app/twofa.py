"""Two-factor login: PIN + authenticator code (offline), recovery and phone check via Vonage Verify.

Design (why it looks like this):
- The daily second factor is a **TOTP code** (RFC 6238, 6 digits, 30 s) from an authenticator app
  on the practice owner's phone. It is checked locally with HMAC-SHA1: works with Wi-Fi off, so the
  "no outbound connection at runtime" guarantee of Offlinic still holds for every normal login.
- **Vonage Verify (v2)** is used for the two steps where a phone channel is the right tool and an
  internet connection is acceptable, exactly like `scripts/setup.sh` needs the internet once:
    1. Setup: the owner's mobile number is proven by an SMS code (voice call as fallback), so the
       recovery channel is known to reach the right person before 2FA is switched on.
    2. Recovery: authenticator lost or phone reset -> PIN + an SMS code to the verified number.
  Only the phone number and the brand name "Offlinic" are sent to Vonage. Never patient data.
  `app/vonage_verify.py` is imported lazily by these two flows only, never by classify/transcribe.
- Every wrong code (TOTP or SMS) counts against the same escalating PIN lockout (`Auth.note_failure`).
- A login ticket (after the correct PIN) lives 2 minutes and allows 5 code attempts; TOTP codes
  cannot be replayed (the last accepted time step is stored).
- The TOTP secret is stored like the database key: macOS Keychain (`app/keystore.py`), file only
  in tests. The state file `var/twofa.json` (mode 600) holds no secret.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Callable, Optional

from app import keystore

ISSUER = "Offlinic"
STEP_S, DIGITS, WINDOW = 30, 6, 1
TICKET_TTL_S, TICKET_MAX_TRIES = 120, 5
SMS_TTL_S = 600  # a Vonage request we keep waiting for (Vonage itself expires it earlier)
CODE_RE = re.compile(r"^\d{4,10}$")
PHONE_RE = re.compile(r"^[1-9]\d{6,14}$")  # E.164 without "+"


# --------------------------------------------------------------------------- TOTP (RFC 6238)

def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _b32(secret: str) -> bytes:
    s = secret.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key: bytes, counter: int, digits: int = DIGITS) -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    val = (struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(val).zfill(digits)


def totp(secret: str, at: Optional[float] = None, digits: int = DIGITS) -> str:
    return hotp(_b32(secret), int((time.time() if at is None else at) // STEP_S), digits)


def totp_match(secret: str, code: str, after_step: int = -1, at: Optional[float] = None) -> Optional[int]:
    """Return the matching time step (±WINDOW) if `code` is valid and newer than `after_step`."""
    code = (code or "").strip().replace(" ", "")
    if not re.fullmatch(r"\d{%d}" % DIGITS, code):
        return None
    key = _b32(secret)
    now = int((time.time() if at is None else at) // STEP_S)
    hit = None
    for step in range(now - WINDOW, now + WINDOW + 1):  # check every step: constant work
        if hmac.compare_digest(hotp(key, step), code) and step > after_step:
            hit = step
    return hit


def otpauth_uri(secret: str, account: str) -> str:
    label = urllib.parse.quote(f"{ISSUER}:{account}")
    q = urllib.parse.urlencode({"secret": secret, "issuer": ISSUER, "algorithm": "SHA1",
                                "digits": DIGITS, "period": STEP_S})
    return f"otpauth://totp/{label}?{q}"


def qr_svg(data: str) -> Optional[str]:
    """QR code as an SVG string, generated locally (segno). None if segno is not installed."""
    try:
        import io

        import segno
    except ImportError:
        return None
    buf = io.BytesIO()
    segno.make(data, error="m").save(buf, kind="svg", scale=5, border=2, xmldecl=False,
                                     svgns=True, dark="#071e1b", light="#ffffff")
    return buf.getvalue().decode()


# --------------------------------------------------------------------------- phone numbers

def normalize_phone(raw: str) -> str:
    """'+49 (0)151 2345-678' / '0049151…' / '0151…' -> '491512345678'. Raises ValueError."""
    s = re.sub(r"[\s\-/().]", "", raw or "")
    s = s.replace("+49(0)", "+49").replace("+490", "+49")
    if s.startswith("+"):
        s = s[1:]
    elif s.startswith("00"):
        s = s[2:]
    elif s.startswith("0"):
        s = "49" + s[1:]  # German national format: the practices are in Germany
    if not PHONE_RE.match(s):
        raise ValueError("Bitte eine gültige Mobilnummer angeben, z. B. +49 151 2345678")
    return s


def mask_phone(e164: Optional[str]) -> Optional[str]:
    if not e164:
        return None
    return f"+{e164[:2]} … {e164[-3:]}"


# --------------------------------------------------------------------------- state

class TwoFactorError(Exception):
    """User-facing error (German message) with an HTTP status for the API layer."""

    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


class TwoFactor:
    def __init__(self, data_dir: Path, auth, vonage_factory: Optional[Callable[[], object]] = None):
        self.data_dir = Path(data_dir)
        self.state_file = self.data_dir / "twofa.json"
        self.auth = auth
        self._vonage_factory = vonage_factory
        self._lock = threading.RLock()
        self._tickets: dict[str, dict] = {}
        self._pending_secret: Optional[str] = None  # enrollment: shown as QR, not yet confirmed
        self._sms: dict[str, dict] = {}  # purpose -> {"request_id", "to", "t"}
        self._phone_candidate: Optional[str] = None

    # ------------------------------------------------------------ persistence
    def _state(self) -> dict:
        try:
            return json.loads(self.state_file.read_text())
        except FileNotFoundError:
            return {"aktiv": False}

    def _save(self, st: dict) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_name(f"{self.state_file.name}.{secrets.token_hex(4)}.tmp")
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(st, f)
            os.replace(tmp, self.state_file)
        finally:
            if tmp.exists():
                tmp.unlink()

    @property
    def aktiv(self) -> bool:
        return bool(self._state().get("aktiv"))

    def _vonage(self):
        if self._vonage_factory is not None:
            v = self._vonage_factory()
        else:
            from app.vonage_verify import from_credentials  # lazy: the only network-capable module

            v = from_credentials()
        if v is None:
            raise TwoFactorError(503, "Vonage ist nicht eingerichtet (scripts/vonage_setup.sh). "
                                      "Die Anmeldung mit der Authenticator-App funktioniert trotzdem.")
        return v

    def vonage_configured(self) -> bool:
        if self._vonage_factory is not None:
            return self._vonage_factory() is not None
        return keystore.vonage_credentials() is not None

    def info(self) -> dict:
        st = self._state()
        return {"aktiv": bool(st.get("aktiv")), "telefon": mask_phone(st.get("telefon")),
                "telefon_bestaetigt_am": st.get("telefon_bestaetigt_am"),
                "telefon_kandidat": mask_phone(self._phone_candidate),
                "vonage_verfuegbar": self.vonage_configured(), "offline_code": "totp"}

    # ------------------------------------------------------------ Vonage helpers
    def _sms_start(self, purpose: str, to: str) -> dict:
        v = self._vonage()
        with self._lock:
            old = self._sms.pop(purpose, None)
        if old:
            try:
                v.cancel(old["request_id"])
            except Exception:
                pass
        rid = v.start(to)
        with self._lock:
            self._sms[purpose] = {"request_id": rid, "to": to, "t": time.time()}
        return {"gesendet": True, "an": mask_phone(to), "kanal": "sms, danach Anruf"}

    def _sms_check(self, purpose: str, code: str) -> str:
        """Return the verified number or raise. A wrong code counts as a login failure."""
        if not CODE_RE.match((code or "").strip()):
            raise TwoFactorError(400, "Code fehlt oder hat ein falsches Format")
        with self._lock:
            req = self._sms.get(purpose)
        if not req or time.time() - req["t"] > SMS_TTL_S:
            raise TwoFactorError(410, "Kein gültiger SMS-Code angefordert. Bitte neu anfordern.")
        ok = self._vonage().check(req["request_id"], code.strip())
        if not ok:
            self.auth.note_failure()
            raise TwoFactorError(401, "SMS-Code falsch")
        with self._lock:
            self._sms.pop(purpose, None)
        return req["to"]

    # ------------------------------------------------------------ enrollment (logged in)
    def phone_start(self, raw: str, pin: Optional[str] = None, code: Optional[str] = None) -> dict:
        """Send a confirmation SMS to a (new) recovery number.

        While 2FA is on, the number is the recovery channel: changing it needs the PIN AND a current
        authenticator code, so someone at an unlocked, logged-in Mac cannot redirect SMS recovery to
        their own phone. Wrong PIN/code count against the shared lockout. Before 2FA is on, the
        logged-in session suffices (the onboarding right after the first PIN).
        """
        to = normalize_phone(raw)
        if self.aktiv:
            if not pin or not self.auth.verify_pin(pin):
                raise TwoFactorError(401, "Nummer ändern: PIN falsch oder fehlt")
            if not code or not self._totp_ok(code):
                self.auth.note_failure()
                raise TwoFactorError(401, "Nummer ändern: Code aus der App falsch oder fehlt")
        self._phone_candidate = to
        return self._sms_start("telefon", to)

    def phone_confirm(self, code: str) -> dict:
        to = self._sms_check("telefon", code)
        st = self._state()
        st["telefon"] = to
        st["telefon_bestaetigt_am"] = dt.datetime.now().replace(microsecond=0).isoformat()
        self._save(st)
        self._phone_candidate = None
        return self.info()

    def totp_begin(self, pin: str) -> dict:
        if not self.auth.verify_pin(pin):
            raise TwoFactorError(401, "PIN falsch")
        secret = new_secret()
        with self._lock:
            self._pending_secret = secret
        uri = otpauth_uri(secret, "Praxis")
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)),
                "otpauth": uri, "qr_svg": qr_svg(uri)}

    def totp_activate(self, code: str) -> dict:
        with self._lock:
            secret = self._pending_secret
        if not secret:
            raise TwoFactorError(409, "Bitte zuerst die Einrichtung starten")
        step = totp_match(secret, code)
        if step is None:
            self.auth.note_failure()
            raise TwoFactorError(401, "Code aus der App stimmt nicht. Uhrzeit von Mac und Handy prüfen.")
        keystore.secret_put(self.data_dir, "totp", secret)
        st = self._state()
        st.update({"aktiv": True, "last_step": step,
                   "aktiviert_am": dt.datetime.now().replace(microsecond=0).isoformat()})
        self._save(st)
        with self._lock:
            self._pending_secret = None
        out = self.info()
        out["ohne_wiederherstellung"] = not st.get("telefon")
        return out

    def disable(self, pin: str, code: str) -> dict:
        if not self.auth.verify_pin(pin):
            raise TwoFactorError(401, "PIN falsch")
        if not self._totp_ok(code):
            self.auth.note_failure()
            raise TwoFactorError(401, "Code aus der App stimmt nicht")
        st = self._state()
        st["aktiv"] = False
        st.pop("last_step", None)
        self._save(st)
        keystore.secret_delete(self.data_dir, "totp")
        return self.info()

    def _totp_ok(self, code: str) -> bool:
        secret = keystore.secret_get(self.data_dir, "totp")
        if not secret:
            return False
        with self._lock:
            st = self._state()
            step = totp_match(secret, code, after_step=int(st.get("last_step", -1)))
            if step is None:
                return False
            st["last_step"] = step  # no replay of the same code
            self._save(st)
            return True

    # ------------------------------------------------------------ login (second step)
    def issue_ticket(self) -> dict:
        tk = secrets.token_urlsafe(24)
        with self._lock:
            now = time.time()
            self._tickets = {k: v for k, v in self._tickets.items() if now - v["t"] < TICKET_TTL_S}
            self._tickets[tk] = {"t": now, "tries": 0}
        st = self._state()
        return {"zweiter_faktor": "totp", "ticket": tk, "gueltig_s": TICKET_TTL_S,
                "wiederherstellung_sms": bool(st.get("telefon")), "an": mask_phone(st.get("telefon"))}

    def _use_ticket(self, ticket: str) -> None:
        with self._lock:
            tk = self._tickets.get(ticket or "")
            if not tk or time.time() - tk["t"] > TICKET_TTL_S:
                self._tickets.pop(ticket or "", None)
                raise TwoFactorError(401, "Anmeldung abgelaufen. Bitte PIN erneut eingeben.")
            tk["tries"] += 1
            if tk["tries"] > TICKET_MAX_TRIES:
                self._tickets.pop(ticket, None)
                raise TwoFactorError(401, "Zu viele falsche Codes. Bitte PIN erneut eingeben.")

    def _finish(self, ticket: str) -> str:
        with self._lock:
            self._tickets.pop(ticket, None)
        return self.auth.issue_token()

    def login_totp(self, ticket: str, code: str) -> str:
        self.auth.raise_if_locked()
        self._use_ticket(ticket)
        if not self._totp_ok(code):
            self.auth.note_failure()
            raise TwoFactorError(401, "Code falsch")
        return self._finish(ticket)

    def recovery_start(self, ticket: str) -> dict:
        self.auth.raise_if_locked()
        with self._lock:
            if ticket not in self._tickets:
                raise TwoFactorError(401, "Anmeldung abgelaufen. Bitte PIN erneut eingeben.")
        to = self._state().get("telefon")
        if not to:
            raise TwoFactorError(409, "Keine bestätigte Mobilnummer hinterlegt")
        return self._sms_start(f"login:{ticket}", to)

    def recovery_check(self, ticket: str, code: str) -> str:
        self.auth.raise_if_locked()
        self._use_ticket(ticket)
        self._sms_check(f"login:{ticket}", code)
        return self._finish(ticket)
