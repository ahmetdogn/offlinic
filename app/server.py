"""Local JSON API for the Offlinic UI. Bound to 127.0.0.1 only. Contract: docs/API.md."""

from __future__ import annotations

import datetime as dt
import logging
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from starlette.concurrency import run_in_threadpool

from app import config, deviceauth, mailaccounts, phone
from app.engine import audio_duration_s, audio_too_long
from app.ingest import IngestBusy
from app.security import (
    PIN_RE,
    SECURITY_HEADERS,
    TOKEN_HEADER,
    Auth,
    host_ok,
    origin_ok,
    sniff_audio,
    validate_upload_name,
)

log = logging.getLogger("offlinic.server")

API_VERSION = "1"
PUBLIC_API = {"/api/status", "/api/login", "/api/pin", "/api/pin/reset", "/api/login/2fa",
              "/api/login/2fa/wiederherstellung"}


class AnrufIn(BaseModel):
    nummer: Optional[str] = Field(default=None, max_length=20)


class MailIn(BaseModel):
    kanal: Literal["mail", "voicemail"] = "mail"
    absender: str = Field("unbekannt", max_length=200)
    betreff: Optional[str] = Field(None, max_length=300)
    text: str = Field(..., max_length=50_000)
    eingang: Optional[str] = Field(None, max_length=25)


class ClassifyIn(BaseModel):
    """Either an existing message id (re-classify for the base/tuned toggle) or a new message."""
    id: Optional[int] = None
    nachricht: Optional[MailIn] = None
    speichern: bool = False  # True: store the new message in the inbox (tuned only)


class ChatIn(BaseModel):
    id: int
    frage: str = Field(..., min_length=1, max_length=500)
    sprache: Optional[str] = Field(None, pattern=r"^[a-z]{2}$")  # answer language (UI language)


class TranslateIn(BaseModel):
    id: int
    sprache: str = Field(..., pattern=r"^[a-z]{2}$")


class PinIn(BaseModel):
    pin: str = Field(..., min_length=4, max_length=8)


class SetupIn(PinIn):
    neu: bool = False  # True: new secret (old app entry stops working) instead of reusing the kept one


class TicketIn(BaseModel):
    ticket: str = Field(..., min_length=8, max_length=64)


class TicketCodeIn(TicketIn):
    code: str = Field(..., min_length=4, max_length=12)


class CodeIn(BaseModel):
    code: str = Field(..., min_length=4, max_length=12)


class PinCodeIn(PinIn):
    code: str = Field(..., min_length=4, max_length=12)


class MailAccountsIn(BaseModel):
    ids: list[str] = Field(default_factory=list, max_length=mailaccounts.MAX_ACCOUNTS)


class PinSetIn(PinIn):
    enroll: str = Field("", max_length=128)  # first-run enrollment code (see Auth.enroll)


def _err(status: int, msg: str) -> JSONResponse:
    return JSONResponse({"fehler": msg}, status_code=status)


class _BodyTooLarge(Exception):
    pass


class _UploadBodyLimit:
    """Pure ASGI limiter that counts the bytes actually received for the upload route.

    It does not trust Content-Length (which is ignored for chunked requests or may be absent/forged)
    and aborts before multipart parsing can spool more than the limit to disk or memory.
    """

    def __init__(self, app, path: str, limit: int):
        self.app = app
        self.path = path
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") != self.path:
            await self.app(scope, receive, send)
            return

        state = {"seen": 0, "over": False}

        async def limited_receive():
            message = await receive()
            if message["type"] == "http.request":
                state["seen"] += len(message.get("body", b""))
                if state["seen"] > self.limit:
                    state["over"] = True
                    raise _BodyTooLarge()
            return message

        async def limited_send(message):
            if state["over"]:
                return  # discard anything the application emits after the limit was exceeded
            await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except BaseException:
            # Frameworks may re-wrap the exception (e.g. as HTTP 400); the overflow flag is authoritative.
            if not state["over"]:
                raise
        if state["over"]:
            body = JSONResponse({"fehler": "Datei zu groß (max. 25 MB)"}, status_code=413,
                                headers={"Connection": "close"})
            await body(scope, receive, send)


