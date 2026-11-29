"""Which Apple Mail accounts feed Offlinic.

Apple Mail fetches the mail; a Mail rule runs scripts/apple_mail_rule.applescript on every new
message, and that script saves a message into inbox/mail/ only if its account is on the list kept
here (var/mail_accounts.txt, one Mail account id per line). No list, or an empty one: nothing is
imported. Offlinic only talks to Mail on this Mac (osascript / Apple Events), never to a server.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

from app import config

ID_RE = re.compile(r"^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$")
MAX_ACCOUNTS = 50
RULE_SCRIPT = Path.home() / "Library" / "Application Scripts" / "com.apple.mail" / "Offlinic.scpt"

# Does not launch Mail: listing accounts must not make Mail go online behind the user's back.
_LIST_SCRIPT = """
if application id "com.apple.mail" is not running then return "NOT_RUNNING"
tell application id "com.apple.mail"
	set out to ""
	set AppleScript's text item delimiters to ","
	repeat with a in accounts
		set out to out & (id of a) & tab & (name of a) & tab & ((email addresses of a) as text) & linefeed
	end repeat
	set AppleScript's text item delimiters to ""
end tell
return out
"""


class MailUnavailable(Exception):
    """Apple Mail cannot be asked for its accounts (not running, no permission, not macOS)."""


def selection_file() -> Path:
    return config.DATA_DIR / "mail_accounts.txt"


def _run_osascript(script: str) -> str:
    try:
        r = subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True, text=True,
                           timeout=15, check=False)
    except FileNotFoundError as e:
        raise MailUnavailable("Apple Mail ist nur auf macOS verfügbar") from e
    except subprocess.TimeoutExpired as e:
        raise MailUnavailable("Apple Mail antwortet nicht") from e
    if r.returncode != 0:
        if "-1743" in r.stderr:  # errAEEventNotPermitted: automation permission denied
            raise MailUnavailable("Kein Zugriff auf Apple Mail: Systemeinstellungen → Datenschutz & "
                                  "Sicherheit → Automation erlauben")
        raise MailUnavailable("Apple Mail konnte nicht abgefragt werden")
    return r.stdout


def list_accounts() -> list[dict]:
    """Accounts configured in Apple Mail: [{id, name, adressen}]."""
    out = _run_osascript(_LIST_SCRIPT).strip()
    if out == "NOT_RUNNING":
        raise MailUnavailable("Apple Mail ist nicht geöffnet")
    accounts = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or not ID_RE.match(parts[0]):
            continue
        accounts.append({"id": parts[0].upper(), "name": parts[1].strip(),
                         "adressen": [a.strip() for a in parts[2].split(",") if a.strip()]})
    return accounts


def load_selected() -> list[str]:
    try:
        lines = selection_file().read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    return [ln.strip().upper() for ln in lines if ID_RE.match(ln.strip())]


def save_selected(ids: list[str]) -> list[str]:
    """Replace the list atomically (owner-only file). Raises ValueError on a malformed id."""
    clean: list[str] = []
    for i in ids:
        if not ID_RE.match(i):
            raise ValueError("ungültige Konto-ID")
        if i.upper() not in clean:
            clean.append(i.upper())
    if len(clean) > MAX_ACCOUNTS:
        raise ValueError("zu viele Konten")
    path = selection_file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".mail_accounts-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("".join(f"{i}\n" for i in clean))
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return clean


def rule_script_installed() -> bool:
    return RULE_SCRIPT.is_file()
