"""Ingest pipeline: inbox folders + uploads -> (transcribe) -> classify -> SQLite + chDB.

One worker thread drains a queue, so the API and UI never block on inference. A watcher thread
polls inbox/mail/ (*.eml, *.json) and inbox/voicemail/ (audio) every 2 s. A picked-up file waits in
inbox/in_arbeit/ (original name kept) until its message is sorted and stored, then moves to
inbox/verarbeitet/; files that cannot be read or sorted go to inbox/abgelehnt/. If Offlinic stops
before a file is sorted, the next start puts it back into the inbox, so nothing is lost.
"""

from __future__ import annotations

import datetime as dt
import email
import email.policy
import json
import logging
import os
import queue
import re
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app import config
from app.engine import Engine, audio_duration_s, audio_too_long
from app.pdftext import is_pdf, pdf_text
from app.security import AUDIO_EXT, open_inbox_file, sniff_audio
from app.store import Store

log = logging.getLogger("offlinic.ingest")

# Mails with a PDF scan attached are often several MB once base64-encoded: 25 MB is the Gmail
# send limit, so a real lab report is never moved to abgelehnt/ just for its attachment.
MAX_MAIL_BYTES = 25 * 1024 * 1024
MAX_ATTACHMENTS = 20
MAX_ATTACHMENT_NAME = 120
MAX_PDF_READS = 5


@dataclass
class Job:
    id: str
    kind: str                       # mail | voicemail
    status: str = "wartend"         # wartend | transkribiert | fertig | fehler
    nachricht_id: Optional[int] = None
    transkript: Optional[str] = None
    fehler: Optional[str] = None
    erstellt: float = field(default_factory=time.time)
    payload: dict = field(default_factory=dict, repr=False)

    def public(self) -> dict[str, Any]:
        return {"job_id": self.id, "art": self.kind, "status": self.status,
                "nachricht_id": self.nachricht_id, "transkript": self.transkript, "fehler": self.fehler}


class IngestBusy(Exception):
    """The pending-job queue is full; the submission was not accepted."""


