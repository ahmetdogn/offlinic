"""API contract tests: every endpoint returns the JSON shape documented in docs/API.md."""

import subprocess

from app.tests.conftest import wait_job

TRIAGE_KEYS = {"kategorie", "prioritaet", "aktion", "frist", "zusammenfassung"}
SUMMARY_KEYS = {"id", "kanal", "absender", "betreff", "eingang", "kategorie", "prioritaet",
                "final_prioritaet", "aktion", "frist", "zusammenfassung", "sicherheitsnetz", "modell",
                "status", "erledigt_am", "audio", "grund"}

EMERGENCY = {"kanal": "mail", "absender": "becker@example.de", "betreff": "Mein Mann",
             "text": "Mein Mann hat seit einer halben Stunde starken Druck auf der Brust und schwitzt."}
REZEPT = {"kanal": "mail", "absender": "schulz@example.de", "betreff": "Folgerezept",
          "text": "Kein Notfall, ich brauche nur ein Rezept für Ramipril 5 mg."}


def test_status_public(anon):
    r = anon.get("/api/status")
    assert r.status_code == 200
    d = r.json()
    assert d["offline"] is True and d["pin_gesetzt"] is True
    assert {"tuned", "base", "chat", "whisper", "mock_aktiv", "bereit"} <= set(d["modelle"])


def test_classify_both_models_same_shape(client):
    for model in ("tuned", "base"):
        r = client.post(f"/api/classify?model={model}", json={"nachricht": REZEPT})
        assert r.status_code == 200, r.text
        d = r.json()
        assert TRIAGE_KEYS <= set(d)
        assert {"final_prioritaet", "sicherheitsnetz", "modell", "backend", "parse_status",
                "latenz_ms", "roh"} <= set(d)
        assert d["modell"] == model


def test_mail_flow_heute_detail_erledigt_cockpit(client):
    r = client.post("/api/classify?model=tuned", json={"nachricht": EMERGENCY, "speichern": True})
    nid = r.json()["id"]
    assert isinstance(nid, int)
    job = client.post("/api/mail", json=REZEPT).json()
    assert wait_job(client, job["job_id"])["status"] == "fertig"

    h = client.get("/api/heute").json()
    assert {"datum", "zaehler", "nachrichten", "warteschlange"} <= set(h)
    top = h["nachrichten"][0]
    assert SUMMARY_KEYS <= set(top)
    assert top["final_prioritaet"] == "notfall" and top["grund"]

    d = client.get(f"/api/nachricht/{nid}").json()
    assert d["text"].startswith("Mein Mann") and "audio_url" in d

    # live toggle: re-classify the stored message with the base model
    b = client.post("/api/classify?model=base", json={"id": nid}).json()
    assert b["id"] == nid and b["modell"] == "base"

    e = client.post(f"/api/nachricht/{nid}/erledigt").json()
    assert e["status"] == "erledigt" and e["erledigt_am"]
    assert client.post(f"/api/nachricht/{nid}/offen").json()["status"] == "offen"

    c = client.get("/api/cockpit").json()
    for k in ("pro_tag_kategorie", "notfaelle_heute", "mittlere_zeit_bis_erledigt_min", "latenz",
              "kanaele", "pro_stunde", "laeufe", "abfragen", "quelle"):
        assert k in c
    assert len(c["pro_tag_kategorie"]) > 10  # seeded history


def test_search_and_chat(client):
    client.post("/api/classify?model=tuned", json={"nachricht": REZEPT, "speichern": True})
    s = client.get("/api/suche", params={"q": "ramipril"}).json()
    assert s["treffer"] and "ausschnitt" in s["treffer"][0]
    nid = s["treffer"][0]["id"]
    c = client.post("/api/chat", json={"id": nid, "frage": "Welches Medikament?"}).json()
    assert {"id", "frage", "antwort", "latenz_ms", "modell"} <= set(c) and c["antwort"]


def test_voicemail_upload(client, tmp_path):
    wav = tmp_path / "vm.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                    "-ar", "16000", "-ac", "1", str(wav)], check=True)
    r = client.post("/api/voicemail", files={"datei": ("vm.wav", wav.read_bytes(), "audio/wav")},
                    data={"absender": "+49 171 0000000"})
    assert r.status_code == 202, r.text
    j = wait_job(client, r.json()["job_id"])
    assert j["status"] == "fertig" and j["nachricht_id"]
    d = client.get(f"/api/nachricht/{j['nachricht_id']}").json()
    assert d["kanal"] == "voicemail" and d["audio_url"]
    assert client.get(d["audio_url"]).status_code == 200


def test_404s(client):
    assert client.get("/api/nachricht/999999").status_code == 404
    assert client.post("/api/nachricht/999999/erledigt").status_code == 404
    assert "fehler" in client.get("/api/job/nope").json()


def test_demo_mails_parse_and_are_synthetic():
    import datetime as dt

    from app.demo import demo_mails

    now = dt.datetime(2026, 11, 29, 9, 0, 0)
    mails = demo_mails(now=now)
    assert len(mails) >= 30
    assert all(m["kanal"] == "mail" and m["text"] and m["absender"] for m in mails)
    assert all(".example." in m["absender"] or m["absender"].endswith(("example.de", "example.com", "example.org"))
               for m in mails)  # fictional senders only
    times = [m["eingang"] for m in mails]
    assert times == sorted(times) and max(times) <= now.isoformat()  # oldest first, none in future


