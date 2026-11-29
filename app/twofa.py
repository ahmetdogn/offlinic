"""Two-factor login: PIN + authenticator code, with one-time recovery codes. Fully offline.

Design (why it looks like this):
- The second factor is a **TOTP code** (RFC 6238, 6 digits, 30 s) from an authenticator app on the
  practice owner's phone. It is checked locally with HMAC-SHA1: works with Wi-Fi off, so the
  "no outbound connection at runtime" guarantee of Offlinic holds for every login, including recovery.
- **Recovery codes**: when 2FA is switched on, ten one-time codes are shown once (to print or write
  down). Authenticator lost or phone reset -> PIN + one recovery code. Each code works once. Only a
  scrypt hash of each code is stored (`var/twofa.json`); a new set (PIN + app code) voids the old one.
- Every wrong code (TOTP or recovery) counts against the same escalating PIN lockout (`Auth.note_failure`).
- A login ticket (after the correct PIN) lives 2 minutes and allows 5 code attempts; TOTP codes
  cannot be replayed (the last accepted time step is stored).
- The TOTP secret is stored like the database key: macOS Keychain (`app/keystore.py`), file only
  in tests. The state file `var/twofa.json` (mode 600) holds no secret, only recovery-code hashes.
- **No pile of dead entries in the phone app.** Offlinic is offline and cannot delete anything in the
  authenticator app, and apps add a new entry per scan. So turning 2FA off keeps the secret (Keychain)
  and turning it on again reuses it: the existing app entry keeps working, nothing new to scan. Only
  "new key" (secret possibly seen by someone else) makes a new secret, and the UI then names the old,
  now dead entry to delete.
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
from typing import Optional

from app import keystore

ISSUER = "Offlinic"
STEP_S, DIGITS, WINDOW = 30, 6, 1
TICKET_TTL_S, TICKET_MAX_TRIES = 120, 5
RECOVERY_N, RECOVERY_LEN = 10, 10
RECOVERY_LOW = 2  # at or below this many unused codes the UI warns after login and in the 🛡 dialog
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: easy to read off paper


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


def new_account_label() -> str:
    """Account name of the app entry, unique per setup: 'Praxis (29.11.2026 14.05)'.

    Authenticator apps never replace an entry with the same name, they add a second one. With the
    setup time in the name the user can tell the current entry from old, dead ones. No ':' (the
    otpauth label separator)."""
    return f"Praxis ({dt.datetime.now().strftime('%d.%m.%Y %H.%M')})"


def _entry_name(label: Optional[str]) -> Optional[str]:
    """How the entry reads in the app. Setups before unique labels used plain 'Praxis'."""
    return f"{ISSUER} – {label or 'Praxis'}"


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


# --------------------------------------------------------------------------- recovery codes

def new_recovery_code() -> str:
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_LEN))  # ~49.5 bits
    return f"{raw[:5]}-{raw[5:]}"


def normalize_recovery(code: str) -> str:
    return re.sub(r"[\s\-]", "", (code or "").lower())


def _recovery_hash(code: str, salt: bytes) -> str:
    return hashlib.scrypt(normalize_recovery(code).encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32).hex()


# --------------------------------------------------------------------------- state

class TwoFactorError(Exception):
    """User-facing error (German message) with an HTTP status for the API layer."""

    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


class TwoFactor:
    def __init__(self, data_dir: Path, auth):
        self.data_dir = Path(data_dir)
        self.state_file = self.data_dir / "twofa.json"
        self.auth = auth
        self._lock = threading.RLock()
        self._tickets: dict[str, dict] = {}
        self._pending_secret: Optional[str] = None  # enrollment: shown as QR, not yet confirmed
        self._pending_label: Optional[str] = None   # account name of that QR entry in the app
        self._pending_reused = False                # pending secret = the kept one (entry already in the app)
        self._pending_replaces: Optional[str] = None  # entry that dies when the pending secret is activated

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

    def info(self) -> dict:
        st = self._state()
        left = len(st.get("recovery", {}).get("hashes", []))
        return {"aktiv": bool(st.get("aktiv")), "offline_code": "totp",
                "app_eintrag": _entry_name(st.get("konto")) if st.get("aktiv") else None,
                # switched off, secret kept: turning on again reuses this entry (UI offers "new key")
                "behaltener_app_eintrag": (_entry_name(st.get("konto"))
                                           if not st.get("aktiv") and st.get("schluessel_behalten") else None),
                "wiederherstellungscodes_uebrig": left,
                "wiederherstellungscodes_knapp": bool(st.get("aktiv")) and left <= RECOVERY_LOW}

    # ------------------------------------------------------------ recovery codes
    def _new_recovery(self, st: dict) -> list[str]:
        """Put a fresh set of recovery-code hashes into `st` (caller saves) and return the codes."""
        codes = [new_recovery_code() for _ in range(RECOVERY_N)]
        salt = secrets.token_bytes(16)
        st["recovery"] = {"salt": salt.hex(), "hashes": [_recovery_hash(c, salt) for c in codes],
                          "erstellt_am": dt.datetime.now().replace(microsecond=0).isoformat()}
        return codes

    def _use_recovery(self, code: str) -> bool:
        norm = normalize_recovery(code)
        if len(norm) != RECOVERY_LEN or any(ch not in RECOVERY_ALPHABET for ch in norm):
            return False
        with self._lock:
            st = self._state()
            rec = st.get("recovery") or {}
            if not rec.get("hashes"):
                return False
            h = _recovery_hash(norm, bytes.fromhex(rec["salt"]))
            hit = None
            for stored in rec["hashes"]:  # compare against every hash: constant work
                if hmac.compare_digest(stored, h):
                    hit = stored
            if hit is None:
                return False
            rec["hashes"].remove(hit)  # one-time
            self._save(st)
            return True

    def recovery_regenerate(self, pin: str, code: str) -> dict:
        """New set of recovery codes (old ones stop working). Needs PIN + current app code."""
        if not self.aktiv:
            raise TwoFactorError(409, "2FA ist nicht aktiv")
        if not self.auth.verify_pin(pin):
            raise TwoFactorError(401, "PIN falsch")
        if not self._totp_ok(code):
            self.auth.note_failure()
            raise TwoFactorError(401, "Code aus der App stimmt nicht")
        with self._lock:
            st = self._state()
            codes = self._new_recovery(st)
            self._save(st)
        out = self.info()
        out["wiederherstellungscodes"] = codes
        return out

    # ------------------------------------------------------------ enrollment (logged in)
    def totp_begin(self, pin: str, neu: bool = False) -> dict:
        """Start (or show again) the setup. Reuses the kept secret, so the entry already in the
        authenticator app keeps working; `neu=True` makes a new secret (old entry dies on activation)."""
        if not self.auth.verify_pin(pin):
            raise TwoFactorError(401, "PIN falsch")
        kept = keystore.secret_get(self.data_dir, "totp")  # from the last setup (on, or switched off)
        with self._lock:
            st = self._state()
            if neu and self._pending_reused:
                self._pending_secret = None
            # Showing the QR again (button clicked twice, dialog reopened) keeps the pending secret:
            # otherwise every scan leaves one more dead entry in the authenticator app.
            if not self._pending_secret:
                if kept and not neu:
                    self._pending_secret, self._pending_label = kept, st.get("konto")
                    self._pending_reused, self._pending_replaces = True, None
                else:
                    self._pending_secret, self._pending_label = new_secret(), new_account_label()
                    self._pending_reused = False
                    # Offline, the phone app cannot be reached: name the entry that stops working
                    # on activation so the user deletes it there.
                    self._pending_replaces = _entry_name(st.get("konto")) if kept else None
            secret, label = self._pending_secret, self._pending_label
            reused, old = self._pending_reused, self._pending_replaces
        uri = otpauth_uri(secret, label or "Praxis")
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)),
                "otpauth": uri, "qr_svg": qr_svg(uri), "app_eintrag": _entry_name(label),
                "eintrag_vorhanden": reused, "alter_app_eintrag": old}

    def totp_activate(self, code: str) -> dict:
        with self._lock:
            secret, reused, old = self._pending_secret, self._pending_reused, self._pending_replaces
            last = int(self._state().get("last_step", -1)) if reused else -1
        if not secret:
            raise TwoFactorError(409, "Bitte zuerst die Einrichtung starten")
        step = totp_match(secret, code, after_step=last)  # kept secret: no replay of an old code
        if step is None:
            self.auth.note_failure()
            raise TwoFactorError(401, "Code aus der App stimmt nicht. Uhrzeit von Mac und Handy prüfen.")
        keystore.secret_put(self.data_dir, "totp", secret)  # replaces (and so voids) any old secret
        with self._lock:
            st = self._state()
            st.pop("schluessel_behalten", None)
            st.update({"aktiv": True, "last_step": step, "konto": self._pending_label,
                       "aktiviert_am": dt.datetime.now().replace(microsecond=0).isoformat()})
            codes = self._new_recovery(st)
            self._save(st)
            self._clear_pending()
        out = self.info()
        out["alter_app_eintrag"] = old  # now dead: the UI asks to delete it in the app
        out["wiederherstellungscodes"] = codes  # shown once, never again
        return out

    def disable(self, pin: str, code: str) -> dict:
        if not self.auth.verify_pin(pin):
            raise TwoFactorError(401, "PIN falsch")
        if not self._totp_ok(code):
            self.auth.note_failure()
            raise TwoFactorError(401, "Code aus der App stimmt nicht")
        with self._lock:
            st = self._state()
            st["aktiv"], st["schluessel_behalten"] = False, True
            st.pop("recovery", None)  # secret, entry name and last step stay: turning on again reuses them
            self._save(st)
            self._clear_pending()
        out = self.info()
        out["app_eintrag_behalten"] = _entry_name(st.get("konto"))  # keep it: works again when turned on
        return out

    def _clear_pending(self) -> None:
        self._pending_secret = self._pending_label = self._pending_replaces = None
        self._pending_reused = False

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
        return {"zweiter_faktor": "totp", "ticket": tk, "gueltig_s": TICKET_TTL_S,
                "wiederherstellung": self.info()["wiederherstellungscodes_uebrig"] > 0}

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

    def login_recovery(self, ticket: str, code: str) -> str:
        """Second step with a one-time recovery code instead of the app (phone lost)."""
        self.auth.raise_if_locked()
        self._use_ticket(ticket)
        if not self._use_recovery(code):
            self.auth.note_failure()
            raise TwoFactorError(401, "Wiederherstellungscode falsch oder schon benutzt")
        return self._finish(ticket)
