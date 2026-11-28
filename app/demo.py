"""--demo replay: feed the demo voicemails and emails through the real pipeline (stage fallback).

Sources: app/demo/voicemails/* (TTS + Gradium files) and app/demo/mails/*.json|*.eml.
Messages are processed one after another with a short pause so the inbox fills visibly.
"""

from __future__ import annotations

import logging
import shutil
import time
import uuid

from app import config
from app.ingest import parse_mail_file
from app.security import AUDIO_EXT, sniff_audio

log = logging.getLogger("offlinic.demo")


def replay(app, pause_s: float = 1.0) -> int:
    n = 0
    mails = sorted((config.DEMO_DIR / "mails").glob("*")) if (config.DEMO_DIR / "mails").exists() else []
    for f in mails:
        if f.suffix.lower() in (".json", ".eml"):
            try:
                app.ingest.submit_mail(parse_mail_file(f), quelle="demo")
                n += 1
            except Exception as e:
                log.warning("skip %s: %s", f.name, e)
    vms = sorted((config.DEMO_DIR / "voicemails").glob("*"))
    for f in vms:
        if f.suffix.lower() not in AUDIO_EXT:
            continue
        with open(f, "rb") as fh:
            if sniff_audio(fh.read(16)) is None:
                continue
        dest = config.DATA_DIR / "uploads" / f"{uuid.uuid4().hex}{f.suffix.lower()}"
        shutil.copyfile(f, dest)
        dest.chmod(0o600)
        app.ingest.submit_voicemail(dest, absender=_caller(f.stem), quelle="demo")
        n += 1
        time.sleep(pause_s)
    log.info("demo replay queued %d messages", n)
    return n


def _caller(stem: str) -> str:
    import re

    m = re.search(r"(\+?\d[\d ]{6,18})", stem.replace("_", " "))
    return m.group(1).strip() if m else "Anrufbeantworter"
