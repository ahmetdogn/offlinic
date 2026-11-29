"""Inbox files are archived only after their message is sorted and stored, and survive a restart."""

import threading
import time

EML = b"From: patientin@example.de\nSubject: Rezept bitte\n\nIch brauche ein neues Rezept.\n"


def _wait(cond, timeout=20):
    t0 = time.time()
    while not cond() and time.time() - t0 < timeout:
        time.sleep(0.05)
    return cond()


def _files(ing, sub):
    d = ing.inbox / sub
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


def _clear(ing):
    for sub in ("mail", "voicemail", "in_arbeit", "verarbeitet", "abgelehnt"):
        d = ing.inbox / sub
        if d.exists():
            for p in d.iterdir():
                p.unlink()


def test_file_waits_in_in_arbeit_until_sorted(offlinic, monkeypatch):
    ing = offlinic.ingest
    _clear(ing)
    gate, orig = threading.Event(), offlinic.engine.classify

    def slow(*a, **kw):
        gate.wait(10)
        return orig(*a, **kw)

    monkeypatch.setattr(offlinic.engine, "classify", slow)
    (ing.inbox / "mail").mkdir(parents=True, exist_ok=True)
    f = ing.inbox / "mail" / "rezept.eml"
    f.write_bytes(EML)
    ing._ingest_mail_file(f, ing.inbox / "mail")

    # Picked up but not yet sorted: original name kept, nothing archived yet.
    pending = _files(ing, "in_arbeit")
    assert len(pending) == 1 and pending[0].endswith("__rezept.eml")
    assert _files(ing, "verarbeitet") == [] and not f.exists()

    gate.set()
    assert _wait(lambda: _files(ing, "in_arbeit") == [] and len(_files(ing, "verarbeitet")) == 1)
    _clear(ing)


def test_failed_sort_goes_to_abgelehnt(offlinic, monkeypatch):
    ing = offlinic.ingest
    _clear(ing)

    def boom(*a, **kw):
        raise RuntimeError("model crashed")

    monkeypatch.setattr(offlinic.engine, "classify", boom)
    (ing.inbox / "mail").mkdir(parents=True, exist_ok=True)
    f = ing.inbox / "mail" / "kaputt.eml"
    f.write_bytes(EML)
    ing._ingest_mail_file(f, ing.inbox / "mail")
    assert _wait(lambda: _files(ing, "in_arbeit") == [] and len(_files(ing, "abgelehnt")) == 1)
    assert _files(ing, "verarbeitet") == []
    _clear(ing)


def test_restart_puts_unsorted_files_back(offlinic):
    ing = offlinic.ingest
    _clear(ing)
    pend = ing.inbox / "in_arbeit"
    pend.mkdir(parents=True, exist_ok=True)
    (pend / "a1b2c3d4__rezept.eml").write_bytes(EML)
    (pend / "e5f6a7b8__01_+49 171 4826193_notfall.wav").write_bytes(b"RIFF....WAVE")
    (ing.inbox / "mail").mkdir(parents=True, exist_ok=True)
    (ing.inbox / "mail" / "rezept.eml").write_bytes(b"other mail with the same name")
    (pend / "ffff0000__rezept.eml").write_bytes(EML)

    assert ing.recover_pending() == 3
    assert _files(ing, "in_arbeit") == []
    mail = _files(ing, "mail")
    assert len(mail) == 3 and "rezept.eml" in mail  # name clash: the second copy gets a suffix
    # Voicemail goes back under its own name: the caller is parsed from it.
    assert _files(ing, "voicemail") == ["01_+49 171 4826193_notfall.wav"]
    _clear(ing)