class Ingest:
    def __init__(self, engine: Engine, store: Store, analytics=None, inbox: Path = config.INBOX_DIR,
                 max_pending: int = config.MAX_PENDING_JOBS):
        self.engine, self.store, self.analytics, self.inbox = engine, store, analytics, Path(inbox)
        self.max_pending = max_pending
        self._enqueue_lock = threading.Lock()
        self.q: "queue.Queue[Job]" = queue.Queue()
        self.jobs: dict[str, Job] = {}
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    # ------------------------------------------------------------------ public
    def start(self, watch: bool = True) -> None:
        if watch:
            self.recover_pending()
        t = threading.Thread(target=self._worker, name="offlinic-worker", daemon=True)
        t.start()
        self._threads.append(t)
        if watch:
            w = threading.Thread(target=self._watch, name="offlinic-watcher", daemon=True)
            w.start()
            self._threads.append(w)

    def stop(self) -> None:
        self._stop.set()

    def submit_mail(self, mail: dict, quelle: str = "api", enforce_limit: bool = True) -> Job:
        """Queue a mail job; raises IngestBusy when the pending-job cap is reached."""
        job = Job(id=uuid.uuid4().hex[:12], kind="mail", payload={"mail": mail, "quelle": quelle})
        return self._enqueue(job, enforce_limit)

    def submit_voicemail(self, audio_path: Path, absender: str = "unbekannt", quelle: str = "upload",
                         eingang: Optional[str] = None, enforce_limit: bool = True) -> Job:
        """Queue a voicemail job; raises IngestBusy when the pending-job cap is reached."""
        job = Job(id=uuid.uuid4().hex[:12], kind="voicemail",
                  payload={"audio": str(audio_path), "absender": absender, "quelle": quelle,
                           "eingang": eingang})
        return self._enqueue(job, enforce_limit)

    def job(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)

    def pending(self) -> int:
        return self.q.qsize()

    def process_now(self, job: Job) -> Job:
        """Run a job synchronously (used by --demo replay and tests)."""
        self._run(job)
        return job

    # ------------------------------------------------------------------ internals
    def has_capacity(self) -> bool:
        return self.q.qsize() < self.max_pending

    def _enqueue(self, job: Job, enforce_limit: bool = True) -> Job:
        with self._enqueue_lock:
            if enforce_limit and not self.has_capacity():
                raise IngestBusy("Warteschlange voll")
            self.jobs[job.id] = job
            if len(self.jobs) > 1000:  # keep memory bounded
                for k in list(self.jobs)[:200]:
                    self.jobs.pop(k, None)
            self.q.put(job)
        return job

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                job = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            self._run(job)

    def _run(self, job: Job) -> None:
        try:
            transkript_ms = audio_dauer = audio_name = None
            sprache, text_original = "de", None
            if job.kind == "voicemail":
                p = job.payload
                audio = Path(p["audio"])
                audio_dauer = audio_duration_s(audio)
                t0 = time.perf_counter()
                tr = self.engine.transcribe_detail(audio)
                transkript_ms = round((time.perf_counter() - t0) * 1000, 1)
                sprache, text_original, text = tr["sprache"], None, tr["text"]
                if sprache != "de":
                    # The sorter and the safety net are German: classify a German translation,
                    # keep the caller's own words next to it.
                    text_original, text = text, self.engine.to_german(text, sprache)
                job.transkript, job.status = text, "transkribiert"
                mail = {"kanal": "voicemail", "absender": p["absender"], "betreff": None, "text": text,
                        "eingang": p.get("eingang") or _now()}
                audio_name = audio.name
                quelle = p["quelle"]
            else:
                mail, quelle = job.payload["mail"], job.payload["quelle"]
                mail["eingang"] = mail.get("eingang") or _now()  # None from the API model too
                prepare_attachments(mail, self.engine)
            result = self.engine.classify(sorter_view(mail), "tuned", safety_text=safety_text(mail))
            if text_original:  # safety net also reads the caller's original words (English red flags)
                from app.safety import apply_backstop
                net = apply_backstop(text_original, result["final_prioritaet"])
                if net["hochgestuft"]:
                    result["final_prioritaet"] = "notfall"
                    result["aktion"] = "Sofort zurückrufen"
                    result["sicherheitsnetz"] = {"treffer": sorted(set(result["sicherheitsnetz"]["treffer"]) | set(net["treffer"])),
                                                 "hochgestuft": True}
            nid = self.store.insert(mail, result, quelle=quelle, audio_datei=audio_name,
                                    audio_dauer_s=audio_dauer, transkript_ms=transkript_ms,
                                    sprache=sprache, text_original=text_original)
            if self.analytics is not None:
                try:
                    self.analytics.log_classified(nid, mail["kanal"], result, quelle=quelle,
                                                  transkript_ms=transkript_ms)
                except Exception:
                    log.exception("chDB insert failed (message is stored anyway)")
            job.nachricht_id, job.status = nid, "fertig"
            self._finish(job, "verarbeitet")
        except Exception as e:
            log.exception("job %s failed", job.id)
            job.status, job.fehler = "fehler", str(e)[:200]
            self._finish(job, "abgelehnt")
            if job.kind == "voicemail" and job.nachricht_id is None:
                # A failed job never reaches the store, so nothing references the file: remove it.
                try:
                    Path(job.payload["audio"]).unlink(missing_ok=True)
                except OSError:
                    log.warning("could not remove failed upload for job %s", job.id)

    # ------------------------------------------------------------------ folder watcher
    PENDING = "in_arbeit"  # picked up, not yet sorted and stored

    def recover_pending(self) -> int:
        """Put files left in in_arbeit/ by a stopped run back into the inbox to be sorted again."""
        pending = self.inbox / self.PENDING
        n = 0
        try:
            entries = sorted(pending.iterdir())
        except FileNotFoundError:
            return 0
        for f in entries:
            if not f.is_file() or f.is_symlink():
                continue
            name = f.name.split("__", 1)[1] if "__" in f.name else f.name
            sub = "mail" if Path(name).suffix.lower() in (".eml", ".json") else "voicemail"
            target = self.inbox / sub / name
            if target.exists():
                target = target.with_name(f"{target.stem}-{uuid.uuid4().hex[:6]}{target.suffix}")
            try:
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.replace(f, target)
                n += 1
            except OSError:
                log.warning("could not recover %s", f.name)
        if n:
            log.info("recovered %d unsorted inbox file(s) from %s/", n, self.PENDING)
        return n

    def _finish(self, job: Job, sub: str) -> None:
        """Archive the job's inbox file (if it came from the folder) once the job is done."""
        archived = job.payload.pop("archiv", None)
        if archived:
            try:
                self._move(Path(archived), sub)
            except OSError:
                log.warning("could not archive inbox file of job %s", job.id)

    def _watch(self) -> None:
        mail_dir, vm_dir = self.inbox / "mail", self.inbox / "voicemail"
        while not self._stop.is_set():
            try:
                # Leave files in the inbox while the queue is full; they are picked up on a later poll.
                for f in sorted(mail_dir.iterdir()):
                    if not self.has_capacity():
                        break
                    if f.suffix.lower() in (".eml", ".json"):
                        self._ingest_mail_file(f, mail_dir)
                for f in sorted(vm_dir.iterdir()):
                    if not self.has_capacity():
                        break
                    if f.suffix.lower() in AUDIO_EXT:
                        self._ingest_audio_file(f, vm_dir)
            except FileNotFoundError:
                config.ensure_dirs()
            except Exception:
                log.exception("watcher error")
            self._stop.wait(2.0)

    def _move(self, f: Path, sub: str, fd: Optional[int] = None, keep_name: bool = False) -> Optional[Path]:
        """Archive an inbox entry. With `fd`, move only if the entry still IS the opened inode.

        keep_name: prefix the original name instead of renaming (in_arbeit/, so a restart can put
        the file back under its own name; voicemail file names carry the caller)."""
        if fd is not None:
            try:
                cur, opened = os.stat(f, follow_symlinks=False), os.fstat(fd)
            except OSError:
                return None
            if (cur.st_dev, cur.st_ino) != (opened.st_dev, opened.st_ino):
                log.warning("inbox entry %s was replaced during processing; left untouched", f.name)
                return None
        name = f.name.split("__", 1)[1] if "__" in f.name else f.name
        if keep_name:
            dest = self.inbox / sub / f"{uuid.uuid4().hex[:8]}__{name}"
        else:
            dest = self.inbox / sub / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}{f.suffix.lower()}"
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.move(str(f), dest)
        try:  # moves preserve the producer's mode (e.g. 0644); archived health data must be owner-only
            # fchmod on a no-follow descriptor: never chmod a symlink's target.
            dfd = os.open(dest, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
            try:
                os.fchmod(dfd, 0o600)
            finally:
                os.close(dfd)
        except OSError:
            log.warning("could not restrict permissions of %s", dest.name)
        return dest

    def _ingest_mail_file(self, f: Path, mail_dir: Path) -> None:
        # Open once (no-follow, regular-file verified) and use only the descriptor from here on.
        fd = open_inbox_file(f, mail_dir)
        if fd is None:
            return
        try:
            if not _stable_fd(fd):
                return
            if os.fstat(fd).st_size > MAX_MAIL_BYTES:
                self._move(f, "abgelehnt", fd)
                return
            os.lseek(fd, 0, os.SEEK_SET)
            with os.fdopen(fd, "rb", closefd=False) as fh:
                raw = fh.read(MAX_MAIL_BYTES + 1)
            try:
                if len(raw) > MAX_MAIL_BYTES:
                    raise ValueError("mail too large")
                mail = parse_mail_bytes(raw, f.suffix)
            except Exception as e:
                log.warning("rejected %s: %s", f.name, e)
                self._move(f, "abgelehnt", fd)
                return
            pending = self._move(f, self.PENDING, fd, keep_name=True)
            if pending is None:
                return
        finally:
            os.close(fd)
        job = Job(id=uuid.uuid4().hex[:12], kind="mail",
                  payload={"mail": mail, "quelle": "ordner", "archiv": str(pending)})
        self._enqueue(job, enforce_limit=False)  # capacity checked by _watch

    def _ingest_audio_file(self, f: Path, vm_dir: Path) -> None:
        fd = open_inbox_file(f, vm_dir)
        if fd is None:
            return
        dest: Optional[Path] = None
        try:
            if not _stable_fd(fd):
                return
            ok = sniff_audio(os.pread(fd, 16, 0)) is not None
            if not ok or os.fstat(fd).st_size > config.MAX_UPLOAD_BYTES:
                self._move(f, "abgelehnt", fd)
                return
            # Copy from the validated descriptor into the private uploads dir under a random
            # name (the inbox pathname is never reopened), then archive the original.
            dest = config.DATA_DIR / "uploads" / f"{uuid.uuid4().hex}{f.suffix.lower()}"
            out_fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
            copied, too_big = 0, False
            with os.fdopen(out_fd, "wb") as out:
                offset = 0
                while True:
                    chunk = os.pread(fd, 1024 * 1024, offset)
                    if not chunk:
                        break
                    offset += len(chunk)
                    copied += len(chunk)
                    if copied > config.MAX_UPLOAD_BYTES:
                        too_big = True
                        break
                    out.write(chunk)
            if too_big:
                dest.unlink(missing_ok=True)
                dest = None
                self._move(f, "abgelehnt", fd)
                return
            try:
                too_long = audio_too_long(audio_duration_s(dest))
            except Exception:  # unprobeable: the decode-time limit in to_wav16k still applies
                too_long = False
            if too_long:
                log.warning("rejected %s: audio longer than %d s", f.name, config.MAX_AUDIO_SECONDS)
                dest.unlink(missing_ok=True)
                dest = None
                self._move(f, "abgelehnt", fd)
                return
            absender = _caller_from_name(f.stem)
            pending = self._move(f, self.PENDING, fd, keep_name=True)
            if pending is None:
                dest.unlink(missing_ok=True)
                return
            audio_dest, dest = dest, None
        except BaseException:
            if dest is not None:
                dest.unlink(missing_ok=True)
            raise
        finally:
            os.close(fd)
        # The archive path is part of the payload before the job is queued (the worker may run at once).
        job = Job(id=uuid.uuid4().hex[:12], kind="voicemail",
                  payload={"audio": str(audio_dest), "absender": absender, "quelle": "ordner",
                           "eingang": None, "archiv": str(pending)})
        self._enqueue(job, enforce_limit=False)  # capacity checked by _watch


def _now() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def _stable_fd(fd: int, wait: float = 0.3) -> bool:
    """Skip files still being written (checked on the opened inode, not the pathname)."""
    s1 = os.fstat(fd)
    time.sleep(wait)
    s2 = os.fstat(fd)
    return s1.st_size == s2.st_size and s1.st_mtime_ns == s2.st_mtime_ns and s1.st_size > 0


def _caller_from_name(stem: str) -> str:
    """'+49 171 2345678_anruf' -> '+49 171 2345678'; anything else -> 'Anrufbeantworter'."""
    import re

    m = re.match(r"^(\+?[\d ]{6,20})", stem.replace("_", " "))
    return m.group(1).strip() if m else "Anrufbeantworter"


def parse_mail_file(f: Path) -> dict:
    """Parse .eml (RFC 822) or .json ({kanal?, absender, betreff, text, eingang?}) into a mail dict."""
    return parse_mail_bytes(f.read_bytes(), f.suffix)


def parse_mail_bytes(raw: bytes, suffix: str) -> dict:
    if suffix.lower() == ".json":
        d = json.loads(raw.decode("utf-8"))
        if not isinstance(d, dict) or not isinstance(d.get("text"), str):
            raise ValueError("JSON mail needs a 'text' string")
        return {"kanal": "mail", "absender": str(d.get("absender") or "unbekannt")[:200],
                "betreff": (str(d["betreff"])[:300] if d.get("betreff") else None),
                "text": d["text"][:50_000], "eingang": str(d.get("eingang") or _now())[:25]}
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body is not None else ""
    anhaenge = _attachments(msg, body)
    eingang = _now()
    if msg["date"]:
        try:
            eingang = msg["date"].datetime.astimezone().replace(tzinfo=None, microsecond=0).isoformat()
        except Exception:
            pass
    return {"kanal": "mail", "absender": str(msg["from"] or "unbekannt")[:200],
            "betreff": str(msg["subject"])[:300] if msg["subject"] else None,
            "text": text[:50_000], "eingang": eingang, "anhaenge": anhaenge}


def _attachments(msg, body) -> list[dict]:
    """List attachments by name, type and size; for PDFs also read the text layer (app.pdftext,
    separate time-limited process). Other types (images, Word, zip) are listed by name only.

    A part counts as an attachment if it is marked `attachment`, or carries a file name and is not
    marked `inline` (inline logos in HTML signatures are skipped). The chosen text body never counts.
    PDF text is read for at most MAX_PDF_READS attachments per mail.
    """
    out: list[dict] = []
    reads = 0
    for part in msg.walk():
        if part is body or part.is_multipart():
            continue
        disp = part.get_content_disposition()
        try:
            name = part.get_filename()
        except Exception:  # malformed RFC 2231 parameters
            name = None
        if not (disp == "attachment" or (name and disp != "inline")):
            continue
        try:
            data = part.get_payload(decode=True) or b""
        except Exception:
            data = b""
        a = {"name": _safe_name(name), "typ": part.get_content_type()[:100], "bytes": len(data)}
        if reads < MAX_PDF_READS and is_pdf(a["name"], a["typ"], data):
            reads += 1
            r = pdf_text(data)
            a.update(text=r["text"], seiten=r["seiten"], gekuerzt=r["gekuerzt"])
            if r.get("fehler"):
                log.info("PDF attachment not read: %s", r["fehler"])
        out.append(a)
        if len(out) >= MAX_ATTACHMENTS:
            break
    return out


def prepare_attachments(mail: dict, engine: Engine) -> None:
    """Give every attachment that has text a language and, unless it is English already, an
    English version (`text_en`), so staff who do not read the original language get a common one
    and /api/translate can go on from it. Unless it is German, also a German version of the part
    the sorter reads (`text_de`). Runs on the worker thread with the local chat model, BEFORE the
    mail is classified; without the model nothing is translated (both stay absent)."""
    from app.textlang import guess_language

    for a in mail.get("anhaenge") or []:
        text = (a.get("text") or "").strip()
        if not text or a.get("sprache"):
            continue
        a["sprache"] = guess_language(text[:3000]) or "?"
        source = None if a["sprache"] == "?" else a["sprache"]
        if a["sprache"] != "en":
            try:
                res = engine.translate_text(text, "en", source=source)
            except Exception:
                log.exception("attachment translation failed (attachment stored untranslated)")
            else:
                if res["backend"] == "llama.cpp" and res["text"]:
                    a["text_en"], a["text_en_gekuerzt"] = res["text"], res["gekuerzt"]
        if a["sprache"] != "de":
            # The sorter is trained on German: it reads a German version of the part it sees.
            try:
                res = engine.translate_text(text[:SORTER_BUDGET], "de", source=source)
            except Exception:
                log.exception("attachment translation to German failed (sorter reads the original)")
            else:
                if res["backend"] == "llama.cpp" and res["text"]:
                    a["text_de"] = res["text"]


def _safe_name(name: Optional[str]) -> str:
    """Sender-controlled file name -> one short display line (no path, no control characters)."""
    name = re.sub(r"[\x00-\x1f\x7f]+", " ", str(name or "")).replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\[\]<>]", "_", name)  # cannot close the [Anhang: …] line or look like HTML
    name = re.sub(r"\s+", " ", name).strip()
    return name[:MAX_ATTACHMENT_NAME] or "(ohne Namen)"


