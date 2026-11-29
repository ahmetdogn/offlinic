"""Apple Mail account selection: which accounts feed Offlinic. Mail itself is mocked (no osascript)."""

import stat
import subprocess

import pytest

from app import mailaccounts as ma

A = "151EF31E-F4B7-40AD-8BC0-FE6BB91E8170"
B = "2d09e721-35fc-4c22-80c4-ac188cd69a45"  # lower case on purpose: stored upper case


def _fake_mail(monkeypatch, out="", rc=0, err=""):
    def run(cmd, **kw):
        assert cmd[0] == "/usr/bin/osascript"
        return subprocess.CompletedProcess(cmd, rc, stdout=out, stderr=err)
    monkeypatch.setattr(ma.subprocess, "run", run)


@pytest.fixture(autouse=True)
def _empty_selection():
    for f in (ma.selection_file(), ma.imported_file()):
        f.unlink(missing_ok=True)
    yield
    for f in (ma.selection_file(), ma.imported_file()):
        f.unlink(missing_ok=True)


def test_no_selection_means_nothing_imported():
    assert ma.load_selected() == []


def test_save_roundtrip_dedup_upper_and_owner_only():
    assert ma.save_selected([A, B, B.upper()]) == [A, B.upper()]
    assert ma.load_selected() == [A, B.upper()]
    assert stat.S_IMODE(ma.selection_file().stat().st_mode) == 0o600
    assert ma.save_selected([]) == [] and ma.load_selected() == []


@pytest.mark.parametrize("bad", ["", "abc", A + "\n" + B, "../../etc/passwd", A[:-1] + "Z"])
def test_save_rejects_malformed_ids(bad):
    with pytest.raises(ValueError):
        ma.save_selected([bad])
    assert ma.load_selected() == []  # nothing half-written


def test_list_accounts_parses_mail_output(monkeypatch):
    _fake_mail(monkeypatch, f"{A}\tPraxis\tpraxis@example.de,info@example.de\n{B}\tPrivat\t\ngarbage line\n")
    assert ma.list_accounts() == [
        {"id": A, "name": "Praxis", "adressen": ["praxis@example.de", "info@example.de"]},
        {"id": B.upper(), "name": "Privat", "adressen": []},
    ]


def test_list_accounts_mail_not_running_or_denied(monkeypatch):
    _fake_mail(monkeypatch, "NOT_RUNNING\n")
    with pytest.raises(ma.MailUnavailable, match="nicht geöffnet"):
        ma.list_accounts()
    _fake_mail(monkeypatch, rc=1, err="execution error: Not authorized to send Apple events (-1743)")
    with pytest.raises(ma.MailUnavailable, match="Automation"):
        ma.list_accounts()


def test_api_lists_and_saves(client, monkeypatch):
    _fake_mail(monkeypatch, f"{A}\tPraxis\tpraxis@example.de\n{B}\tPrivat\tich@example.de\n")
    d = client.get("/api/mailkonten").json()
    assert d["fehler"] is None and d["verbunden"] == []
    assert [k["verbunden"] for k in d["konten"]] == [False, False]

    r = client.post("/api/mailkonten", json={"ids": [A]})
    assert r.status_code == 200 and r.json() == {"verbunden": [A]}
    d = client.get("/api/mailkonten").json()
    assert [k["verbunden"] for k in d["konten"]] == [True, False]

    assert client.post("/api/mailkonten", json={"ids": ["nope"]}).status_code == 400
    assert ma.load_selected() == [A]


def test_api_keeps_selection_when_mail_is_closed(client, monkeypatch):
    ma.save_selected([A])
    _fake_mail(monkeypatch, "NOT_RUNNING")
    d = client.get("/api/mailkonten").json()
    assert d["konten"] == [] and d["verbunden"] == [A] and "nicht geöffnet" in d["fehler"]


def test_api_requires_login(anon):
    assert anon.get("/api/mailkonten").status_code == 401
    assert anon.post("/api/mailkonten", json={"ids": [A]}).status_code == 401


# ---------------------------------------------------------------- import of mail already in Mail

def _mail_inbox(monkeypatch, msgs, running=True):
    """msgs: {mail_id: (message_id, source)}. Answers the list and the source scripts like Mail."""
    calls = []

    def run(cmd, **kw):
        script, args = cmd[2], cmd[3:]
        calls.append(args)
        if not running:
            out = "NOT_RUNNING"
        elif "date received" in script:
            out = "".join(f"{i}\t{mid}\n" for i, (mid, _) in msgs.items())
        else:
            sep = args[1]
            out = "".join(msgs[int(i)][1] + sep for i in args[2:]) + "\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
    monkeypatch.setattr(ma.subprocess, "run", run)
    return calls


def _emls():
    return sorted((ma.config.INBOX_DIR / "mail").glob("*.eml"))


@pytest.fixture
def clean_inbox():
    for f in _emls():
        f.unlink()
    yield
    for f in _emls():
        f.unlink()


def _src(n):
    return f"From: p{n}@example.de\nSubject: Termin {n}\n\nHallo {n}\n"


def test_import_without_selection_does_nothing(monkeypatch, clean_inbox):
    calls = _mail_inbox(monkeypatch, {1: ("a@x", _src(1))})
    assert ma.import_existing()["konten"] == 0
    assert calls == [] and _emls() == []


