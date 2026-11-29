"""Forgot PIN?: confirm the Mac's owner with Touch ID or the Mac login password. Fully offline.

The practice owner who forgot the Offlinic PIN proves to macOS (not to us) that they own this Mac:
Touch ID, Apple Watch or the macOS login password, via Apple's LocalAuthentication framework. The
small native helper `.venv/bin/offlinic-deviceauth` (source: scripts/deviceauth.m, built by
scripts/make_app.sh) shows Apple's own dialog and returns only yes/no. No secret passes through
Offlinic, nothing goes online.

Why this is acceptable for a reset: whoever can unlock this Mac's user account can already read the
app's files and the Keychain item with the database key, so the PIN protects nothing beyond that.
2FA (app/twofa.py) is NOT bypassed: after a reset, login still needs the authenticator or a recovery code.
"""
from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path


HELPER = Path(sys.prefix) / "bin" / "offlinic-deviceauth"
TIMEOUT_S = 120  # the macOS dialog waits for the user; give up after 2 minutes
_busy = threading.Lock()  # one dialog at a time


class Busy(Exception):
    """A confirmation dialog is already open."""


def available() -> bool:
    return sys.platform == "darwin" and HELPER.is_file()


def confirm(reason: str) -> bool:
    """Show the macOS owner-authentication dialog. True only if macOS confirmed the owner."""
    if not available():
        return False
    if not _busy.acquire(blocking=False):
        raise Busy()
    try:
        r = subprocess.run([str(HELPER), reason[:200]], capture_output=True, text=True, timeout=TIMEOUT_S)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        _busy.release()
