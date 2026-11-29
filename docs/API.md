# Offlinic local API (v1)

The UI (`app/ui/`, served from the same origin) talks to the Python backend over JSON on
`http://127.0.0.1:<port>/`. The port is chosen at startup; the UI uses **relative URLs** (`/api/...`)
so it never needs to know it. Nothing listens on any other interface.

Run the backend without models for UI work:

```bash
.venv/bin/python -m app.main --mock            # native window, keyword mock instead of models
.venv/bin/python -m app.main --headless --mock --port 8765   # API only, open http://127.0.0.1:8765/
```

## Rules for the UI (security contract)

1. **Login first.** On load call `GET /api/status`. If `pin_gesetzt` is false show "PIN festlegen"
   (`POST /api/pin`), else show "PIN eingeben" (`POST /api/login`). Both return `{"token": "..."}`,
   except `/api/login` with 2FA on: then it returns a `ticket` and the UI asks for the code (below).
   Right after `POST /api/pin` succeeded, offer the 2FA setup (onboarding, see "Two-factor settings").
2. **Send the token on every other call** as header `X-Offlinic-Token: <token>`. Keep it in a JS
   variable only (not localStorage). A `401` means: show the PIN screen again.
3. **Never use `innerHTML` with message data.** Sender, subject, text, summary, transcript, search
   snippets, chat answers and **attachment names and PDF texts** are untrusted. Use `textContent` / `createElement`. Search snippets mark
   hits with `«` and `»` as plain characters: split on them and wrap in `<mark>` via `createElement`.
4. **Only local assets.** No CDN, no web fonts, no external images. The CSP blocks them anyway:
   `default-src 'self'; script-src 'self'` (no inline `<script>`; put JS in files),
   inline `style` attributes are allowed.
5. **Emergency is never colour-only:** show the alert icon + the text "NOTFALL" + `grund`.
6. Errors always come as `{"fehler": "<German message>"}` with a 4xx/5xx status. Show the message.

```js
let TOKEN = null;
async function api(path, opts = {}) {
  const r = await fetch(path, {...opts, headers: {...(opts.headers || {}), "X-Offlinic-Token": TOKEN,
                                ...(opts.json ? {"Content-Type": "application/json"} : {})},
                                body: opts.json ? JSON.stringify(opts.json) : opts.body});
  const data = await r.json();
  if (r.status === 401) showPinScreen();
  if (!r.ok) throw new Error(data.fehler || r.status);
  return data;
}
```

## Shared types

**Priorität:** `notfall` > `hoch` > `mittel` > `niedrig`. Sort and colour by **`final_prioritaet`**
(model output after the safety net). `prioritaet` is the raw model output.

**Kategorie:** `Termin | Rezept | Befund | Überweisung | Kasse | KV | Praxisorga | Pharma | Spam | unklar`
(`unklar` = model output unusable; show it neutrally, never crash).

**NachrichtKurz** (list item):

```json
{
  "id": 17,
  "kanal": "voicemail",                 // "mail" | "voicemail"
  "absender": "+49 171 2345678",
  "betreff": null,                      // null for voicemails
  "eingang": "2026-11-29T08:14:03",     // local time, ISO 8601
  "kategorie": "Termin",
  "prioritaet": "hoch",                 // raw model output
  "final_prioritaet": "notfall",        // after safety net -> use this
  "aktion": "Sofort zurückrufen",       // short instruction or null
  "frist": "2026-11-29",                // ISO date or null
  "zusammenfassung": "Frau Becker meldet Brustdruck bei ihrem Mann seit 30 Minuten.",
  "sicherheitsnetz": {"treffer": ["Brustschmerzen"], "hochgestuft": true},
  "grund": "Sicherheitsnetz: Brustschmerzen",   // short reason for red/orange, else null
  "modell": "tuned",
  "status": "offen",                    // "offen" | "erledigt"
  "erledigt_am": null,
  "audio": true,                        // voicemail audio available
  "sprache": "de",                      // spoken language of a voicemail (whisper detection); "de" for emails
  "anhaenge": [                         // .eml attachments from the inbox folder, [] otherwise. The sorter
    {"name": "Laborbefund.pdf",         // model reads, after the body: "[Anhang: Laborbefund.pdf
     "typ": "application/pdf",          // (PDF, 240 KB, 2 Seiten) – Inhalt:]" + PDF text + "[Ende Anhang]"
                                        // (other files: "… – Inhalt nicht gelesen]"); "text" stays the
                                        // sender's own words. The safety net scans subject +
                                        // "text" only, never attachment text.
     "bytes": 245760,
     // PDFs only (images, Word, zip: the three keys above only):
     "hat_text": true,                  // a text layer was read (false: scan or unreadable)
     "seiten": 2, "gekuerzt": false,    // gekuerzt: more than 30 pages / 20,000 chars, rest not read
     "sprache": "de"}                   // guessed language of the PDF ("?" = unknown)
  ]                                     // the texts themselves: only in GET /api/nachricht/{id}
}
```

