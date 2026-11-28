"""Ingest pipeline: inbox folders + uploads -> (transcribe) -> classify -> SQLite + chDB.

One worker thread drains a queue, so the API and UI never block on inference. A watcher thread
polls inbox/mail/ (*.eml, *.json) and inbox/voicemail/ (audio) every 2 s; processed files move to
inbox/verarbeitet/, rejected ones to inbox/abgelehnt/.
"""

from __future__ import annotations

import datetime as dt
import email
import email.policy
import json
import logging
import os
import queue
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app import config
from app.engine import Engine, audio_duration_s
from app.security import AUDIO_EXT, safe_inbox_file, sniff_audio
from app.store import Store

log = logging.getLogger("offlinic.ingest")

MAX_MAIL_BYTES = 2 * 1024 * 1024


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
            result = self.engine.classify(mail, "tuned")
            if text_original:  # safety net also reads the caller's original words (English red flags)
                from app.safety import apply_backstop
                net = apply_backstop(text_original, result["final_prioritaet"], result.get("kategorie"))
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
        except Exception as e:
            log.exception("job %s failed", job.id)
            job.status, job.fehler = "fehler", str(e)[:200]
            if job.kind == "voicemail" and job.nachricht_id is None:
                # A failed job never reaches the store, so nothing references the file: remove it.
                try:
                    Path(job.payload["audio"]).unlink(missing_ok=True)
                except OSError:
                    log.warning("could not remove failed upload for job %s", job.id)

    # ------------------------------------------------------------------ folder watcher
    def _watch(self) -> None:
        mail_dir, vm_dir = self.inbox / "mail", self.inbox / "voicemail"
        while not self._stop.is_set():
            try:
                # Leave files in the inbox while the queue is full; they are picked up on a later poll.
                for f in sorted(mail_dir.iterdir()):
                    if not self.has_capacity():
                        break
                    if f.suffix.lower() in (".eml", ".json") and safe_inbox_file(f, mail_dir):
                        self._ingest_mail_file(f)
                for f in sorted(vm_dir.iterdir()):
                    if not self.has_capacity():
                        break
                    if f.suffix.lower() in AUDIO_EXT and safe_inbox_file(f, vm_dir):
                        self._ingest_audio_file(f)
            except FileNotFoundError:
                config.ensure_dirs()
            except Exception:
                log.exception("watcher error")
            self._stop.wait(2.0)

    def _move(self, f: Path, sub: str) -> Path:
        dest = self.inbox / sub / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}{f.suffix.lower()}"
        shutil.move(str(f), dest)
        try:  # moves preserve the producer's mode (e.g. 0644); archived health data must be owner-only
            os.chmod(dest, 0o600)
        except OSError:
            log.warning("could not restrict permissions of %s", dest.name)
        return dest

    def _ingest_mail_file(self, f: Path) -> None:
        if not _stable(f) or f.stat().st_size > MAX_MAIL_BYTES:
            if f.stat().st_size > MAX_MAIL_BYTES:
                self._move(f, "abgelehnt")
            return
        try:
            mail = parse_mail_file(f)
        except Exception as e:
            log.warning("rejected %s: %s", f.name, e)
            self._move(f, "abgelehnt")
            return
        self._move(f, "verarbeitet")
        self.submit_mail(mail, quelle="ordner", enforce_limit=False)  # capacity checked by _watch

    def _ingest_audio_file(self, f: Path) -> None:
        if not _stable(f):
            return
        with open(f, "rb") as fh:
            ok = sniff_audio(fh.read(16)) is not None
        if not ok or f.stat().st_size > config.MAX_UPLOAD_BYTES:
            self._move(f, "abgelehnt")
            return
        # Copy into the private uploads dir under a random name, then archive the original.
        dest = config.DATA_DIR / "uploads" / f"{uuid.uuid4().hex}{f.suffix.lower()}"
        shutil.copyfile(f, dest)
        dest.chmod(0o600)
        absender = _caller_from_name(f.stem)
        self._move(f, "verarbeitet")
        self.submit_voicemail(dest, absender=absender, quelle="ordner", enforce_limit=False)


def _now() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def _stable(f: Path, wait: float = 0.3) -> bool:
    """Skip files still being written."""
    s1 = f.stat().st_size
    time.sleep(wait)
    return f.exists() and f.stat().st_size == s1 and s1 > 0


def _caller_from_name(stem: str) -> str:
    """'+49 171 2345678_anruf' -> '+49 171 2345678'; anything else -> 'Anrufbeantworter'."""
    import re

    m = re.match(r"^(\+?[\d ]{6,20})", stem.replace("_", " "))
    return m.group(1).strip() if m else "Anrufbeantworter"


def parse_mail_file(f: Path) -> dict:
    """Parse .eml (RFC 822) or .json ({kanal?, absender, betreff, text, eingang?}) into a mail dict."""
    raw = f.read_bytes()
    if f.suffix.lower() == ".json":
        d = json.loads(raw.decode("utf-8"))
        if not isinstance(d, dict) or not isinstance(d.get("text"), str):
            raise ValueError("JSON mail needs a 'text' string")
        return {"kanal": "mail", "absender": str(d.get("absender") or "unbekannt")[:200],
                "betreff": (str(d["betreff"])[:300] if d.get("betreff") else None),
                "text": d["text"][:50_000], "eingang": str(d.get("eingang") or _now())[:25]}
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body is not None else ""
    eingang = _now()
    if msg["date"]:
        try:
            eingang = msg["date"].datetime.astimezone().replace(tzinfo=None, microsecond=0).isoformat()
        except Exception:
            pass
    return {"kanal": "mail", "absender": str(msg["from"] or "unbekannt")[:200],
            "betreff": str(msg["subject"])[:300] if msg["subject"] else None,
            "text": text[:50_000], "eingang": eingang}