def test_demo_replay_fills_inbox(offlinic, client):
    from app.demo import replay

    before = client.get("/api/heute").json()["zaehler"]["offen"]
    n = replay(offlinic, voicemails=False)
    import time
    t0 = time.time()
    while offlinic.ingest.pending() and time.time() - t0 < 60:
        time.sleep(0.1)
    time.sleep(0.3)
    h = client.get("/api/heute").json()
    assert h["zaehler"]["offen"] >= before + n - 1
    assert h["nachrichten"][0]["final_prioritaet"] == "notfall"


def test_engine_always_receives_eingang(offlinic, client):
    """Relative deadlines are resolved against the arrival time, so every path must pass it."""
    seen = []
    orig = offlinic.engine.classify

    def spy(mail, model="tuned", **kw):
        seen.append(mail.get("eingang"))
        return orig(mail, model, **kw)

    offlinic.engine.classify = spy
    try:
        given = "2026-11-27T08:30:00"
        client.post("/api/classify", json={"nachricht": {**REZEPT, "eingang": given}})
        client.post("/api/classify", json={"nachricht": REZEPT, "speichern": True})
        job = client.post("/api/mail", json=REZEPT).json()
        wait_job(client, job["job_id"])
    finally:
        offlinic.engine.classify = orig
    assert seen[0] == given
    assert len(seen) == 3 and all(isinstance(e, str) and len(e) >= 10 for e in seen), seen


def test_translate_contract_and_validation(client):
    nid = client.post("/api/classify", json={"nachricht": REZEPT, "speichern": True}).json()["id"]
    r = client.post("/api/translate", json={"id": nid, "sprache": "en"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert {"id", "sprache", "betreff", "text", "gekuerzt", "latenz_ms", "modell", "cache"} <= set(d)
    assert d["sprache"] == "en" and d["text"] and d["cache"] is False
    assert client.post("/api/translate", json={"id": nid, "sprache": "en"}).json()["cache"] is True
    de = client.post("/api/translate", json={"id": nid, "sprache": "de"}).json()
    assert de["text"] == REZEPT["text"]
    assert client.post("/api/translate", json={"id": nid, "sprache": "xx"}).status_code == 400
    assert client.post("/api/translate", json={"id": nid, "sprache": "../etc"}).status_code == 422
    assert client.post("/api/translate", json={"id": 999999, "sprache": "en"}).status_code == 404


def test_translate_chunks_long_text():
    from app.engine import _chunks

    text = "\n\n".join(f"Absatz {i}. " + "Satz mit Inhalt. " * 30 for i in range(8))
    parts = _chunks(text)
    assert len(parts) > 1 and all(len(p) <= 1300 for p in parts)
    assert "".join(parts).replace("\n", "").replace(" ", "") == text.replace("\n", "").replace(" ", "")


def test_foreign_voicemail_is_translated_before_classifying(offlinic, client, tmp_path):
    """English voicemail: transcribed in English, classified on a German translation, both stored."""
    import subprocess

    from app.tests.conftest import wait_job

    wav = tmp_path / "en.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=2",
                    "-ar", "16000", "-ac", "1", str(wav)], check=True)
    eng = offlinic.engine
    orig_td, orig_de = eng.transcribe_detail, eng.to_german
    eng.transcribe_detail = lambda p: {"text": "My wife has severe chest pain, please call back.",
                                       "sprache": "en", "sprache_p": 0.99}
    eng.to_german = lambda text, source: "Meine Frau hat starke Schmerzen, bitte zurückrufen."  # weak translation
    try:
        r = client.post("/api/voicemail", files={"datei": ("en.wav", wav.read_bytes(), "audio/wav")})
        j = wait_job(client, r.json()["job_id"])
    finally:
        eng.transcribe_detail, eng.to_german = orig_td, orig_de
    d = client.get(f"/api/nachricht/{j['nachricht_id']}").json()
    assert d["sprache"] == "en" and d["text_original"].startswith("My wife")
    assert d["text"].startswith("Meine Frau")
    # the German translation lost "Brust", but the English red flag on the original still raises it
    assert d["final_prioritaet"] == "notfall" and "Brustschmerzen" in d["sicherheitsnetz"]["treffer"]


def test_guess_question_language():
    from app.textlang import guess_language

    assert guess_language("Write a short call-back note.") == "en"
    assert guess_language("Which medications are mentioned?") == "en"
    assert guess_language("Was möchte die Person genau?") == "de"
    assert guess_language("Kişi tam olarak ne istiyor?") == "tr"
    assert guess_language("ما هو الدواء المذكور؟") == "ar"
    assert guess_language("?") is None


def test_chat_prompt_states_answer_language(offlinic, monkeypatch):
    """The answer language is fixed in the prompt (system + end of user turn) for every path."""
    eng = offlinic.engine
    seen = []

    class FakeSlot:
        llm = object()

        def complete(self, prompt, **kw):
            seen.append(prompt)
            return "ok"

    monkeypatch.setattr(eng, "_chat", FakeSlot())
    mail = {"kanal": "mail", "absender": "x", "betreff": "Rezept", "text": "Ich brauche ein Rezept."}
    eng.chat(mail, "Write a short call-back note.")            # no sprache: guessed from the question
    eng.chat(mail, "Write a short call-back note.", "tr")      # explicit UI language wins
    eng.chat(mail, "Kişi ne istiyor?")
    assert "(Answer in English.)" in seen[0] and "Always answer in English" in seen[0]
    assert "(Answer in Turkish.)" in seen[1]
    assert "(Answer in Turkish.)" in seen[2]