`grund` values: `"Sicherheitsnetz: <treffer>"` (rule backstop raised it), `"KI: möglicher Notfall (...)"`,
`"KI: heute bearbeiten"`, or `null`. When `sicherheitsnetz.hochgestuft` is true the UI should say
"Vom Sicherheitsnetz hochgestuft" — the model alone did not flag it.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/status` | – | app state, models, PIN set? |
| POST | `/api/pin` | – | set the PIN once (first start) |
| POST | `/api/login` | – | PIN → token |
| POST | `/api/logout` | ✓ | drop token |
| GET | `/api/heute` | ✓ | inbox for today, emergencies first |
| GET | `/api/suche?q=` | ✓ | full-text search |
| GET | `/api/nachricht/{id}` | ✓ | one message, full text |
| GET | `/api/nachricht/{id}/audio` | ✓ | original voicemail audio |
| POST | `/api/nachricht/{id}/erledigt` | ✓ | mark done |
| POST | `/api/nachricht/{id}/anrufen` | ✓ | call back a number found in the message |
| POST | `/api/nachricht/{id}/offen` | ✓ | undo done |
| POST | `/api/classify?model=base\|tuned` | ✓ | classify (live base↔tuned toggle) |
| POST | `/api/voicemail` | ✓ | upload audio (MediaRecorder) → job |
| POST | `/api/mail` | ✓ | add an email → job |
| GET | `/api/job/{job_id}` | ✓ | job progress |
| POST | `/api/chat` | ✓ | ask the local LLM about one message |
| POST | `/api/translate` | ✓ | translate one message with the local LLM |
| GET | `/api/cockpit` | ✓ | chDB analytics |

### GET /api/status

```json
{
  "app": "Offlinic", "api_version": "1", "pin_gesetzt": true, "pin_reset": true, "offline": true,
  "datum": "2026-11-29", "warteschlange": 0,
  "modelle": {
    "tuned":   {"datei": "sorter-tuned.gguf", "geladen": true, "backend": "llama.cpp",
                "fehler": null, "ladezeit_s": 1.2, "ist_basismodell": false},
    "base":    {"datei": "sorter-base.gguf", "geladen": true, "backend": "llama.cpp", "fehler": null, "ladezeit_s": 1.1},
    "chat":    {"datei": "chat-4b.gguf", "geladen": true, "backend": "llama.cpp", "fehler": null, "ladezeit_s": 2.3},
    "whisper": {"datei": "ggml-small.bin", "geladen": true, "backend": "whisper.cpp", "fehler": null},
    "mock_aktiv": false,
    "bereit": true
  }
}
```

`bereit: false` while models load (show a spinner, poll every second). `mock_aktiv: true` → show a
small "Demo-Modus (ohne KI-Modell)" badge. `tuned.ist_basismodell: true` → the fine-tuned GGUF is
not installed yet and "tuned" currently uses base weights.

### POST /api/pin · POST /api/login

Request `{"pin": "4711"}` (4–8 digits). Response `{"token": "..."}`.
`POST /api/pin` additionally requires `"enroll": "<code>"`, the one-time first-run code the launcher
passes to the native window in the URL fragment (`#enroll=<code>`; headless: `OFFLINIC_ENROLL_CODE=` on stdout).
Errors: `403` enrollment code missing/wrong · `401` PIN falsch · `409` PIN already set / not set yet · `429` locked after 5 wrong PINs (30 s, doubling per round, max 1 h; wrong 2FA codes count too).

**With two-factor login on**, a correct PIN returns no token but
`{"zweiter_faktor": "totp", "ticket": "...", "gueltig_s": 120, "wiederherstellung": true}`
(`wiederherstellung`: unused recovery codes exist). Then (public endpoints, ticket instead of token):

