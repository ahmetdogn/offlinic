"""Message records in SQLite with FTS5 full-text search.

The database file lives in var/ (mode 700 dir, 600 file) and never leaves the Mac.
All queries are parameterised; user search input is turned into quoted FTS5 prefix terms so it
can never inject FTS operators or SQL.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any, Optional

PRIO_RANK = {"notfall": 0, "hoch": 1, "mittel": 2, "niedrig": 3}

SCHEMA = """
CREATE TABLE IF NOT EXISTS nachrichten (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    kanal            TEXT NOT NULL CHECK (kanal IN ('mail','voicemail')),
    absender         TEXT NOT NULL,
    betreff          TEXT,
    text             TEXT NOT NULL,
    eingang          TEXT NOT NULL,              -- ISO 8601 local time
    quelle           TEXT NOT NULL,              -- upload | ordner | demo | api
    audio_datei      TEXT,                       -- file name in var/uploads (voicemail only)
    audio_dauer_s    REAL,
    kategorie        TEXT NOT NULL,
    prioritaet       TEXT NOT NULL,              -- model output
    final_prioritaet TEXT NOT NULL,              -- after safety net; used for sorting
    aktion           TEXT,
    frist            TEXT,
    zusammenfassung  TEXT NOT NULL DEFAULT '',
    sicherheitsnetz  TEXT NOT NULL DEFAULT '{}', -- JSON {treffer, hochgestuft}
    modell           TEXT NOT NULL,
    backend          TEXT NOT NULL,
    parse_status     TEXT NOT NULL,
    latenz_ms        REAL,
    transkript_ms    REAL,
    status           TEXT NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','erledigt')),
    erledigt_am      TEXT,
    erstellt_am      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_status ON nachrichten(status, final_prioritaet);
CREATE VIRTUAL TABLE IF NOT EXISTS nachrichten_fts USING fts5(
    absender, betreff, text, zusammenfassung,
    content='nachrichten', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS nachrichten_ai AFTER INSERT ON nachrichten BEGIN
    INSERT INTO nachrichten_fts(rowid, absender, betreff, text, zusammenfassung)
    VALUES (new.id, new.absender, new.betreff, new.text, new.zusammenfassung);
END;
CREATE TRIGGER IF NOT EXISTS nachrichten_ad AFTER DELETE ON nachrichten BEGIN
    INSERT INTO nachrichten_fts(nachrichten_fts, rowid, absender, betreff, text, zusammenfassung)
    VALUES ('delete', old.id, old.absender, old.betreff, old.text, old.zusammenfassung);
END;
CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    aktion  TEXT NOT NULL,
    detail  TEXT
);
"""

SUMMARY_FIELDS = ("id", "kanal", "absender", "betreff", "eingang", "kategorie", "prioritaet",
                  "final_prioritaet", "aktion", "frist", "zusammenfassung", "sicherheitsnetz",
                  "modell", "status", "erledigt_am", "audio_datei", "sprache", "anhaenge")


# Attachment fields that only the detail view (GET /api/nachricht/{id}) carries.
_ATTACHMENT_TEXT_KEYS = ("text", "text_en", "text_en_gekuerzt", "text_de")


def now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def fts_query(user_input: str) -> Optional[str]:
    """Turn free text into a safe FTS5 query: each word becomes a quoted prefix term, AND-ed.

    `" OR 1=1 --` -> '"OR"* "1"* "1"*'; operators, quotes and parentheses lose all meaning.
    """
    words = re.findall(r"[\w@.+-]+", user_input or "", flags=re.UNICODE)[:12]
    words = [w.strip(".-+") for w in words if w.strip(".-+")]
    if not words:
        return None
    return " ".join('"' + w.replace('"', "") + '"*' for w in words)


try:  # SQLCipher build of SQLite (AES-256 page encryption, FTS5 included)
    import sqlcipher3 as _sqlite
    ENCRYPTED = True
except ImportError:  # pragma: no cover - only if the dependency is missing
    _sqlite = sqlite3  # type: ignore[assignment]
    ENCRYPTED = False


class Store:
    def __init__(self, path: Path, key: Optional[str] = None):
        """key: 64 hex chars -> database encrypted at rest with SQLCipher (raw key, no KDF)."""
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if key is not None and not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("database key must be 64 hex characters")
        if key is not None and not ENCRYPTED:
            # Fail closed: never discard a caller-supplied key and silently write plaintext.
            raise RuntimeError(
                "SQLCipher (sqlcipher3) is unavailable, but an encryption key was supplied; "
                "refusing to create or open an unencrypted database. Install sqlcipher3.")
        self._key = key
        self.encrypted = self._key is not None
        self._local = threading.local()
        self._write_lock = threading.Lock()
        with self._conn() as c:
            c.executescript(SCHEMA)
            cols = {r[1] for r in c.execute("PRAGMA table_info(nachrichten)")}
            for col, ddl in (("sprache", "TEXT NOT NULL DEFAULT 'de'"), ("text_original", "TEXT"),
                             ("anhaenge", "TEXT NOT NULL DEFAULT '[]'")):  # JSON [{name, typ, bytes}]
                if col not in cols:  # migrate databases created before language detection
                    c.execute(f"ALTER TABLE nachrichten ADD COLUMN {col} {ddl}")
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(self.path) + suffix)
            if p.exists():
                os.chmod(p, 0o600)

    def _conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            old = os.umask(0o077)  # files created by SQLite are owner-only
            try:
                c = (_sqlite if self._key else sqlite3).connect(str(self.path), timeout=10,
                                                                check_same_thread=False)
            finally:
                os.umask(old)
            if self._key:
                c.execute(f"PRAGMA key = \"x'{self._key}'\"")  # validated hex, not user input
                try:
                    c.execute("SELECT count(*) FROM sqlite_master").fetchone()
                except Exception as e:
                    raise RuntimeError(
                        f"{self.path.name} cannot be opened with this key (plaintext DB from an older "
                        "version, or the Keychain entry changed). Move it away to start fresh.") from e
            c.row_factory = (_sqlite if self._key else sqlite3).Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA secure_delete=ON")
            self._local.conn = c
        return c

    # ------------------------------------------------------------------ write
    def insert(self, mail: dict, result: dict, *, quelle: str, audio_datei: Optional[str] = None,
               audio_dauer_s: Optional[float] = None, transkript_ms: Optional[float] = None,
               sprache: str = "de", text_original: Optional[str] = None) -> int:
        row = {
            "kanal": mail["kanal"], "absender": mail.get("absender") or "unbekannt",
            "betreff": mail.get("betreff"), "text": mail.get("text") or "",
            "eingang": mail.get("eingang") or now_iso(), "quelle": quelle,
            "audio_datei": audio_datei, "audio_dauer_s": audio_dauer_s,
            "kategorie": result["kategorie"], "prioritaet": result["prioritaet"],
            "final_prioritaet": result.get("final_prioritaet", result["prioritaet"]),
            "aktion": ("Sofort zurückrufen"
                       if result.get("final_prioritaet", result["prioritaet"]) == "notfall"
                       else result.get("aktion")),
            "frist": result.get("frist"),
            "zusammenfassung": result.get("zusammenfassung") or "",
            "sicherheitsnetz": json.dumps(result.get("sicherheitsnetz") or {}, ensure_ascii=False),
            "modell": result.get("modell", "tuned"), "backend": result.get("backend", "?"),
            "parse_status": result.get("parse_status", "?"), "latenz_ms": result.get("latenz_ms"),
            "transkript_ms": transkript_ms, "erstellt_am": now_iso(),
            "sprache": sprache, "text_original": text_original,
            "anhaenge": json.dumps(mail.get("anhaenge") or [], ensure_ascii=False),
        }
        cols = ", ".join(row)
        qs = ", ".join("?" for _ in row)
        with self._write_lock, self._conn() as c:
            cur = c.execute(f"INSERT INTO nachrichten ({cols}) VALUES ({qs})", list(row.values()))
            return int(cur.lastrowid)

    def set_status(self, msg_id: int, status: str) -> Optional[dict]:
        erledigt_am = now_iso() if status == "erledigt" else None
        with self._write_lock, self._conn() as c:
            cur = c.execute("UPDATE nachrichten SET status=?, erledigt_am=? WHERE id=?",
                            (status, erledigt_am, msg_id))
            if cur.rowcount == 0:
                return None
        return self.get(msg_id)

    def audit(self, aktion: str, detail: str = "") -> None:
        """Local audit log: who-did-what on this device (no message content)."""
        with self._write_lock, self._conn() as c:
            c.execute("INSERT INTO audit_log (ts, aktion, detail) VALUES (?,?,?)",
                      (now_iso(), aktion, detail[:200]))

    # ------------------------------------------------------------------ read
    @staticmethod
    def _summary(r: sqlite3.Row, extra: tuple[str, ...] = ()) -> dict[str, Any]:
        d = {k: r[k] for k in SUMMARY_FIELDS + extra}
        d["sicherheitsnetz"] = json.loads(d["sicherheitsnetz"] or "{}")
        d["anhaenge"] = json.loads(d["anhaenge"] or "[]")
        if "text" not in extra:  # list views: no attachment text (up to 20k chars each), only a flag
            d["anhaenge"] = [{k: v for k, v in a.items() if k not in _ATTACHMENT_TEXT_KEYS}
                             | ({"hat_text": bool(a["text"])} if "text" in a else {}) for a in d["anhaenge"]]
        d["audio"] = bool(d.pop("audio_datei"))
        d["grund"] = reason(d)
        return d

    def today(self, include_all: bool = False) -> list[dict]:
        """Open messages (any day) + messages marked done today. Emergencies first, newest first."""
        today = dt.date.today().isoformat()
        where = "" if include_all else "WHERE status='offen' OR substr(erledigt_am,1,10)=?"
        args = () if include_all else (today,)
        rows = self._conn().execute(
            f"""SELECT * FROM nachrichten {where}
                ORDER BY status='erledigt',
                         CASE final_prioritaet WHEN 'notfall' THEN 0 WHEN 'hoch' THEN 1
                              WHEN 'mittel' THEN 2 ELSE 3 END,
                         eingang DESC LIMIT 500""", args).fetchall()
        return [self._summary(r) for r in rows]

    def get(self, msg_id: int) -> Optional[dict]:
        r = self._conn().execute("SELECT * FROM nachrichten WHERE id=?", (msg_id,)).fetchone()
        if r is None:
            return None
        d = self._summary(r, ("text", "quelle", "audio_dauer_s", "backend", "parse_status",
                              "latenz_ms", "transkript_ms", "erstellt_am", "text_original"))
        d["audio_datei"] = r["audio_datei"]
        return d

    def search(self, q: str, limit: int = 50) -> list[dict]:
        fq = fts_query(q)
        if not fq:
            return []
        try:
            rows = self._conn().execute(
                """SELECT n.*, snippet(nachrichten_fts, 2, '«', '»', ' … ', 12) AS ausschnitt
                   FROM nachrichten_fts JOIN nachrichten n ON n.id = nachrichten_fts.rowid
                   WHERE nachrichten_fts MATCH ? ORDER BY rank LIMIT ?""",
                (fq, max(1, min(int(limit), 200)))).fetchall()
        except (sqlite3.OperationalError, _sqlite.OperationalError):
            return []
        return [{**self._summary(r), "ausschnitt": r["ausschnitt"]} for r in rows]

    def counts(self) -> dict[str, int]:
        today = dt.date.today().isoformat()
        c = self._conn()
        out = {p: 0 for p in PRIO_RANK}
        for r in c.execute("SELECT final_prioritaet p, count(*) n FROM nachrichten "
                           "WHERE status='offen' GROUP BY p"):
            out[r["p"]] = r["n"]
        out["offen"] = sum(out[p] for p in PRIO_RANK)
        out["erledigt_heute"] = c.execute(
            "SELECT count(*) FROM nachrichten WHERE substr(erledigt_am,1,10)=?", (today,)).fetchone()[0]
        return out


def reason(d: dict) -> Optional[str]:
    """Short German reason shown next to a red/orange message so the MFA sees WHY."""
    net = d.get("sicherheitsnetz") or {}
    if net.get("hochgestuft"):
        return "Sicherheitsnetz: " + ", ".join(net.get("treffer") or [])
    if d.get("final_prioritaet") == "notfall":
        hits = net.get("treffer") or []
        return "KI: möglicher Notfall" + (f" ({', '.join(hits)})" if hits else "")
    if d.get("final_prioritaet") == "hoch":
        return "KI: heute bearbeiten"
    return None