def create_app(engine, store, analytics, ingest, auth: Auth, port: int, twofa=None) -> FastAPI:
    app = FastAPI(title="Offlinic local API", version=API_VERSION, docs_url=None, redoc_url=None,
                  openapi_url=None)
    app.state.port = port
    # Innermost middleware (added first): bounds the bytes read while the multipart body is parsed.
    app.add_middleware(_UploadBodyLimit, path="/api/voicemail",
                       limit=config.MAX_UPLOAD_BYTES + 64 * 1024)

    upload_state = {"inflight": 0}

    def _uploads_bytes() -> int:
        total = 0
        try:
            for p in (config.DATA_DIR / "uploads").iterdir():
                try:
                    if p.is_file():
                        total += p.stat().st_size
                except OSError:
                    continue
        except OSError:
            pass
        return total

    # ------------------------------------------------------------------ guard middleware
    @app.middleware("http")
    async def guard(request: Request, call_next):
        p = app.state.port
        if not host_ok(request.headers.get("host"), p):
            return _err(421, "Host nicht erlaubt")
        if not origin_ok(request.headers.get("origin"), p):
            return _err(403, "Origin nicht erlaubt")
        path = request.url.path
        if path.startswith("/api/") and path not in PUBLIC_API:
            if not auth.check(request.headers.get(TOKEN_HEADER)):
                return _err(401, "Nicht angemeldet")
        reserved = False
        if path == "/api/voicemail" and request.method == "POST":
            # Early admission control: runs before the multipart body is parsed or any file is written.
            try:
                clen = int(request.headers.get("content-length", ""))
            except ValueError:
                return _err(411, "Content-Length erforderlich")
            if clen < 0 or clen > config.MAX_UPLOAD_BYTES + 64 * 1024:
                return _err(413, "Datei zu groß (max. 25 MB)")
            if ingest.pending() + upload_state["inflight"] >= config.MAX_PENDING_UPLOADS:
                return _err(429, "Zu viele ausstehende Uploads, bitte später erneut versuchen")
            if (_uploads_bytes() + (upload_state["inflight"] + 1) * config.MAX_UPLOAD_BYTES
                    > config.MAX_UPLOAD_DIR_BYTES):
                return _err(507, "Speicherkontingent für Uploads erschöpft")
            upload_state["inflight"] += 1  # no await between check and reservation
            reserved = True
        try:
            resp = await call_next(request)
        finally:
            if reserved:
                upload_state["inflight"] -= 1
        for k, v in SECURITY_HEADERS.items():
            resp.headers.setdefault(k, v)
        return resp

    @app.exception_handler(HTTPException)
    async def http_exc(_req, exc: HTTPException):
        return _err(exc.status_code, str(exc.detail))

    # ------------------------------------------------------------------ session
    @app.get("/api/status")
    def status():
        return {"app": "Offlinic", "api_version": API_VERSION, "pin_gesetzt": auth.pin_set(),
                "modelle": engine.status(), "warteschlange": ingest.pending(), "offline": True,
                "pin_reset": auth.pin_set() and deviceauth.available(),
                "datum": dt.date.today().isoformat()}

    @app.post("/api/pin")
    def set_pin(body: PinSetIn):
        try:
            token = auth.enroll(body.pin, body.enroll)
        except FileExistsError:
            raise HTTPException(409, "PIN ist bereits gesetzt")
        except PermissionError:
            raise HTTPException(403, "Einrichtung nicht autorisiert")
        except ValueError as e:
            raise HTTPException(400, str(e))
        store.audit("pin_gesetzt")
        return {"token": token}

    @app.post("/api/pin/reset")
    def reset_pin(body: PinIn):
        """Forgot PIN: set a new PIN after macOS confirmed the Mac's owner (Touch ID / Mac password).
        Offline (app/deviceauth.py). Ends every session, issues no token; 2FA stays required."""
        if not auth.pin_set():
            raise HTTPException(409, "Noch keine PIN gesetzt")
        if not PIN_RE.match(body.pin):
            raise HTTPException(400, "PIN muss 4 bis 8 Ziffern haben")
        if not deviceauth.available():
            raise HTTPException(503, "PIN-Zurücksetzen per Touch ID ist auf diesem Mac nicht verfügbar")
        try:
            ok = deviceauth.confirm("die Offlinic-PIN zurückzusetzen")
        except deviceauth.Busy:
            raise HTTPException(409, "Die Bestätigung läuft bereits")
        if not ok:
            store.audit("pin_reset", "nicht bestätigt")
            raise HTTPException(401, "Nicht bestätigt: PIN unverändert")
        auth.reset_pin(body.pin)
        store.audit("pin_reset", "per Touch ID / Mac-Passwort bestätigt")
        return {"ok": True, "zweiter_faktor": bool(twofa is not None and twofa.aktiv)}

    @app.post("/api/login")
    def login(body: PinIn):
        if not auth.pin_set():
            raise HTTPException(409, "Noch keine PIN gesetzt")
        try:
            if twofa is not None and twofa.aktiv:
                if not auth.verify_pin(body.pin):
                    store.audit("login", "falsche PIN")
                    raise HTTPException(401, "PIN falsch")
                store.audit("login", "PIN ok, zweiter Faktor ausstehend")
                return twofa.issue_ticket()  # no token yet: second factor required
            token = auth.login(body.pin)
        except PermissionError as e:
            raise HTTPException(429, str(e))
        store.audit("login", "ok" if token else "falsche PIN")
        if not token:
            raise HTTPException(401, "PIN falsch")
        return {"token": token}

    # ------------------------------------------------------------------ two-factor (app/twofa.py)
    def _2fa(fn, *args, audit: Optional[str] = None):
        if twofa is None:
            raise HTTPException(404, "2FA nicht verfügbar")
        from app.twofa import TwoFactorError

        try:
            out = fn(*args)
        except TwoFactorError as e:
            if audit:
                store.audit(audit, f"fehler {e.status}")
            raise HTTPException(e.status, str(e))
        except PermissionError as e:
            raise HTTPException(429, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))
        if audit:
            store.audit(audit, "ok")
        return out

    @app.post("/api/login/2fa")
    def login_2fa(body: TicketCodeIn):
        token = _2fa(twofa and twofa.login_totp, body.ticket, body.code, audit="login_2fa_app")
        return {"token": token, **_rec_left()}

    @app.post("/api/login/2fa/wiederherstellung")
    def login_2fa_recovery(body: TicketCodeIn):
        token = _2fa(twofa and twofa.login_recovery, body.ticket, body.code,
                     audit="login_2fa_wiederherstellungscode")
        return {"token": token, **_rec_left()}

    def _rec_left() -> dict:
        """Remaining recovery codes, so the UI can warn right after login when they run low."""
        info = twofa.info()
        return {k: info[k] for k in ("wiederherstellungscodes_uebrig", "wiederherstellungscodes_knapp")}

    @app.get("/api/2fa")
    def twofa_info():
        return _2fa(twofa and twofa.info)

    @app.post("/api/2fa/wiederherstellungscodes")
    def twofa_recovery_codes(body: PinCodeIn):
        return _2fa(twofa and twofa.recovery_regenerate, body.pin, body.code,
                    audit="2fa_wiederherstellungscodes_neu")

    @app.post("/api/2fa/einrichten")
    def twofa_begin(body: SetupIn):
        return _2fa(twofa and twofa.totp_begin, body.pin, body.neu, audit="2fa_einrichtung")

    @app.post("/api/2fa/aktivieren")
    def twofa_activate(body: CodeIn):
        return _2fa(twofa and twofa.totp_activate, body.code, audit="2fa_aktiviert")

    @app.post("/api/2fa/deaktivieren")
    def twofa_disable(body: PinCodeIn):
        return _2fa(twofa and twofa.disable, body.pin, body.code, audit="2fa_deaktiviert")

    @app.post("/api/logout")
    def logout(request: Request):
        auth.logout(request.headers.get(TOKEN_HEADER, ""))
        return {"ok": True}

    # ------------------------------------------------------------------ inbox
    @app.get("/api/heute")
    def heute(alle: bool = False):
        msgs = store.today(include_all=alle)
        for m in msgs:  # open emergencies carry their call-back numbers, so the banner can dial directly
            if m["final_prioritaet"] == "notfall" and m["status"] != "erledigt":
                m["nummern"] = _nummern(store.get(m["id"]) or m)
        return {"datum": dt.date.today().isoformat(), "zaehler": store.counts(),
                "nachrichten": msgs, "warteschlange": ingest.pending()}

    @app.get("/api/suche")
    def suche(q: str = Query("", max_length=200), limit: int = Query(50, ge=1, le=200)):
        return {"q": q, "treffer": store.search(q, limit)}

    @app.get("/api/nachricht/{msg_id}")
    def nachricht(msg_id: int):
        m = store.get(msg_id)
        if m is None:
            raise HTTPException(404, "Nachricht nicht gefunden")
        m["audio_url"] = f"/api/nachricht/{msg_id}/audio" if m.pop("audio_datei", None) else None
        m["nummern"] = _nummern(m)
        return m

    def _nummern(m: dict) -> list[dict]:
        # Caller / sender first, then numbers named in the message itself.
        return phone.extract(m.get("absender"), m.get("betreff"), m.get("text"), m.get("text_original"))

    @app.post("/api/nachricht/{msg_id}/anrufen")
    def anrufen(msg_id: int, body: AnrufIn):
        """Call back: only a number found in this stored message, dialled via macOS (iPhone/FaceTime)."""
        m = store.get(msg_id)
        if m is None:
            raise HTTPException(404, "Nachricht nicht gefunden")
        nummern = _nummern(m)
        if not nummern:
            raise HTTPException(404, "Keine Rückrufnummer in dieser Nachricht")
        wahl = body.nummer or nummern[0]["wahl"]
        if wahl not in {n["wahl"] for n in nummern}:
            raise HTTPException(400, "Nummer gehört nicht zu dieser Nachricht")
        try:
            phone.dial(wahl)
        except Exception as e:
            log.warning("call-back could not be started: %s", e)
            raise HTTPException(503, f"Anruf konnte nicht gestartet werden: {e}")
        store.audit("anruf", f"id={msg_id}")  # no number in the audit log
        return {"id": msg_id, "nummer": wahl, "gestartet": True}

    @app.get("/api/nachricht/{msg_id}/audio")
    def audio(msg_id: int):
        m = store.get(msg_id)
        if m is None or not m.get("audio_datei"):
            raise HTTPException(404, "Keine Audiodatei")
        up = (config.DATA_DIR / "uploads").resolve()
        f = (up / Path(m["audio_datei"]).name).resolve()
        if f.parent != up or not f.is_file():
            raise HTTPException(404, "Keine Audiodatei")
        return FileResponse(f)

    @app.post("/api/nachricht/{msg_id}/erledigt")
    def erledigt(msg_id: int):
        return _set_status(msg_id, "erledigt")

    @app.post("/api/nachricht/{msg_id}/offen")
    def offen(msg_id: int):
        return _set_status(msg_id, "offen")

    def _set_status(msg_id: int, st: str):
        before = store.get(msg_id)
        if before is None:
            raise HTTPException(404, "Nachricht nicht gefunden")
        m = store.set_status(msg_id, st)
        if st == "erledigt" and before["status"] != "erledigt" and analytics is not None:
            try:
                analytics.log_done(msg_id, m["final_prioritaet"], m["eingang"])
            except Exception:
                log.exception("chDB done-event failed")
        store.audit(f"status_{st}", f"id={msg_id}")
        return {"id": msg_id, "status": m["status"], "erledigt_am": m["erledigt_am"]}

    # ------------------------------------------------------------------ models
    @app.post("/api/classify")
    def classify(body: ClassifyIn, model: Literal["tuned", "base"] = "tuned"):
        if body.id is not None:
            m = store.get(body.id)
            if m is None:
                raise HTTPException(404, "Nachricht nicht gefunden")
            mail = {k: m[k] for k in ("kanal", "absender", "betreff", "text", "eingang", "anhaenge")}
        elif body.nachricht is not None:
            mail = body.nachricht.model_dump()
            # The arrival time anchors relative deadlines ("bis Freitag"): set it BEFORE classifying.
            mail["eingang"] = mail.get("eingang") or dt.datetime.now().replace(microsecond=0).isoformat()
        else:
            raise HTTPException(400, "id oder nachricht angeben")
        from app.ingest import safety_text, sorter_view

        # Same input as the inbox: the model reads attachments, the safety net only the mail itself.
        result = engine.classify(sorter_view(mail), model, safety_text=safety_text(mail))
        out = {"id": body.id, **result}
        if body.speichern and body.id is None and model == "tuned":
            out["id"] = store.insert(mail, result, quelle="api")
            if analytics is not None:
                analytics.log_classified(out["id"], mail["kanal"], result, quelle="api")
        elif analytics is not None:
            analytics.log_classified(body.id or 0, mail["kanal"], result, quelle="vergleich")
        return out

    @app.post("/api/voicemail", status_code=202)
    async def voicemail(datei: UploadFile = File(...), absender: str = Form("Anrufbeantworter")):
        try:
            validate_upload_name(datei.filename)
        except ValueError as e:
            raise HTTPException(415, str(e))
        head = await datei.read(16)
        ext = sniff_audio(head)
        if ext is None:
            raise HTTPException(415, "Keine unterstützte Audiodatei")
        dest = config.DATA_DIR / "uploads" / f"{uuid.uuid4().hex}{ext}"
        size = len(head)
        import os
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(head)
                while chunk := await datei.read(1024 * 1024):
                    size += len(chunk)
                    if size > config.MAX_UPLOAD_BYTES:
                        raise HTTPException(413, "Datei zu groß (max. 25 MB)")
                    out.write(chunk)
            # Reject overlong recordings before queueing: the decoder would otherwise truncate them.
            try:
                dauer = await run_in_threadpool(audio_duration_s, dest)
            except Exception:  # unprobeable: the decode-time limit in to_wav16k still applies
                dauer = 0.0
            if audio_too_long(dauer):
                raise HTTPException(413, "Aufnahme zu lang (max. 5 Minuten)")
        except BaseException:  # includes client disconnects and I/O errors (e.g. disk full)
            dest.unlink(missing_ok=True)
            raise
        try:
            job = ingest.submit_voicemail(dest, absender=absender[:100] or "Anrufbeantworter")
        except IngestBusy:
            dest.unlink(missing_ok=True)
            raise HTTPException(429, "Zu viele ausstehende Aufträge, bitte später erneut versuchen")
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
        store.audit("voicemail_upload", f"job={job.id} bytes={size}")
        return job.public()

    @app.post("/api/mail", status_code=202)
    def mail_in(body: MailIn):
        try:
            job = ingest.submit_mail(body.model_dump(), quelle="api")
        except IngestBusy:
            raise HTTPException(429, "Zu viele ausstehende Aufträge, bitte später erneut versuchen")
        return job.public()

    @app.get("/api/job/{job_id}")
    def job(job_id: str):
        j = ingest.job(job_id[:32])
        if j is None:
            raise HTTPException(404, "Job nicht gefunden")
        return j.public()

    @app.post("/api/chat")
    def chat(body: ChatIn):
        m = store.get(body.id)
        if m is None:
            raise HTTPException(404, "Nachricht nicht gefunden")
        import time
        t0 = time.perf_counter()
        antwort = engine.chat(m, body.frage, body.sprache)
        return {"id": body.id, "frage": body.frage, "antwort": antwort,
                "latenz_ms": round((time.perf_counter() - t0) * 1000, 1),
                "modell": engine.paths.chat.name}

    _tr_cache: dict[tuple[int, str], dict] = {}

    @app.post("/api/translate")
    def translate(body: TranslateIn):
        from app.engine import SPRACHEN

        if body.sprache not in SPRACHEN:
            raise HTTPException(400, f"Sprache nicht unterstützt: {body.sprache}")
        m = store.get(body.id)
        if m is None:
            raise HTTPException(404, "Nachricht nicht gefunden")
        key = (body.id, body.sprache)
        if key in _tr_cache:
            return {**_tr_cache[key], "cache": True}
        import time
        t0 = time.perf_counter()
        if body.sprache == "de":  # messages are German already (attachments may not be)
            res = {"betreff": m.get("betreff") or "", "text": m.get("text") or "", "gekuerzt": False,
                   "backend": "original"}
        else:
            res = engine.translate(m, body.sprache)
        # Read PDF attachments are translated with the mail, so the whole message is in one language.
        anh = engine.translate_attachments(m.get("anhaenge") or [], body.sprache)
        backends = {res["backend"], *(a["backend"] for a in anh)}
        out = {"id": body.id, "sprache": body.sprache, "betreff": res["betreff"], "text": res["text"],
               "gekuerzt": res["gekuerzt"], "anhaenge": anh,
               "latenz_ms": round((time.perf_counter() - t0) * 1000, 1),
               "modell": engine.paths.chat.name if "llama.cpp" in backends else res["backend"],
               "cache": False}
        if len(_tr_cache) > 200:
            _tr_cache.clear()
        _tr_cache[key] = out
        store.audit("translate", f"id={body.id} sprache={body.sprache}")
        return out

    # ------------------------------------------------------------------ Apple Mail accounts (app/mailaccounts.py)
    @app.get("/api/mailkonten")
    def mail_accounts():
        """Apple Mail's accounts (asked locally via Apple Events) and which ones feed Offlinic."""
        selected = mailaccounts.load_selected()
        try:
            konten, fehler = mailaccounts.list_accounts(), None
        except mailaccounts.MailUnavailable as e:
            konten, fehler = [], str(e)
        return {"konten": [{**k, "verbunden": k["id"] in selected} for k in konten],
                "verbunden": selected, "fehler": fehler,
                "regel_skript": mailaccounts.rule_script_installed()}

    @app.post("/api/mailkonten")
    def mail_accounts_save(body: MailAccountsIn):
        try:
            ids = mailaccounts.save_selected(body.ids)
        except ValueError as e:
            raise HTTPException(400, str(e))
        store.audit("mailkonten", f"{len(ids)} verbunden")
        return {"verbunden": ids}

    @app.post("/api/mailkonten/regel")
    def mail_rule_install():
        """Install the Mail rule's action script (scripts/install_apple_mail_rule.sh), no Terminal needed."""
        try:
            mailaccounts.install_rule_script()
        except mailaccounts.MailUnavailable as e:
            raise HTTPException(503, str(e))
        store.audit("mailregel", "Skript installiert")
        return {"regel_skript": True}

    @app.post("/api/mailkonten/import")
    def mail_accounts_import():
        """Save mail already in the ticked accounts' inboxes (last 30 days); rules only see new mail."""
        try:
            res = mailaccounts.import_existing()
        except mailaccounts.MailUnavailable as e:
            raise HTTPException(503, str(e))
        store.audit("mailkonten_import", f"{res['importiert']} importiert, {res['bereits']} bereits da")
        return res

    @app.get("/api/cockpit")
    def cockpit():
        if analytics is None:
            raise HTTPException(503, "Analytics nicht verfügbar")
        return analytics.cockpit()

    # ------------------------------------------------------------------ UI (A's app/ui/, local files only)
    index = config.UI_DIR / "index.html"

    @app.get("/", include_in_schema=False)
    def root():
        if index.exists():
            return FileResponse(index)
        return HTMLResponse("<!doctype html><meta charset=utf-8><title>Offlinic</title>"
                            "<body style='font-family:system-ui;padding:3rem'><h1>Offlinic</h1>"
                            "<p>UI (app/ui/index.html) fehlt noch. API läuft.</p>")

    if config.UI_DIR.exists():
        app.mount("/", StaticFiles(directory=config.UI_DIR, html=False), name="ui")
    return app
