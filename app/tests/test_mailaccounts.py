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
    ma.selection_file().unlink(missing_ok=True)
    yield
    ma.selection_file().unlink(missing_ok=True)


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
