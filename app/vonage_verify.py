"""Minimal Vonage Verify v2 client (stdlib only). Imported lazily by app/twofa.py, nowhere else.

This is the ONLY module of the running app that can open an outbound connection, and only to
api.nexmo.com, and only when a person explicitly asks for an SMS code (2FA setup or recovery).
Payload: the phone number and the brand "Offlinic". Never message content or patient data.

API: https://developer.vonage.com/en/api/verify.v2
  POST   /v2/verify                {brand, workflow:[{channel, to}], code_length, locale}  -> 202 {request_id}
  POST   /v2/verify/{request_id}   {code}                                                  -> 200 {status: completed}
  DELETE /v2/verify/{request_id}                                                           -> 204
Auth: HTTP Basic with API key + secret (stored in the macOS Keychain, see scripts/vonage_setup.sh).
"""

from __future__ import annotations

import base64
import json
import logging
import re
import ssl
import urllib.error
import urllib.request
from typing import Callable, Optional

log = logging.getLogger("offlinic.vonage")

BASE_URL = "https://api.nexmo.com"
BRAND = "Offlinic"
TIMEOUT_S = 15
_RID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


from app.twofa import TwoFactorError


class VonageError(TwoFactorError):
    """Vonage failure, mapped to a German message and an HTTP status for the local API."""


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # python.org builds on macOS ship without a CA bundle

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


Transport = Callable[[str, str, Optional[dict], dict], tuple[int, dict]]


def _urllib_transport(method: str, url: str, body: Optional[dict], headers: dict) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=_ssl_context()) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise VonageError(502, "Keine Verbindung zu Vonage. Für SMS-Codes wird kurz Internet "
                               "gebraucht; die Anmeldung mit der Authenticator-App geht offline.") from e


class VonageVerify:
    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL,
                 transport: Transport = _urllib_transport, voice_fallback: bool = True):
        self._auth = "Basic " + base64.b64encode(f"{api_key}:{api_secret}".encode()).decode()
        self.base_url = base_url.rstrip("/")
        self._t = transport
        self.voice_fallback = voice_fallback

    def _call(self, method: str, path: str, body: Optional[dict] = None) -> tuple[int, dict]:
        headers = {"Authorization": self._auth, "Accept": "application/json",
                   "User-Agent": "offlinic-2fa/1"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        return self._t(method, self.base_url + path, body, headers)

    def start(self, to: str) -> str:
        """Send a code to `to` (E.164 digits). SMS first, voice call after 2 min. Returns request_id."""
        workflow = [{"channel": "sms", "to": to}]
        if self.voice_fallback:
            workflow.append({"channel": "voice", "to": to})
        status, data = self._call("POST", "/v2/verify", {
            "brand": BRAND, "locale": "de-de", "code_length": 6, "channel_timeout": 120,
            "workflow": workflow})
        if status == 202 and _RID.match(str(data.get("request_id", ""))):
            log.info("vonage verify started (to=+%s…%s)", to[:2], to[-3:])
            return data["request_id"]
        raise VonageError(*_explain(status, data))

    def check(self, request_id: str, code: str) -> bool:
        if not _RID.match(request_id or ""):
            raise VonageError(400, "Ungültige Anfrage")
        status, data = self._call("POST", f"/v2/verify/{request_id}", {"code": code})
        if status == 200 and data.get("status") == "completed":
            return True
        if status in (400, 422):  # wrong code / malformed code (e.g. empty): never "number rejected"
            return False
        raise VonageError(*_explain(status, data))

    def cancel(self, request_id: str) -> None:
        if _RID.match(request_id or ""):
            self._call("DELETE", f"/v2/verify/{request_id}")


def _explain(status: int, data: dict) -> tuple[int, str]:
    detail = str(data.get("title") or data.get("detail") or "")[:120]
    if status == 401:
        return 503, "Vonage-Zugangsdaten ungültig (scripts/vonage_setup.sh)"
    if status == 409:
        return 409, "Für diese Nummer läuft schon eine Prüfung. Bitte kurz warten."
    if status in (404, 410):
        return 410, "Der SMS-Code ist abgelaufen. Bitte neu anfordern."
    if status == 429:
        return 429, "Zu viele Anfragen bei Vonage. Bitte später erneut versuchen."
    if status == 422:
        return 400, f"Vonage lehnt die Nummer ab: {detail}" if detail else "Vonage lehnt die Nummer ab"
    return 502, f"Vonage-Fehler {status}{': ' + detail if detail else ''}"


def from_credentials() -> Optional[VonageVerify]:
    from app import keystore

    creds = keystore.vonage_credentials()
    if not creds:
        return None
    return VonageVerify(*creds)
