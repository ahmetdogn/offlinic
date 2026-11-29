"""Call-back: number extraction and the /anrufen endpoint (dialling itself is stubbed)."""

import pytest

from app import phone
from app.tests.conftest import wait_job


@pytest.mark.parametrize("text,wahl", [
    ("Bitte zurückrufen 0176 5512 3390 danke", ["+4917655123390"]),
    ("Tel: +49 30 1234567, oder (030) 12 34 56", ["+49301234567", "+4930123456"]),
    ("0151-2233 4455 / 0160 9988 7766", ["+4915122334455", "+4916099887766"]),
    ("Nr. 0049 89 1234567.", ["+49891234567"]),
    ("IBAN DE89 3704 0044 0532 0130 00", []),
    ("am 01.03.2026 um 08:30, PLZ 10115, KVNR A123456789", []),
])
def test_extract(text, wahl):
    assert [n["wahl"] for n in phone.extract(text)] == wahl


def test_extract_dedupes_and_caller_first():
    got = phone.extract("+49 176 55123390", None, "Rückruf unter 0176 5512 3390 oder 030 1234567")
    assert [n["wahl"] for n in got] == ["+4917655123390", "+49301234567"]


def test_dial_rejects_anything_but_e164():
    for bad in ("0176123456", "+49 30 1", "+4930123456;open x", "tel:+4930123456"):
        with pytest.raises(ValueError):
            phone.dial(bad)


def test_anrufen_endpoint(client, monkeypatch):
    dialled = []
    monkeypatch.setattr(phone, "dial", dialled.append)
    job = client.post("/api/mail", json={"kanal": "mail", "absender": "schulz@example.de", "betreff": "Rezept",
                                         "text": "Bitte Rückruf unter 0176 5512 3390."}).json()
    nid = wait_job(client, job["job_id"])["nachricht_id"]
    d = client.get(f"/api/nachricht/{nid}").json()
    assert d["nummern"] == [{"anzeige": "0176 5512 3390", "wahl": "+4917655123390"}]

    assert client.post(f"/api/nachricht/{nid}/anrufen", json={"nummer": "+4930999999"}).status_code == 400
    r = client.post(f"/api/nachricht/{nid}/anrufen", json={})
    assert r.status_code == 200 and r.json() == {"id": nid, "nummer": "+4917655123390", "gestartet": True}
    assert dialled == ["+4917655123390"]

    def boom(_):
        raise RuntimeError("no phone")
    monkeypatch.setattr(phone, "dial", boom)
    assert client.post(f"/api/nachricht/{nid}/anrufen", json={}).status_code == 503


def test_anrufen_without_number(client, monkeypatch):
    monkeypatch.setattr(phone, "dial", lambda w: pytest.fail("must not dial"))
    job = client.post("/api/mail", json={"kanal": "mail", "absender": "a@example.de", "betreff": "x",
                                         "text": "Kein Notfall, nur ein Rezept."}).json()
    nid = wait_job(client, job["job_id"])["nachricht_id"]
    assert client.get(f"/api/nachricht/{nid}").json()["nummern"] == []
    assert client.post(f"/api/nachricht/{nid}/anrufen", json={}).status_code == 404


def test_heute_gives_open_emergencies_their_numbers(client):
    r = client.post("/api/classify?model=tuned", json={"speichern": True, "nachricht": {
        "kanal": "voicemail", "absender": "+49 176 55123390", "betreff": "",
        "text": "Mein Mann hat starken Druck auf der Brust und schwitzt, bitte sofort zurückrufen."}}).json()
    assert r["final_prioritaet"] == "notfall"
    msgs = client.get("/api/heute").json()["nachrichten"]
    m = next(x for x in msgs if x["id"] == r["id"])
    assert m["nummern"] == [{"anzeige": "+49 176 55123390", "wahl": "+4917655123390"}]
    assert all("nummern" not in x for x in msgs if x["final_prioritaet"] != "notfall")
    client.post(f"/api/nachricht/{r['id']}/erledigt")
    m = next(x for x in client.get("/api/heute").json()["nachrichten"] if x["id"] == r["id"])
    assert "nummern" not in m