| Endpoint | Body | Response |
|---|---|---|
| `POST /api/login/2fa` | `{"ticket", "code"}` (authenticator code) | `{"token", "wiederherstellungscodes_uebrig", "wiederherstellungscodes_knapp"}` |
| `POST /api/login/2fa/wiederherstellung` | `{"ticket", "code"}` (one-time recovery code, e.g. `abcde-fghjk`) | same as above; the code is used up |

`wiederherstellungscodes_knapp` is true at 2 or fewer unused recovery codes: the UI then shows a
warning right after login ("Only {n} recovery codes left …", or "No recovery codes left" at 0) and
highlights the count in 🛡. `GET /api/2fa` returns the same two fields.

Errors: `401` code wrong / ticket expired (message contains "PIN erneut": start over) · `429` lockout
(shared with wrong PINs). Everything is checked locally: no endpoint opens a connection.

### POST /api/pin/reset (forgot PIN, public)

Request `{"pin": "13579"}` (the NEW PIN, 4–8 digits). The server asks macOS to confirm the Mac's
owner: Apple's own dialog for **Touch ID or the Mac login password** (LocalAuthentication, via the
helper `.venv/bin/offlinic-deviceauth`, built by `scripts/make_app.sh`). Offline; no secret passes
through Offlinic. The call returns when the user has answered (max. 2 min).
Response `{"ok": true, "zweiter_faktor": false}`: **no token**, every session has ended, the lockout
is cleared; log in with the new PIN (plus the authenticator code if `zweiter_faktor` is true: a
reset never skips 2FA). Show the "Forgot PIN?" link only if `GET /api/status` says `"pin_reset": true`.
Errors: `400` invalid PIN (macOS is not asked) · `401` not confirmed, PIN unchanged · `409` no PIN yet
(first run uses the enrollment code) or a dialog is already open · `503` no helper / not macOS.

### Two-factor settings (token required)

`GET /api/2fa` → `{"aktiv", "offline_code": "totp", "app_eintrag", "wiederherstellungscodes_uebrig"}` ·
`POST /api/2fa/einrichten {"pin", "neu"?}` → `{"secret", "otpauth", "qr_svg", "app_eintrag", "eintrag_vorhanden", "alter_app_eintrag"}` (show `qr_svg` only as an
`<img>` data URL; `secret`, `otpauth` and the QR *are* the TOTP secret: render them only after the
user clicked "QR-Code anzeigen", never log them, and remove them from the DOM (not just hide them)
whenever the dialog closes: button, Escape or after `aktivieren` (`tfaClearSecret` on the dialog's
`close` event in `app/ui/app.js`), so the dialog can be shown in a demo without exposing them; recording rules in
[docs/VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) "Do not") · `POST /api/2fa/aktivieren {"code"}` → info +
`"wiederherstellungscodes": [10 codes]` (shown once; removed from the DOM like the QR when the dialog
closes) · `POST /api/2fa/wiederherstellungscodes {"pin", "code"}` → new set, old set void ·
`POST /api/2fa/deaktivieren {"pin", "code"}`.

**Old entries in the authenticator app.** Apps add a new entry per scan and never replace one with the
same name, and Offlinic (offline) cannot reach the phone to delete one. So no new entry is made unless
needed: `deaktivieren` keeps the secret (Keychain), entry name and last time step and returns
`app_eintrag_behalten`; `GET /api/2fa` then shows it as `behaltener_app_eintrag`. `einrichten` reuses that
secret (`eintrag_vorhanden: true`: the existing entry keeps working, nothing to scan; an already used code
is not accepted again). `einrichten {"pin", "neu": true}` makes a new secret instead (secret possibly seen
by someone); `alter_app_eintrag` then names the entry that stops working, which the UI asks the user to
delete in the app. Each new secret gets its own account name with the setup time (`app_eintrag`, e.g.
`Offlinic – Praxis (29.11.2026 14.05)`), and a second "QR-Code anzeigen" before activation returns the
same pending secret.

**Onboarding (first start).** There is no separate endpoint: the token returned by `POST /api/pin`
(first PIN, protected by the one-time enrollment code) is a normal session token, so the UI uses the
endpoints above right away. Order used by `app/ui/app.js` (`openTfa(true)`):