def test_import_saves_owner_only_and_skips_on_second_click(monkeypatch, clean_inbox):
    ma.save_selected([A])
    msgs = {i: (f"m{i}@x" if i != 3 else "", _src(i)) for i in range(1, 4)}  # 3 has no Message-ID
    _mail_inbox(monkeypatch, msgs)
    r = ma.import_existing()
    assert (r["importiert"], r["bereits"], r["gekappt"]) == (3, 0, False)
    files = _emls()
    assert len(files) == 3 and not list((ma.config.INBOX_DIR / "mail").glob("*.part"))
    assert all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in files)
    assert sorted(f.read_text() for f in files) == sorted(_src(i) for i in range(1, 4))
    assert ma.imported_ids() == {"m1@x", "m2@x", f"{A}:3"}

    r = ma.import_existing()
    assert (r["importiert"], r["bereits"]) == (0, 3) and len(_emls()) == 3


def test_import_skips_what_the_mail_rule_already_saved(monkeypatch, clean_inbox):
    ma.save_selected([A])
    ma.imported_file().write_text("m1@x\n")  # the rule script appends Message-IDs here
    _mail_inbox(monkeypatch, {1: ("m1@x", _src(1)), 2: ("m2@x", _src(2))})
    r = ma.import_existing()
    assert (r["importiert"], r["bereits"]) == (1, 1)


def test_import_limit_and_batches(monkeypatch, clean_inbox):
    ma.save_selected([A])
    calls = _mail_inbox(monkeypatch, {i: (f"m{i}@x", _src(i)) for i in range(1, 26)})
    r = ma.import_existing(limit=21)
    assert (r["importiert"], r["gekappt"]) == (21, True)
    assert [len(c) - 2 for c in calls[1:]] == [10, 10, 1]  # sources fetched 10 at a time
    r = ma.import_existing(limit=21)
    assert (r["importiert"], r["bereits"], r["gekappt"]) == (4, 21, False)


def test_import_skips_oversized_mail(monkeypatch, clean_inbox):
    ma.save_selected([A])
    monkeypatch.setattr(ma, "MAX_MAIL_BYTES", 60)
    _mail_inbox(monkeypatch, {1: ("m1@x", _src(1)), 2: ("m2@x", _src(2) + "x" * 100)})
    r = ma.import_existing()
    assert (r["importiert"], r["zu_gross"]) == (1, 1) and ma.imported_ids() == {"m1@x"}


def test_api_import(client, monkeypatch, clean_inbox):
    ma.save_selected([A])
    _mail_inbox(monkeypatch, {1: ("m1@x", _src(1))})
    r = client.post("/api/mailkonten/import")
    assert r.status_code == 200 and r.json()["importiert"] == 1
    _mail_inbox(monkeypatch, {}, running=False)
    r = client.post("/api/mailkonten/import")
    assert r.status_code == 503 and "nicht geöffnet" in r.json()["fehler"]


# ---------------------------------------------------------------- install button (no Terminal needed)

def _fake_installer(monkeypatch, tmp_path, rc=0, creates=True):
    dest = tmp_path / "Offlinic.scpt"
    monkeypatch.setattr(ma, "RULE_SCRIPT", dest)
    monkeypatch.setattr(ma.sys, "platform", "darwin")
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw["env"]))
        if creates:
            dest.write_text("compiled")
        return subprocess.CompletedProcess(cmd, rc, stdout="", stderr="")
    monkeypatch.setattr(ma.subprocess, "run", run)
    return calls


def test_install_runs_fixed_script_with_this_installs_folders(monkeypatch, tmp_path):
    calls = _fake_installer(monkeypatch, tmp_path)
    assert ma.install_rule_script() == tmp_path / "Offlinic.scpt" and ma.rule_script_installed()
    (cmd, env), = calls
    assert cmd == ["/bin/bash", str(ma.INSTALL_SCRIPT)] and ma.INSTALL_SCRIPT.is_file()
    assert env["OFFLINIC_INBOX_DIR"] == str(ma.config.INBOX_DIR)
    assert env["OFFLINIC_DATA_DIR"] == str(ma.config.DATA_DIR)


@pytest.mark.parametrize("rc,creates", [(1, True), (0, False)])
def test_install_failure_is_reported(monkeypatch, tmp_path, rc, creates):
    _fake_installer(monkeypatch, tmp_path, rc=rc, creates=creates)
    with pytest.raises(ma.MailUnavailable, match="nicht installiert"):
        ma.install_rule_script()


def test_install_only_on_macos(monkeypatch, tmp_path):
    calls = _fake_installer(monkeypatch, tmp_path)
    monkeypatch.setattr(ma.sys, "platform", "linux")
    with pytest.raises(ma.MailUnavailable, match="macOS"):
        ma.install_rule_script()
    assert calls == []


def test_api_install(client, anon, monkeypatch, tmp_path):
    _fake_installer(monkeypatch, tmp_path)
    assert anon.post("/api/mailkonten/regel").status_code == 401
    r = client.post("/api/mailkonten/regel")
    assert r.status_code == 200 and r.json() == {"regel_skript": True}
    _fake_installer(monkeypatch, tmp_path, rc=1)
    assert client.post("/api/mailkonten/regel").status_code == 503