def sorter_view(mail: dict) -> dict:
    """The mail as the sorter model sees it: the body, then each attachment. (The safety net
    scans `safety_text(mail)` instead: the mail's own words only.)

    Read PDFs are shown with their text (German version if one was made at ingest, else the
    original), cut so that body + attachments stay inside the sorter's 4,000-character window
    (shared.prompt_format.MAX_TEXT_CHARS); the body always comes first and is never shortened here.
    Other attachments keep the one-line note. The stored text stays the sender's own words."""
    if not mail.get("anhaenge"):
        return mail
    body = (mail.get("text") or "").rstrip()
    return {**mail, "text": (body + "\n\n" if body else "") + attachment_note(mail["anhaenge"], len(body))}


def safety_text(mail: dict) -> str:
    """What the red-flag safety net scans: subject + the mail's own text, never attachment text.
    A discharge letter's history ("Aufnahme wegen Brustschmerzen") must not raise an emergency;
    the model reads the PDF and judges whether it is acute."""
    return f"{mail.get('betreff') or ''}\n{mail.get('text') or ''}"


SORTER_BUDGET = 3800      # characters for body + attachments (sorter window: 4,000)
MIN_PDF_EXCERPT = 400     # every read PDF gets at least this much, even after a long body


def sorter_pdf_text(a: dict) -> str:
    """The PDF text the sorter reads: the German version if there is one, else the original."""
    return (a.get("text_de") or a.get("text") or "").strip()


