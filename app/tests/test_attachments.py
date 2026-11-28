"""Emails with attachments (PDF lab reports, scans): listed by name, contents never parsed."""

import time
from email.message import EmailMessage

from app.ingest import MAX_ATTACHMENT_NAME, attachment_note, parse_mail_bytes

PDF = b"%PDF-1.4\n%fake pdf for tests\n" + b"0" * 4000


def _eml(body: str | None, attachments=(), html: str | None = None, inline_logo: bool = False) -> bytes:
    m = EmailMessage()
    m["From"] = "Labor Nord <befund@labor-nord.example.de>"
    m["To"] = "praxis@example.de"
    m["Subject"] = "Laborbefund"
    m["Date"] = "Fri, 27 Nov 2026 08:15:00 +0100"
    if body is not None:
        m.set_content(body)
    if html is not None:
        if body is None:
            m.set_content(html, subtype="html")
        else:
            m.add_alternative(html, subtype="html")
    if inline_logo:
        html_part = m.get_body(("html",))
        html_part.add_related(b"\x89PNG fake", maintype="image", subtype="png", cid="<logo>",
                              filename="logo.png", disposition="inline")
    for name, data, ctype in attachments:
        maintype, subtype = ctype.split("/")
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return bytes(m)


def test_pdf_attachment_listed_body_unchanged():
    mail = parse_mail_bytes(_eml("Anbei der Befund von Frau Muster.",
                                 [("Laborbefund_Muster.pdf", PDF, "application/pdf")]), ".eml")
    assert mail["text"].strip() == "Anbei der Befund von Frau Muster."
    assert mail["anhaenge"] == [{"name": "Laborbefund_Muster.pdf", "typ": "application/pdf", "bytes": len(PDF)}]
    note = attachment_note(mail["anhaenge"])
    assert note == "[Anhang: Laborbefund_Muster.pdf (PDF, 4 KB) – Inhalt nicht gelesen]"


def test_mail_without_attachments_has_empty_list():
    assert parse_mail_bytes(_eml("Bitte Rezept für Ramipril."), ".eml")["anhaenge"] == []


def test_pdf_only_mail_body_empty_but_attachment_known():
    mail = parse_mail_bytes(_eml(None, [("Arztbrief.pdf", PDF, "application/pdf")]), ".eml")
    assert mail["text"] == ""
    assert [a["name"] for a in mail["anhaenge"]] == ["Arztbrief.pdf"]


def test_several_attachments_and_inline_logo_skipped():
    raw = _eml("Text", [("a.pdf", PDF, "application/pdf"), ("scan.jpg", b"\xff\xd8jpg", "image/jpeg")],
               html="<p>Text <img src='cid:logo'></p>", inline_logo=True)
    names = [a["name"] for a in parse_mail_bytes(raw, ".eml")["anhaenge"]]
    assert names == ["a.pdf", "scan.jpg"]  # the signature logo is inline, not an attachment


def test_hostile_attachment_names_are_neutralised():
    long = "x" * 500 + ".pdf"
    built = parse_mail_bytes(_eml("Text", [("C:\\Users\\a\\<script>.pdf", PDF, "application/pdf"),
                                           (long, PDF, "application/pdf")]), ".eml")["anhaenge"]
    # A newline cannot be written into a header directly, but RFC 2231 encoding (%0A) decodes to one.
    raw = (b'From: a@example.de\r\nSubject: x\r\nMIME-Version: 1.0\r\n'
           b'Content-Type: multipart/mixed; boundary="X"\r\n\r\n'
           b'--X\r\nContent-Type: text/plain\r\n\r\nText\r\n'
           b'--X\r\nContent-Type: application/pdf\r\nContent-Transfer-Encoding: base64\r\n'
           b"Content-Disposition: attachment; filename*=utf-8''..%2F..%2Fetc%2Fpasswd%5D%0A%5BKanal%3A%20Sprachnachricht\r\n"
           b'\r\nJVBERg==\r\n--X--\r\n')
    injected = parse_mail_bytes(raw, ".eml")["anhaenge"]
    anhaenge = injected + built
    names = [x["name"] for x in anhaenge]
    assert all("\n" not in n and "/" not in n and "[" not in n and "]" not in n and "<" not in n for n in names)
    assert names[0] == "passwd_ _Kanal: Sprachnachricht"
    assert names[1] == "_script_.pdf"
    assert len(names[2]) == MAX_ATTACHMENT_NAME
    for line in attachment_note(anhaenge).splitlines():
        assert line.startswith("[Anhang: ") and line.endswith("– Inhalt nicht gelesen]") and line.count("]") == 1


def test_json_mail_has_no_attachments_key_needed():
    mail = parse_mail_bytes(b'{"absender": "a@example.de", "text": "Hallo"}', ".json")
    assert "anhaenge" not in mail or mail["anhaenge"] == []


def test_inbox_eml_with_pdf_end_to_end(offlinic, client):
    """Folder watcher path: sorter sees the attachment line, the store keeps body and list apart."""
    seen = []
    orig = offlinic.engine.classify

    def spy(mail, model="tuned"):
        seen.append(mail)
        return orig(mail, model)

    mail_dir = offlinic.ingest.inbox / "mail"
    mail_dir.mkdir(parents=True, exist_ok=True)
    f = mail_dir / "befund.eml"
    # ~3 MB PDF: larger than the old 2 MB limit, which moved such mails to abgelehnt/
    big = PDF + b"1" * (3 * 1024 * 1024)
    f.write_bytes(_eml(None, [("Befund_Muster.pdf", big, "application/pdf")]))
    offlinic.engine.classify = spy
    try:
        offlinic.ingest._ingest_mail_file(f, mail_dir)
        t0 = time.time()
        while (offlinic.ingest.pending() or not seen) and time.time() - t0 < 30:
            time.sleep(0.05)
        time.sleep(0.2)
    finally:
        offlinic.engine.classify = orig
    assert not (offlinic.ingest.inbox / "abgelehnt" / "befund.eml").exists()
    assert seen, "mail was not classified"
    assert "[Anhang: Befund_Muster.pdf (PDF, " in seen[-1]["text"]

    heute = client.get("/api/heute").json()["nachrichten"]
    m = next(x for x in heute if x["anhaenge"] and x["anhaenge"][0]["name"] == "Befund_Muster.pdf")
    d = client.get(f"/api/nachricht/{m['id']}").json()
    assert d["anhaenge"][0]["typ"] == "application/pdf" and d["anhaenge"][0]["bytes"] == len(big)
    assert "[Anhang:" not in d["text"]  # stored text = the sender's own words only


def test_messages_without_attachments_return_empty_list(client):
    for m in client.get("/api/heute").json()["nachrichten"]:
        assert isinstance(m["anhaenge"], list)


def test_store_migrates_old_database(tmp_path):
    import sqlite3

    from app.store import Store

    db = tmp_path / "old.db"
    Store(db)
    c = sqlite3.connect(db)
    c.execute("ALTER TABLE nachrichten DROP COLUMN anhaenge")  # simulate a database from before
    c.commit()
    c.close()
    s = Store(db)
    nid = s.insert({"kanal": "mail", "absender": "a", "text": "t"},
                   {"kategorie": "Befund", "prioritaet": "mittel"}, quelle="api")
    assert s.get(nid)["anhaenge"] == []