1. `POST /api/2fa/einrichten {"pin"}` → show the QR → `POST /api/2fa/aktivieren {"code"}`.
2. Show the returned `wiederherstellungscodes` once (print / write down) → "Habe ich gesichert" closes the dialog.

The user may skip it ("Später"); nothing is stored then, and 2FA stays off until set up via 🛡.

**Data leaving the Mac.** None. No endpoint, 2FA included, opens an outbound connection
(`scripts/offline_check.sh`).
`401` from `/api/2fa/*` means a wrong PIN or code here, not an expired session: show the message, do
not return to the PIN screen.

The eval scripts (`eval/run_eval.py`, `eval/run_eval_audio.py`) do not use this API: they load the
models directly, so login and 2FA never apply to them and do not affect the eval numbers
([docs/EVAL.md](EVAL.md#limitations)).

### Apple Mail accounts (token required)

Which Apple Mail accounts feed `inbox/mail/` (see README, "Connect a mailbox"). Offlinic asks Mail
on this Mac via Apple Events; it never starts Mail and never connects to a mail server.

`GET /api/mailkonten` →
```json
{"konten": [{"id": "151EF31E-…", "name": "Praxis", "adressen": ["praxis@example.de"], "verbunden": true}],
 "verbunden": ["151EF31E-…"], "fehler": null, "regel_skript": true}
```
`fehler` is set (and `konten` empty) when Mail is closed or Automation access is denied; the saved
selection in `verbunden` is still returned. `regel_skript`: the Mail rule script is installed.

`POST /api/mailkonten` `{"ids": ["151EF31E-…"]}` → `{"verbunden": [...]}`. Replaces the selection
(max 50 Mail account ids, UUID format, else 400). An empty list disconnects all accounts.

`POST /api/mailkonten/regel` (no body) → `{"regel_skript": true}`. Installs the Mail rule's action
script (runs `scripts/install_apple_mail_rule.sh` for this install's `inbox/` and `var/`; nothing
from the request reaches the command), so nobody needs Terminal. The rule itself is still added once
in Mail → Settings → Rules. 503 when not on macOS or the install fails.

`POST /api/mailkonten/import` (no body) → `{"importiert": 31, "bereits": 0, "zu_gross": 0, "konten": 1, "gekappt": false}`.
Saves the inbox mail of the ticked accounts from the last 30 days into `inbox/mail/` (Mail rules
only see new mail). Max 500 per call (`gekappt: true`: call again); Message-IDs in
`var/mail_imported.txt` are skipped; mails over 25 MB are counted in `zu_gross`. 503 when Mail is
closed.

### GET /api/heute[?alle=true]

All open messages (any day) plus messages done today. Sorted: open first, then `notfall` → `niedrig`,
then newest first. `alle=true` returns everything (max 500).
Open `notfall` messages also carry `nummern` (same shape as in the detail), so the emergency banner
can call back without opening the message.

```json
{
  "datum": "2026-11-29",
  "zaehler": {"notfall": 1, "hoch": 3, "mittel": 12, "niedrig": 5, "offen": 21, "erledigt_heute": 4},
  "nachrichten": [ NachrichtKurz, ... ],
  "warteschlange": 0          // messages still being transcribed/classified
}
```

Poll every 2 s (cheap) to make new voicemails appear.

### GET /api/suche?q=<text>&limit=50

Words are AND-ed prefix terms, umlaut/accents insensitive (`ruckruf` finds `Rückruf`).

```json
{"q": "ramipril", "treffer": [ {NachrichtKurz..., "ausschnitt": "… Rezept für «Ramipril» 5 mg …"} ]}
```

### GET /api/nachricht/{id}

NachrichtKurz plus:

```json
{
  "text": "full email body or voicemail transcript (German)",
  "text_original": null,           // voicemail in another language: the caller's own words; "text" is then
                                   // the local German translation the model classified. Show both
                                   // ("Original (EN)" / "Deutsch, maschinell übersetzt").
  "quelle": "upload",              // upload | ordner | demo | api
  "audio_url": "/api/nachricht/17/audio",   // null for emails; fetch with the token header, play via blob URL
  "nummern": [{"anzeige": "0176 5512 3390", "wahl": "+4917655123390"}],  // call-back numbers: caller/sender first, then the text; max 3
  "audio_dauer_s": 18.4,
  "backend": "llama.cpp", "parse_status": "valid",   // valid | repaired | fallback
  "latenz_ms": 412.0, "transkript_ms": 2310.5,
  "erstellt_am": "2026-11-29T08:14:06",
  "anhaenge": [                    // as in NachrichtKurz, but PDFs carry their texts instead of "hat_text":
    {"name": "Laborbefund.pdf", "typ": "application/pdf", "bytes": 245760, "seiten": 2, "gekuerzt": false,
     "sprache": "de",
     "text": "Laborbefund für …",       // text layer, read locally in a time-limited child process
                                        // (pypdf; max 30 pages / 20,000 chars). "" = scan or unreadable
     "text_en": "Lab report for …",     // English version, made at ingest by the local chat model;
     "text_en_gekuerzt": false,         // absent if the PDF is English already or no chat model loaded
     "text_de": "…"}                    // German version of the part the sorter reads (non-German PDFs
  ]                                     // only; absent without the chat model)
}
```

`404` if the id does not exist.

**Attachment texts are untrusted** like the body (rule 3): render `text`, `text_en` and translated
texts with `textContent` only. Show `text` by default, offer `text_en` as "English" when present,
and say "kein lesbarer Text (Scan?)" when `text` is `""`. A PDF without `text` key is not a PDF
(listed by name only).

### POST /api/nachricht/{id}/erledigt · /offen

No body. Response `{"id": 17, "status": "erledigt", "erledigt_am": "2026-11-29T08:20:11"}`.

### POST /api/nachricht/{id}/anrufen

Body `{"nummer": "+4917655123390"}` (a `wahl` from `nummern`; omitted = the first one). The server
dials only numbers it found in this stored message, via macOS `open tel:…` (the iPhone paired with
the Mac, or FaceTime). Response `{"id": 17, "nummer": "+4917655123390", "gestartet": true}`.
`400` number not part of this message · `404` no number in the message · `503` call could not be
started (not a Mac, no paired iPhone). The audit log records the message id, not the number.

### POST /api/classify?model=tuned|base

The live toggle. Either re-classify a stored message (nothing is saved):

```json
{"id": 17}
```

or classify new text (`speichern: true` stores it in the inbox; tuned only):

```json
{"nachricht": {"kanal": "mail", "absender": "a@b.de", "betreff": "...", "text": "...",
               "eingang": "2026-11-29T08:00:00"}, "speichern": false}
```

Response:

```json
{
  "id": 17,
  "kategorie": "Termin", "prioritaet": "niedrig", "aktion": "Termin vergeben",
  "frist": null, "zusammenfassung": "...",
  "final_prioritaet": "notfall",
  "sicherheitsnetz": {"treffer": ["Brustschmerzen"], "hochgestuft": true},
  "modell": "base", "backend": "llama.cpp", "parse_status": "repaired",
  "latenz_ms": 398.2,
  "roh": "raw model text"          // show in a <pre> via textContent ("Rohausgabe")
}
```

For the toggle show the **model's own** `prioritaet` / `kategorie` side by side for base and tuned
(that is the comparison); show `final_prioritaet` only as the safety-net line.

With `{"id": …}` the model gets the same input as in the inbox: body plus the attachment block (PDF
text), and the safety net scans subject + body only. New text via `nachricht` has no attachments.

### POST /api/voicemail (multipart/form-data)

Fields: `datei` (audio file), `absender` (optional caller, default "Anrufbeantworter").
Accepted: wav, mp3, m4a/mp4, aac, ogg/opus, webm (MediaRecorder default), flac, caf, aiff — checked
by magic bytes, not by name. Max 25 MB, max 5 min audio.

```js
const fd = new FormData(); fd.append("datei", blob, "aufnahme.webm"); fd.append("absender", "+49 ...");
await fetch("/api/voicemail", {method: "POST", body: fd, headers: {"X-Offlinic-Token": TOKEN}});
```

Response `202`:

```json
{"job_id": "a1b2c3d4e5f6", "art": "voicemail", "status": "wartend",
 "nachricht_id": null, "transkript": null, "fehler": null}
```

Errors: `415` not audio / wrong type · `413` too large.

### POST /api/mail

Body = the `nachricht` object above. Response `202`, same job shape (`art: "mail"`). No attachments
through the API: emails with PDFs come in as `.eml` files via `inbox/mail/` (or the `--demo` replay).

### GET /api/job/{job_id}

Same shape. `status`: `wartend` → `transkribiert` (voicemail; `transkript` filled) → `fertig`
(`nachricht_id` set) or `fehler` (`fehler` set).

### POST /api/chat

Request `{"id": 17, "frage": "Was genau möchte die Patientin?", "sprache": "en"}` (max 500 chars).
`sprache` (optional, same codes as `/api/translate`): the answer language. **Send the UI language**
so answers match the interface. Without it, the server guesses the language of the question
(offline, `app/textlang.py`) and falls back to German. The language is stated twice in the prompt, so
instructions like "write a call-back note" do not drift into the patient's language.

```json
{"id": 17, "frage": "...", "antwort": "Sie bittet um ...", "latenz_ms": 1830.4, "modell": "chat-4b.gguf"}
```

### POST /api/translate

Request `{"id": 17, "sprache": "en"}`. `sprache` ∈ `en de tr ar uk ru pl fr es it fa`
(same list as `TARGETS` in `app/ui/i18n.js`). Runs on the local chat model, offline; results are
cached per message and language until the app restarts. `de` returns the original mail unchanged.

```json
{"id": 17, "sprache": "en", "betreff": "My father", "text": "Hello, I am currently with my father …",
 "gekuerzt": false,
 "anhaenge": [{"index": 0, "name": "Laborbefund.pdf", "text": "Lab report for …", "gekuerzt": false,
               "backend": "ingest"}],
 "latenz_ms": 2480.3, "modell": "chat-4b.gguf", "cache": false}
```

`gekuerzt: true` = body longer than 6,000 characters; only the first 6,000 were translated.

`anhaenge`: the read PDF attachments, translated with the message, one entry per attachment that has
text: `{"index": 0, "name": "Laborbefund.pdf", "text": "…", "gekuerzt": false, "backend": "llama.cpp"}`
(`index` = position in the message's `anhaenge`). Translated from the stored English version when
there is one; `backend: "original"` = the PDF is already in that language, `"ingest"` = the stored
English version itself. Also done for `de`, since a PDF can be in another language than the mail.
`modell` names the chat model if it translated the mail or any attachment. Attachments add time:
each PDF is translated in chunks (at most 6,000 characters), so the first call on a mail with long
PDFs can take noticeably longer than the mail alone; repeated calls come from the cache.
Errors: `400` unsupported language · `404` unknown id · `422` malformed `sprache`.

**Label it as machine translation** ("Maschinelle Übersetzung, nur zur Orientierung"). Measured on
demo mails: English is good; Turkish and Arabic are understandable but contain errors. The original
German text stays the reference. Embedded instructions in the message are translated, not followed.

### GET /api/cockpit

All numbers come from chDB (embedded ClickHouse). Includes 14 days of seeded synthetic history.

```json
{
  "pro_tag_kategorie": [{"tag": "2026-11-16", "kategorie": "Rezept", "anzahl": 11}, ...],
  "notfaelle_heute": 1,
  "mittlere_zeit_bis_erledigt_min": 212.4,
  "zeit_bis_erledigt": [{"prioritaet": "notfall", "mittel_min": 5.2, "median_min": 4.9, "n": 17}, ...],
  "latenz": [{"modell": "tuned", "kanal": "mail", "p50_ms": 380, "p95_ms": 520, "n": 42}, ...],
  "kanaele": [{"kanal": "mail", "anzahl": 390}, {"kanal": "voicemail", "anzahl": 210}],
  "pro_stunde": [{"stunde": 8, "anzahl": 95, "notfaelle": 3}, ...],
  "laeufe": [{"name": "eval_tuned_v1", "zeilen": 120}, {"name": "bench_m2pro", "zeilen": 30}],
  "abfragen": {"pro_tag_kategorie": "SELECT toDate(ts) AS tag, ...", ...},
  "quelle": "chDB (ClickHouse embedded, offline)"
}
```

Note: ClickHouse returns 64-bit counts as **strings** in JSON (`"anzahl": 11`) — use `Number()`.
`latenz` is empty until real (non-mock) classifications happened. `abfragen` holds the exact SQL;
showing one in the cockpit ("Abfrage anzeigen") is a nice touch for the ClickHouse judges.
