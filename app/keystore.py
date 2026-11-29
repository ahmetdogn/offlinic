"""Database encryption key: a random 256-bit key kept in the macOS login Keychain.

Not derived from the PIN on purpose: a 4-digit PIN has 10 000 values and would be brute-forced
offline in minutes. The Keychain is OS-protected, offline, and unlocked with the macOS login.
There is no silent fallback: if the Keychain fails, startup is refused. A var/db.key file (mode 600)
is used only when OFFLINIC_KEYCHAIN=0 and OFFLINIC_ALLOW_FILE_KEY=1 are both set explicitly
(tests, headless CI); it does NOT protect copied data directories.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
from pathlib import Path

SERVICE = "Offlinic database key"


class KeychainUnavailable(RuntimeError):
    """The database key cannot be stored securely; startup must not continue."""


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
        except (OSError, subprocess.SubprocessError) as exc:
            raise KeychainUnavailable(
                "Keychain access failed; refusing to store the database key next to the database."
            ) from exc
        raise KeychainUnavailable(
            "Keychain access failed; refusing to store the database key next to the database."
        )
    if os.environ.get("OFFLINIC_ALLOW_FILE_KEY", "0") != "1":
        raise KeychainUnavailable(
            "OFFLINIC_KEYCHAIN=0 requires OFFLINIC_ALLOW_FILE_KEY=1 (tests/CI only): the file key "
            "would sit beside the database and defeat encryption of copied backups."
        )
    f = data_dir / "db.key"
    if f.exists():
        return f.read_text().strip(), "file"
    key = secrets.token_hex(32)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(key)
    return key, "file"


# --------------------------------------------------------------------------- small secrets (2FA)
# Same rules as the database key: Keychain in production, a mode-600 file only for tests/CI.
SECRET_SERVICE = "Offlinic secret"
VONAGE_SERVICE = "Offlinic Vonage"  # account "vonage", password "<api_key>:<api_secret>"


def _file_secrets_allowed() -> bool:
    if os.environ.get("OFFLINIC_KEYCHAIN", "1") != "0":
        return False
    if os.environ.get("OFFLINIC_ALLOW_FILE_KEY", "0") != "1":
        raise KeychainUnavailable("OFFLINIC_KEYCHAIN=0 requires OFFLINIC_ALLOW_FILE_KEY=1 (tests/CI only)")
    return True


def _secret_file(data_dir: Path, name: str) -> Path:
    return Path(data_dir) / f"{name}.secret"


def secret_get(data_dir: Path, name: str) -> str | None:
    if _file_secrets_allowed():
        f = _secret_file(data_dir, name)
        return f.read_text().strip() if f.exists() else None
    r = subprocess.run(["security", "find-generic-password", "-s", f"{SECRET_SERVICE}: {name}",
                        "-a", _account(data_dir), "-w"], capture_output=True, text=True, timeout=10)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def secret_put(data_dir: Path, name: str, value: str) -> None:
    if _file_secrets_allowed():
        f = _secret_file(data_dir, name)
        f.unlink(missing_ok=True)
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(value)
        return
    r = subprocess.run(["security", "add-generic-password", "-s", f"{SECRET_SERVICE}: {name}",
                        "-a", _account(data_dir), "-w", value, "-U",
                        "-j", "Offlinic two-factor login secret."],
                       capture_output=True, text=True, timeout=10)
    if r.returncode != 0 or secret_get(data_dir, name) != value:
        raise KeychainUnavailable("Keychain access failed; 2FA secret not stored.")


def secret_delete(data_dir: Path, name: str) -> None:
    if _file_secrets_allowed():
        _secret_file(data_dir, name).unlink(missing_ok=True)
        return
    subprocess.run(["security", "delete-generic-password", "-s", f"{SECRET_SERVICE}: {name}",
                    "-a", _account(data_dir)], capture_output=True, text=True, timeout=10)


def vonage_credentials() -> tuple[str, str] | None:
    """(api_key, api_secret) from VONAGE_API_KEY/VONAGE_API_SECRET, else the Keychain item that
    scripts/vonage_setup.sh writes. None if Vonage is not set up (TOTP login still works)."""
    key, sec = os.environ.get("VONAGE_API_KEY", ""), os.environ.get("VONAGE_API_SECRET", "")
    if key and sec:
        return key, sec
    if os.environ.get("OFFLINIC_KEYCHAIN", "1") == "0":
        return None
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", VONAGE_SERVICE, "-a", "vonage", "-w"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    val = r.stdout.strip()
    if r.returncode != 0 or ":" not in val:
        return None
    k, s = val.split(":", 1)
    return (k, s) if k and s else None
