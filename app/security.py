"""Local security controls.

- PIN login at app start (scrypt hash in var/pin.json, mode 600).
- Optional second factor (app/twofa.py): authenticator code checked offline, one-time recovery
  codes for a lost phone (also offline). Wrong codes share the PIN lockout below.
- Per-session token returned by /api/login; required as header X-Offlinic-Token on every /api call.
  A website open in the user's browser cannot read it (no CORS) and cannot set custom headers on a
  "simple" cross-site request, so CSRF fails.
- Host header must be 127.0.0.1:<port> or localhost:<port>: defeats DNS rebinding.
- Origin, when present, must be our own origin.
- Upload validation: size cap, extension allow-list, magic-byte sniffing; client file names ignored.
- Inbox paths: only regular files directly inside the inbox folders, no symlinks, no traversal.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import stat
import threading
import time
from pathlib import Path
from typing import Optional

TOKEN_HEADER = "X-Offlinic-Token"
PIN_RE = re.compile(r"^\d{4,8}$")
MAX_FAILS, LOCKOUT_S = 5, 30
MAX_LOCKOUT_S = 3600  # upper bound of the escalating lockout


class Auth:
    def __init__(self, pin_file: Path):
        self.pin_file = Path(pin_file)
        self._tokens: dict[str, float] = {}
        self._fails = 0
        self._inflight = 0  # login verifications currently running
        self._rounds = 0  # consecutive lockouts since the last successful login
        self._locked_until = 0.0
        self._gen = 0  # credential generation: bumped whenever the PIN is (re)written
        self._lock = threading.RLock()  # re-entrant: enroll() holds it across set_pin()
        env_pin = os.environ.get("OFFLINIC_PIN")
        if env_pin and not self.pin_set():
            self.set_pin(env_pin)
        # First-run enrollment proof: a random, in-memory-only code that is handed solely to the
        # process that launched the app (native window URL fragment / launcher's stdout). Another
        # local process cannot guess it, so it cannot claim the first-run PIN enrollment.
        self._enroll_code: Optional[str] = None if self.pin_set() else secrets.token_urlsafe(24)

    # ------------------------------------------------------------------ PIN
    def pin_set(self) -> bool:
        return self.pin_file.exists()

    @property
    def enroll_code(self) -> Optional[str]:
        """The pending first-run enrollment code, or None once a PIN exists."""
        return self._enroll_code if not self.pin_set() else None

    def enroll(self, pin: str, code: Optional[str]) -> Optional[str]:
        """Set the initial PIN iff `code` proves ownership of this process; return a session token.

        Raises FileExistsError when a PIN already exists, PermissionError for a missing/wrong code,
        ValueError for an invalid PIN.
        """
        with self._lock:
            if self.pin_set():
                raise FileExistsError("PIN ist bereits gesetzt")
            expected = self._enroll_code
            if not expected or not code or not hmac.compare_digest(code.encode(), expected.encode()):
                raise PermissionError("Einrichtung nicht autorisiert")
            # The PIN write, enrollment-code consumption and token issuance form one critical
            # section; the token is bound to the PIN that was just written (no re-read of the file).
            self.set_pin(pin)
            self._enroll_code = None
            self._fails = 0
            return self._issue_token()

    def _issue_token(self) -> str:
        with self._lock:
            token = secrets.token_urlsafe(32)
            self._tokens[token] = time.time()
            return token

    @staticmethod
    def _hash(pin: str, salt: bytes) -> bytes:
        return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)

    def set_pin(self, pin: str) -> None:
        if not PIN_RE.match(pin or ""):
            raise ValueError("PIN muss 4 bis 8 Ziffern haben")
        salt = secrets.token_bytes(16)
        data = {"salt": salt.hex(), "hash": self._hash(pin, salt).hex(), "algo": "scrypt-n14-r8-p1"}
        self.pin_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.pin_file.with_name(f"{self.pin_file.name}.{secrets.token_hex(4)}.tmp")
        with self._lock:
            try:
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as f:
                    json.dump(data, f)
                os.replace(tmp, self.pin_file)
            finally:
                if tmp.exists():
                    tmp.unlink()
            # A new credential supersedes every session issued under the previous one.
            self._gen += 1
            self._tokens.clear()

    def reset_pin(self, pin: str) -> None:
        """Replace a forgotten PIN after the Mac's owner was confirmed by macOS (app/deviceauth.py).

        Every session ends (set_pin) and the lockout is cleared. No token is issued: the next login
        goes through PIN (+ second factor, if 2FA is on) as usual, so 2FA is never bypassed.
        """
        with self._lock:
            if not self.pin_set():
                raise FileNotFoundError("Noch keine PIN gesetzt")
            self.set_pin(pin)
            self._fails = 0
            self._rounds = 0
            self._locked_until = 0.0

    def login(self, pin: str) -> Optional[str]:
        """Return a new session token, or None. Locks out for 30 s after 5 wrong PINs."""
        return self._verify(pin, issue=True)

    def verify_pin(self, pin: str) -> bool:
        """Check the PIN under the same lockout rules as login(), without issuing a token
        (first step of a 2FA login, and re-confirmation before changing 2FA settings)."""
        return self._verify(pin, issue=False) is not None

    def issue_token(self) -> str:
        """Issue a session token after a completed second factor (app/twofa.py)."""
        with self._lock:
            self._fails = 0
            self._rounds = 0
            return self._issue_token()

    def raise_if_locked(self) -> None:
        with self._lock:
            remaining = self._locked_until - time.time()
            if remaining > 0:
                raise PermissionError(f"Zu viele Fehlversuche. Bitte {int(remaining) + 1} Sekunden warten.")

    def note_failure(self) -> None:
        """Count a wrong second-factor code against the same escalating lockout as a wrong PIN."""
        with self._lock:
            self._fails += 1
            if self._fails >= MAX_FAILS:
                delay = min(LOCKOUT_S * (2 ** min(self._rounds, 16)), MAX_LOCKOUT_S)
                self._rounds += 1
                self._fails, self._locked_until = 0, time.time() + delay

    def _verify(self, pin: str, issue: bool) -> Optional[str]:
        with self._lock:
            remaining = self._locked_until - time.time()
            if remaining > 0:
                raise PermissionError(f"Zu viele Fehlversuche. Bitte {int(remaining) + 1} Sekunden warten.")
            # Attempts that are still being verified count against the budget, so parallel
            # requests cannot exceed MAX_FAILS guesses per lockout window.
            if self._fails + self._inflight >= MAX_FAILS:
                raise PermissionError("Zu viele gleichzeitige Anmeldeversuche. Bitte kurz warten.")
            self._inflight += 1
            gen = self._gen
            try:
                data = json.loads(self.pin_file.read_text())
            except Exception:
                self._inflight -= 1
                raise
        try:
            ok = hmac.compare_digest(self._hash(pin or "", bytes.fromhex(data["salt"])),
                                     bytes.fromhex(data["hash"]))
        except BaseException:
            with self._lock:
                self._inflight -= 1
            raise
        # The in-flight slot is released in the same critical section that records the outcome, so
        # a concurrent request can never be admitted between "verification finished" and
        # "failure counted" and thereby escape the failure budget.
        with self._lock:
            self._inflight -= 1
            if time.time() < self._locked_until:
                # A lockout began while this attempt was verifying: never issue a token (even for
                # the correct PIN) and never reveal whether the PIN was right.
                raise PermissionError("Zu viele Fehlversuche. Bitte warten.")
            if not ok:
                self._fails += 1
                if self._fails >= MAX_FAILS:
                    # Escalating lockout: 30 s, 60 s, 120 s ... capped at MAX_LOCKOUT_S. The round
                    # counter is reset only by a correct PIN, so a short PIN cannot be enumerated
                    # at a constant rate (10,000 guesses now take weeks instead of hours).
                    delay = min(LOCKOUT_S * (2 ** min(self._rounds, 16)), MAX_LOCKOUT_S)
                    self._rounds += 1
                    self._fails, self._locked_until = 0, time.time() + delay
                return None
            if gen != self._gen:
                return None  # the PIN was replaced while this login was verifying: do not issue
            if not issue:
                return ""  # PIN correct; the lockout budget is reset only by a completed login
            self._fails = 0
            self._rounds = 0
            token = secrets.token_urlsafe(32)
            self._tokens[token] = time.time()
            return token

    def logout(self, token: str) -> None:
        with self._lock:
            self._tokens.pop(token, None)

    def check(self, token: Optional[str]) -> bool:
        if not token:
            return False
        with self._lock:
            return any(hmac.compare_digest(token, t) for t in self._tokens)


def allowed_hosts(port: int) -> set[str]:
    return {f"127.0.0.1:{port}", f"localhost:{port}"}


def host_ok(host_header: Optional[str], port: int) -> bool:
    return (host_header or "").lower() in allowed_hosts(port)


def origin_ok(origin: Optional[str], port: int) -> bool:
    if origin is None:
        return True  # same-origin GETs and non-browser clients send none
    return origin in {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}


# --------------------------------------------------------------------------- uploads

AUDIO_EXT = {".wav", ".mp3", ".m4a", ".mp4", ".aac", ".ogg", ".oga", ".opus", ".webm", ".flac", ".caf", ".aiff", ".aif"}


def sniff_audio(head: bytes) -> Optional[str]:
    """Identify an audio container by magic bytes. Returns a canonical extension or None."""
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return ".wav"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return ".mp3"
    if head[4:8] == b"ftyp":
        return ".m4a"
    if head[:4] == b"OggS":
        return ".ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return ".webm"
    if head[:4] == b"fLaC":
        return ".flac"
    if head[:4] == b"caff":
        return ".caf"
    if head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
        return ".aiff"
    return None


def validate_upload_name(filename: Optional[str]) -> None:
    ext = Path(filename or "").suffix.lower()
    if ext and ext not in AUDIO_EXT:
        raise ValueError(f"Dateityp {ext} nicht erlaubt")


# --------------------------------------------------------------------------- inbox paths


def open_inbox_file(path: Path, inbox_dir: Path) -> Optional[int]:
    """Open an inbox entry race-free and return a read-only file descriptor, or None.

    The entry is opened relative to a descriptor of the (resolved) inbox directory with
    O_NOFOLLOW, and the *opened* object is then verified to be a regular file via fstat. All
    later reads must use the returned descriptor, never the pathname, so a directory-entry
    replacement after this call cannot redirect the consumer to another file. The caller must
    close the descriptor.
    """
    dir_fd = None
    fd = None
    try:
        name = path.name
        if not name or name.startswith(".") or name in (".", "..") or os.sep in name:
            return None
        real_dir = inbox_dir.resolve(strict=True)
        if path.parent.resolve(strict=True) != real_dir:
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) \
            | getattr(os, "O_CLOEXEC", 0)
        if os.open in os.supports_dir_fd:
            dir_fd = os.open(real_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                             | getattr(os, "O_CLOEXEC", 0))
            fd = os.open(name, flags, dir_fd=dir_fd)
        else:  # pragma: no cover - platforms without dir_fd support
            fd = os.open(real_dir / name, flags)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            fd = None
            return None
        result, fd = fd, None
        return result
    except (OSError, RuntimeError):
        return None
    finally:
        if fd is not None:
            os.close(fd)
        if dir_fd is not None:
            os.close(dir_fd)


def safe_inbox_file(path: Path, inbox_dir: Path) -> bool:
    """True only for a regular, non-symlink file whose real parent IS inbox_dir.

    Advisory pre-filter only: consumers must use open_inbox_file() and read via the descriptor.
    """
    fd = open_inbox_file(path, inbox_dir)
    if fd is None:
        return False
    os.close(fd)
    return True


SECURITY_HEADERS = {
    "Content-Security-Policy": ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
                                "font-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
                                "form-action 'self'"),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
    "Cache-Control": "no-store",
}
