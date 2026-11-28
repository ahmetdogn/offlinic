"""Database encryption key: a random 256-bit key kept in the macOS login Keychain.

Not derived from the PIN on purpose: a 4-digit PIN has 10 000 values and would be brute-forced
offline in minutes. The Keychain is OS-protected, offline, and unlocked with the macOS login.
Fallback (tests, headless CI, OFFLINIC_KEYCHAIN=0): var/db.key with mode 600.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
from pathlib import Path

SERVICE = "Offlinic database key"


def _account(data_dir: Path) -> str:
    # one key per data directory, so test/smoke runs never touch the practice key
    return "offlinic-" + hashlib.sha256(str(Path(data_dir).resolve()).encode()).hexdigest()[:16]


def _keychain_get(account: str) -> str | None:
    r = subprocess.run(["security", "find-generic-password", "-s", SERVICE, "-a", account, "-w"],
                       capture_output=True, text=True, timeout=10)
    key = r.stdout.strip()
    return key if r.returncode == 0 and len(key) == 64 else None


def _keychain_put(account: str, key: str) -> bool:
    r = subprocess.run(["security", "add-generic-password", "-s", SERVICE, "-a", account, "-w", key,
                        "-U", "-j", "Encrypts the local Offlinic SQLite database (SQLCipher)."],
                       capture_output=True, text=True, timeout=10)
    return r.returncode == 0


def db_key(data_dir: Path) -> tuple[str, str]:
    """Return (hex key, where it is stored: 'keychain' | 'file')."""
    data_dir = Path(data_dir)
    use_keychain = os.environ.get("OFFLINIC_KEYCHAIN", "1") != "0"
    if use_keychain:
        acct = _account(data_dir)
        try:
            key = _keychain_get(acct)
            if key:
                return key, "keychain"
            key = secrets.token_hex(32)
            if _keychain_put(acct, key) and _keychain_get(acct) == key:
                return key, "keychain"
        except (OSError, subprocess.SubprocessError):
            pass
    f = data_dir / "db.key"
    if f.exists():
        return f.read_text().strip(), "file"
    key = secrets.token_hex(32)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(key)
    return key, "file"