def attachment_note(anhaenge: list[dict], body_len: int = 0) -> str:
    """What the sorter sees for attachments, after the mail body. A read PDF:

        [Anhang: Laborbefund.pdf (PDF, 240 KB, 2 Seiten) – Inhalt:]
        <text of the PDF, shortened to the budget>
        [Ende Anhang]

    Anything else (images, Word, scans without text): one line,
    `[Anhang: foto.jpg (image/jpeg, 90 KB) – Inhalt nicht gelesen]`."""
    readable = [a for a in anhaenge if sorter_pdf_text(a)]
    per_pdf = max(MIN_PDF_EXCERPT, (SORTER_BUDGET - body_len - 120 * len(anhaenge)) // max(1, len(readable)))
    lines = []
    for a in anhaenge:
        typ = "PDF" if a.get("typ") == "application/pdf" or a["name"].lower().endswith(".pdf") \
            else (a.get("typ") or "Datei")
        kb = max(1, round((a.get("bytes") or 0) / 1024))
        text = sorter_pdf_text(a)
        if not text:
            lines.append(f"[Anhang: {a['name']} ({typ}, {kb} KB) – Inhalt nicht gelesen]")
            continue
        seiten = f", {a['seiten']} Seiten" if a.get("seiten") else ""
        cut = len(text) > per_pdf or a.get("gekuerzt")
        excerpt = _neutralize_markers(text[:per_pdf].rstrip())
        lines += [f"[Anhang: {a['name']} ({typ}, {kb} KB{seiten}) – Inhalt:]", excerpt
                  + ("\n[…gekürzt…]" if cut else ""), "[Ende Anhang]"]
    return "\n".join(lines)


def _neutralize_markers(text: str) -> str:
    """PDF text must not close the attachment block or forge another one ("[Ende Anhang]",
    "[Kanal: …]"): square brackets in it become round ones."""
    return text.replace("[", "(").replace("]", ")")
