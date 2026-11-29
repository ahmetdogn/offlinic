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
import sys
import tempfile
import time
import uuid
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


def _run_osascript(script: str, *args: str, timeout: int = 15) -> str:
    try:
        r = subprocess.run(["/usr/bin/osascript", "-e", script, *args], capture_output=True,
                           text=True, timeout=timeout, check=False)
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


INSTALL_SCRIPT = config.ROOT / "scripts" / "install_apple_mail_rule.sh"


def install_rule_script() -> Path:
    """Run scripts/install_apple_mail_rule.sh for this install's inbox/var folders (the UI button).

    Fixed script, fixed arguments: nothing from the request reaches the command. The rule itself
    still has to be added in Mail's settings once: Mail ignores rules created via AppleScript."""
    if sys.platform != "darwin":
        raise MailUnavailable("Apple Mail ist nur auf macOS verfügbar")
    env = {**os.environ, "OFFLINIC_INBOX_DIR": str(config.INBOX_DIR),
           "OFFLINIC_DATA_DIR": str(config.DATA_DIR)}
    try:
        r = subprocess.run(["/bin/bash", str(INSTALL_SCRIPT)], capture_output=True, text=True,
                           timeout=60, check=False, env=env)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise MailUnavailable("Mail-Regel konnte nicht installiert werden") from e
    if r.returncode != 0 or not rule_script_installed():
        raise MailUnavailable("Mail-Regel konnte nicht installiert werden")
    return RULE_SCRIPT


# ---------------------------------------------------------------- import mail that is already in Mail
# Mail rules only fire for newly arriving mail. "Import existing mails" asks Mail (Apple Events, on
# this Mac) for the inbox of each ticked account and saves the messages like the rule does.
# var/mail_imported.txt lists the Message-IDs already saved (by this import and by the rule), so a
# second click, or a mail the rule already saved, is not imported twice.

IMPORT_DAYS = 30        # default look-back window
IMPORT_LIMIT = 500      # per click; press again for more
_BATCH = 10             # message sources per osascript call
MAX_MAIL_BYTES = 25 * 1024 * 1024  # same bound as the inbox watcher (app/ingest.py)

_FIND_INBOX = """
	set acc to missing value
	repeat with a in accounts
		if (id of a) is accId then set acc to a
	end repeat
	if acc is missing value then return "NO_ACCOUNT"
	set mb to missing value
	repeat with n in {"INBOX", "Inbox", "Posteingang"}
		try
			set mb to mailbox (n as text) of acc
			exit repeat
		end try
	end repeat
	if mb is missing value then return "NO_INBOX"
"""

# argv: account id, days. Output: one "<Mail id>\\t<Message-ID>" line per message.
_LIST_MESSAGES = """
on run argv
	set accId to item 1 of argv
	set nDays to (item 2 of argv) as integer
	if application id "com.apple.mail" is not running then return "NOT_RUNNING"
	tell application id "com.apple.mail"
""" + _FIND_INBOX + """
		set cutoff to (current date) - nDays * days
		set msgs to (messages of mb whose date received > cutoff)
		set out to ""
		repeat with m in msgs
			set mid to ""
			try
				set mid to message id of m
			end try
			set out to out & (id of m) & tab & mid & linefeed
		end repeat
	end tell
	return out
end run
"""

# argv: account id, separator, Mail ids... Output: the raw sources, each followed by the separator.
_SOURCES = """
on run argv
	set accId to item 1 of argv
	set sep to item 2 of argv
	if application id "com.apple.mail" is not running then return "NOT_RUNNING"
	tell application id "com.apple.mail"
""" + _FIND_INBOX + """
		set out to ""
		repeat with i from 3 to count of argv
			set wanted to (item i of argv) as integer
			set src to ""
			try
				set src to source of (first message of mb whose id is wanted)
			end try
			set out to out & src & sep
		end repeat
	end tell
	return out
end run
"""


def imported_file() -> Path:
    return config.DATA_DIR / "mail_imported.txt"


def imported_ids() -> set[str]:
    try:
        return {ln.strip() for ln in imported_file().read_text(encoding="utf-8").splitlines() if ln.strip()}
    except FileNotFoundError:
        return set()


def _record_imported(key: str) -> None:
    path = imported_file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(key.replace("\n", " ") + "\n")


def _write_eml(data: bytes) -> None:
    """Same contract as the Mail rule: .part first, then rename, owner-only."""
    inbox = config.INBOX_DIR / "mail"
    inbox.mkdir(mode=0o700, parents=True, exist_ok=True)
    stem = f"mail-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    part = inbox / f"{stem}.part"
    fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(part, inbox / f"{stem}.eml")
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def _check(out: str) -> str | None:
    """Mail's answer markers: raise when Mail is closed, None (skip account) when it is gone."""
    head = out.strip()
    if head == "NOT_RUNNING":
        raise MailUnavailable("Apple Mail ist nicht geöffnet")
    if head in ("NO_ACCOUNT", "NO_INBOX"):
        return None
    return out


def import_existing(days: int = IMPORT_DAYS, limit: int = IMPORT_LIMIT) -> dict:
    """Save the inbox mail of every ticked account from the last `days` days into inbox/mail/."""
    selected = load_selected()
    done = imported_ids()
    stats = {"importiert": 0, "bereits": 0, "zu_gross": 0, "konten": len(selected), "gekappt": False}
    for acc in selected:
        listing = _check(_run_osascript(_LIST_MESSAGES, acc, str(days), timeout=120))
        if listing is None:
            continue
        todo = []
        for line in listing.splitlines():
            iid, _, mid = line.partition("\t")
            if not iid.strip().isdigit():
                continue
            key = mid.strip() or f"{acc}:{iid.strip()}"
            if key in done:
                stats["bereits"] += 1
            else:
                todo.append((iid.strip(), key))
        room = limit - stats["importiert"]
        if len(todo) > room:
            todo, stats["gekappt"] = todo[:room], True
        for i in range(0, len(todo), _BATCH):
            batch = todo[i:i + _BATCH]
            sep = f"\n--OFFLINIC-{uuid.uuid4().hex}--\n"
            out = _check(_run_osascript(_SOURCES, acc, sep, *(b[0] for b in batch), timeout=300))
            if out is None:
                break
            for (_, key), src in zip(batch, out.split(sep)):
                data = src.encode("utf-8")
                if not src.strip():
                    continue
                if len(data) > MAX_MAIL_BYTES:
                    stats["zu_gross"] += 1
                    continue
                _write_eml(data)
                _record_imported(key)
                done.add(key)
                stats["importiert"] += 1
        if stats["gekappt"]:
            break
    return stats
