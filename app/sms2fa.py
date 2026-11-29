"""Second login step by SMS (Vonage Verify) when the Mac is online; the authenticator stays the offline path.

How a login works with two-factor login on (app/twofa.py):
  PIN -> ticket -> second factor: authenticator code (offline, always possible)
                                  or one-time recovery code (offline)
                                  or SMS code via Vonage (this module; needs internet for that moment)

Privacy and the offline promise:
- The SMS path is the ONLY place where the running app can connect anywhere (api.nexmo.com, via
  app/vonage_verify.py, imported lazily here and nowhere else; scripts/offline_check.sh enforces it).
- Vonage receives only the practice owner's phone number and the brand "Offlinic", never message
  content or patient data. Sorting, transcription, chat, search and the authenticator login never
  touch the network: with Wi-Fi off, logging in with the authenticator works as before.
- Credentials and the phone number live in the macOS login Keychain (scripts/vonage_setup.sh), or in
  VONAGE_API_KEY / VONAGE_API_SECRET / OFFLINIC_2FA_PHONE (e.g. .env). Never in the repo.
"""
from __future__ import annotations

import os
import re
import subprocess
import threading
from typing import Callable, Optional

from app.twofa import TwoFactor, TwoFactorError

KEYCHAIN_SERVICE = "Offlinic Vonage"  # account "vonage" = "<key>:<secret>", account "phone" = "+49…"
_PHONE = re.compile(r"^\+?[1-9]\d{7,14}$")


def _keychain(account: str) -> str:
    if os.environ.get("OFFLINIC_KEYCHAIN", "1") == "0":
        return ""
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", account, "-w"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def credentials() -> Optional[tuple[str, str]]:
    key, sec = os.environ.get("VONAGE_API_KEY", ""), os.environ.get("VONAGE_API_SECRET", "")
    if key and sec:
        return key, sec
    val = _keychain("vonage")
    if ":" in val:
        k, s = val.split(":", 1)
        if k and s:
            return k, s
    return None


def phone() -> Optional[str]:
    p = (os.environ.get("OFFLINIC_2FA_PHONE") or _keychain("phone")).replace(" ", "")
    return p.lstrip("+") if _PHONE.match(p) else None  # Vonage wants E.164 digits without "+"


def masked(p: str) -> str:
    return f"+{p[:2]} ••• {p[-3:]}"


class SmsLogin:
    """SMS as an alternative second factor on an existing login ticket (TwoFactor.issue_ticket)."""

    def __init__(self, twofa: TwoFactor, client_factory: Optional[Callable] = None,
                 creds: Callable = credentials, phone_fn: Callable = phone):
        self.twofa = twofa
        self._creds, self._phone = creds, phone_fn
        self._factory = client_factory
        self._requests: dict[str, str] = {}  # ticket -> Vonage request_id
        self._lock = threading.Lock()

    def configured(self) -> bool:
        return bool(self._creds() and self._phone())

    def _client(self):
        if self._factory is not None:
            return self._factory(self._creds())
        from app.vonage_verify import from_credentials  # the only import of the network module
        return from_credentials(self._creds())

    def start(self, ticket: str) -> dict:
        """Send an SMS code for this login. Needs internet now; raises a clear error when offline."""
        if not self.configured():
            raise TwoFactorError(503, "SMS-Anmeldung ist nicht eingerichtet (scripts/vonage_setup.sh)")
        self.twofa.auth.raise_if_locked()
        self.twofa._use_ticket(ticket)  # valid, unexpired ticket; counts as one try
        to = self._phone()
        client = self._client()
        with self._lock:
            old = self._requests.pop(ticket, None)
        if old:
            try:
                client.cancel(old)
            except Exception:  # noqa: BLE001 - best effort, a new code is requested anyway
                pass
        rid = client.start(to)
        with self._lock:
            self._requests[ticket] = rid
        return {"gesendet": True, "an": masked(to)}

    def check(self, ticket: str, code: str) -> str:
        self.twofa.auth.raise_if_locked()
        self.twofa._use_ticket(ticket)
        with self._lock:
            rid = self._requests.get(ticket)
        if not rid:
            raise TwoFactorError(400, "Bitte zuerst einen SMS-Code anfordern")
        if not re.fullmatch(r"\d{4,10}", code or "") or not self._client().check(rid, code):
            self.twofa.auth.note_failure()
            raise TwoFactorError(401, "Code falsch")
        with self._lock:
            self._requests.pop(ticket, None)
        return self.twofa._finish(ticket)
