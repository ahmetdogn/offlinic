"""--demo replay: feed the demo emails and voicemails through the REAL pipeline (stage fallback).

Sources:
  app/demo/mails/*.jsonl   one email per line; `vor_min` = minutes before now it "arrived"
  app/demo/mails/*.json|*.eml   single emails (arrival = now)
  app/demo/voicemails/*    TTS voicemails (scripts/make_demo_voicemails.sh) + Gradium files

Emails are queued oldest first, then voicemails, so the inbox fills like a real morning and the
emergencies end up at the top. All content is synthetic; senders use example.* domains.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import shutil
import uuid
from pathlib import Path

from app import config
from app.ingest import parse_mail_file
from app.security import AUDIO_EXT, sniff_audio

log = logging.getLogger("offlinic.demo")


def demo_mails(folder: Path | None = None, now: dt.datetime | None = None) -> list[dict]:
    folder = folder or config.DEMO_DIR / "mails"
    now = now or dt.datetime.now().replace(microsecond=0)
    out: list[tuple[float, dict]] = []
    if not folder.is_dir():
        return []
    for f in sorted(folder.iterdir()):
        if f.suffix == ".jsonl":
            for line in f.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                d = json.loads(line)
                vor = float(d.get("vor_min", 0))
                out.append((vor, {"kanal": "mail", "absender": d["absender"], "betreff": d.get("betreff"),
                                  "text": d["text"],
                                  "eingang": (now - dt.timedelta(minutes=vor)).isoformat()}))
        elif f.suffix in (".json", ".eml"):
            try:
                out.append((0.0, parse_mail_file(f)))
            except Exception as e:
                log.warning("skip %s: %s", f.name, e)
    return [m for _, m in sorted(out, key=lambda x: -x[0])]  # oldest first


def replay(app, voicemails: bool = True) -> int:
    n = 0
    for mail in demo_mails():
        app.ingest.submit_mail(mail, quelle="demo", enforce_limit=False)
        n += 1
    if voicemails:
        for f in sorted((config.DEMO_DIR / "voicemails").glob("*")):
            if f.suffix.lower() not in AUDIO_EXT or not f.is_file() or f.is_symlink():
                continue
            with open(f, "rb") as fh:
                if sniff_audio(fh.read(16)) is None:
                    continue
            dest = config.DATA_DIR / "uploads" / f"{uuid.uuid4().hex}{f.suffix.lower()}"
            shutil.copyfile(f, dest)
            dest.chmod(0o600)
            app.ingest.submit_voicemail(dest, absender=_caller(f.stem), quelle="demo",
                                       enforce_limit=False)
            n += 1
    log.info("demo replay queued %d messages", n)
    return n


def _caller(stem: str) -> str:
    m = re.search(r"(\+?\d[\d ]{6,18})", stem.replace("_", " "))
    return m.group(1).strip() if m else "Anrufbeantworter"
