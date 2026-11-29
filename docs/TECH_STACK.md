# Tech stack

Every technology Offlinic uses: what it does, where it is in the code, and whether it runs in
the app at runtime (always offline) or only during development and evaluation.

**Rule:** the app makes zero network calls at runtime. Cloud services (distil labs training,
Gemini, Gradium, Tavily) were used only while building and evaluating, and none of them is imported by
app code.

## Partner technologies

| Technology | What for | Where in the code | Runtime / dev | Why |
|---|---|---|---|---|
| **distil labs** | Fine-tunes the small triage model (Qwen3-1.7B / 0.6B student, GLM-5.3 teacher): synthetic data generation with a validator, teacher evaluation, training | `training/build_dataset.py`, `training/offlinic-v1/` (config, job description, seeds), `training/log.md` (every job id and price); `distil` CLI | **Training: dev only (cloud).** The resulting model runs **in the app, offline** | A 1.7B model fine-tuned for one narrow task with structured output is fast and private, and runs on the practice's Mac. It could not be trained in a weekend without generated data |
| **ClickHouse (chDB)** | Embedded ClickHouse for the practice cockpit analytics (volume per category, emergencies, response times), and for eval and benchmark results loaded as tables | `app/analytics.py`, `GET /api/cockpit`; `eval/results.json` is the input for the eval tables | **Runtime, offline** (in-process, no server, no port) | Columnar analytics without running a database server, on the same machine as the data |
| **Aikido** | Security scanning of the repo on every push: dependencies (SCA), code (SAST), secrets, IaC, licenses | Aikido GitHub app connected to this repo only; findings, fixes and before/after counts in `docs/security/SECURITY.md` | dev only | Medical data needs a secure build. First scan: 0 critical, 0 high, 0 medium, 2 low. Both fixed; the rescan shows 0 open issues |
| **Gemini** (Google) | (1) drafts of seed and hard-case examples, corrected by hand; (2) the cloud comparison model in the eval; (3) judge for summary quality (`--judge`, Gemini 3.8 Flash, 1–5: base 2.67 → tuned 3.60, Gemini 4.90) | `eval/run_eval.py` (`GeminiBackend`, `--judge`) | **dev / eval only**, never imported by `app/` | Shows how our offline model compares with a large cloud model on the same prompt and test set |
| **Gradium** | Text-to-speech for a realistic audio test set: the hand-written voicemail test cases spoken with different voices and emotions | `eval/run_eval_audio.py` (Python SDK `gradium`, 19 German voices, speed/temperature for panicked vs bored callers), audio in `eval/audio/` (not in git); 4 of the files are app demo voicemails `app/demo/voicemails/07–10_*gradium*` | **dev / eval only** (the app only plays the pre-generated files; no Gradium call at runtime) | Tests the real voicemail path (audio → 8 kHz phone line → Whisper → model) instead of clean text: WER 0.10, end-to-end emergency recall per model in `eval/results_audio.md` |
| **Vonage** (Verify API v2) | Two-factor login: (1) confirms the practice owner's mobile number with an SMS code (voice call fallback) before 2FA is switched on; (2) recovery: PIN + SMS code when the authenticator phone is lost | `app/vonage_verify.py` (stdlib `urllib` client: `POST /v2/verify`, `POST /v2/verify/{id}`, `DELETE`), `app/twofa.py` (flows, TOTP, tickets, lockout), `/api/2fa/*` + `/api/login/2fa/*` in `app/server.py`; UI: the same dialog opens as an **onboarding step right after the first PIN** ("Praxis-Postfach absichern", skippable with "Später") and later via 🛡 (`openTfa` in `app/ui/app.js`); credentials via `scripts/vonage_setup.sh` (Keychain). Tested with the real API on 29 Nov (SMS to a German mobile, code verified) | **Runtime, opt-in, online only on demand.** The daily second factor is an offline TOTP code; the Vonage module is lazily imported by those two flows only (checked by `scripts/offline_check.sh` and `test_vonage_module_not_loaded_by_the_app_hot_path`) | A stolen PIN alone no longer opens the inbox. Offered at first start because that is when the installer is at the Mac and it is still online after setup; security hidden in a menu is rarely switched on. SMS is the right channel for "prove this phone number" and for recovery, while the everyday login must keep working without the internet. Vonage receives, to send a code, the phone number, the brand "Offlinic", language and code length, and to check a code only its request ID and the entered code (four endpoints, all on request: [docs/API.md](API.md) "Data leaving the Mac"); never message content. GDPR: the number is personal data (not health data), so a practice that turns on SMS recovery needs a data processing agreement with Vonage (Art. 28); not concluded by us, that is the practice's step ([docs/security/SECURITY.md](security/SECURITY.md) "Known limitations") |
| **Tavily** | Evidence-based audit of the red-flag backstop: searches trusted health domains only (gesund.bund.de, gesundheitsinformation.de, 116117.de, NHS, ...) for official "call 112 now" warning signs, extracts the page text, and checks every emergency sentence against `app/safety.py` | `eval/audit_red_flags.py` (`research` calls the Tavily Python SDK `tavily-python` with `include_domains` and `include_raw_content`, and caches the results in `eval/red_flag_sources.jsonl` (git-ignored: third-party page text); `audit` runs offline and writes `eval/red_flag_audit.md`) | **dev only**, never imported by `app/` | The regex list was written from memory. Tavily checks it against what public health sources actually list, and the unmatched sentences become a review list for a doctor. The cache keeps the audit reproducible without network access |

## Runtime stack (all local)

| Technology | What for | Where | Why |
|---|---|---|---|
| **llama.cpp via llama-cpp-python** (Metal) | Runs the GGUF triage model and the chat model in-process | `app/engine.py`; same loader in `eval/run_eval.py` | No separate server (no Ollama, no llama-server). Fast on Apple Silicon |
| **whisper.cpp via pywhispercpp** | Transcribes voicemails locally | `app/engine.py` (`ggml-small.bin`) | Speech-to-text that runs on the Mac |
| **FastAPI + uvicorn** | Local API for the UI, bound to 127.0.0.1 only | `app/server.py`, `app/main.py`; endpoints in `docs/API.md` | Simple typed API; never reachable from the network |
| **pywebview** | Native macOS window that shows the UI | `app/main.py` | A desktop app instead of a browser tab, still plain HTML |
| **SQLite + FTS5** | Stores messages and powers full-text search (`GET /api/suche`) | `app/store.py` | Built into Python; a single local file |
| **Plain HTML / CSS / JS** | UI, with every asset bundled in the repo (no CDN, no web fonts) | `app/ui/` (`offlinic.css`, `theme.js`, icons, logos) | Nothing loads from the internet |
| **SQLCipher** (encrypted SQLite) + **macOS Keychain** | Encrypts the message database at rest (AES-256); the random 256-bit key lives in the login Keychain, not derived from the PIN | `app/store.py`, `app/keystore.py` | A lost or stolen Mac does not expose patient data; details in `docs/security/SECURITY.md` |
| **ffmpeg** (runtime) | Converts uploaded or recorded voicemail audio to 16 kHz mono WAV before Whisper | `app/engine.py`; found outside a shell PATH by Offlinic.app | Whisper needs a fixed format; browser recordings come as webm/mp4 |
| **Whisper language detection** | Detects the spoken language of a voicemail, transcribes in that language; `sprache` and `text_original` are stored | `app/engine.py`, `docs/API.md` | Callers in other languages still get triaged by the German model |
| **pypdf** (pure Python) | Reads the text layer of PDF email attachments (no OCR), in a separate `python -I` process with a 20 s time limit, 1 GB memory limit, max 30 pages / 20,000 characters, max 5 PDFs per mail | `app/pdftext.py`, called from `app/ingest.py`; pinned in `requirements.lock` | PDFs come from outside the practice: a broken or hostile file costs one child process, never the inbox worker. Shown to staff, translated, and read by the sorter (not by the safety net) |
| **Local translation via the chat model** | `POST /api/translate`: German text into 11 languages, **with the text of PDF attachments**, and non-German voicemails into German for the sorter; non-English PDFs get an English version on arrival (and non-German ones a German version of the part the sorter reads); labelled "Maschinelle Übersetzung, nur zur Orientierung" | `app/server.py`, `app/engine.py`, `app/ui/app.js` | Runs in-process, offline, same chat model as "ask about this message" |
| **Chat model Qwen3-4B-Instruct-2507** (Q4_K_M; 1.7B with `setup.sh --small`) | Answers questions about a message and translates, in the UI language (`sprache`) | `app/engine.py`, `scripts/models.sha256` | Separate from the 1.7B sorter: free text needs a larger model, triage needs the tuned small one |
| **Two-factor login (TOTP, RFC 6238)** | Second login factor: 6-digit code from any authenticator app, checked locally with HMAC-SHA1; 2-min login ticket after the PIN, no code replay, wrong codes share the PIN lockout; changing the recovery number needs PIN + current code | `app/twofa.py`, `app/security.py`; secret in the Keychain via `app/keystore.py`; onboarding after the first PIN in `app/ui/app.js` | Works with Wi-Fi off, stdlib only. Vonage (partner table) is only for number confirmation and recovery. Not part of the model eval: 2FA does not touch the sorter ([docs/EVAL.md](EVAL.md#limitations)); its checks are in `docs/security/SECURITY.md` |
| **segno** | Renders the authenticator QR code as SVG on the Mac (shown via an `<img>` data URL) | `app/twofa.py` `qr_svg`; pinned in `requirements.lock` | The secret never goes to an online QR service; pure Python, no dependencies. The QR code *is* the secret, so the UI shows it only after a click on "QR-Code anzeigen" and removes it from the page whenever the dialog closes (`tfaClearSecret` in `app/ui/app.js`, commit 63bf4f7); it is never filmed or screen-shared ([docs/VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) "Do not"; if it was shown, turn 2FA off and on via 🛡 for a new secret) |
| **Offlinic.app** | Double-clickable macOS app bundle that starts the in-process server + pywebview window | `scripts/make_app.sh` (called by `scripts/setup.sh`) | Practice staff never see a terminal; built per Mac, not in git |

## Shared contract

| Component | Where | Notes |
|---|---|---|
| Prompt format and output parser | `shared/prompt_format.py`, tests in `shared/test_prompt_format.py` | Training, eval and app all use the same `SYSTEM_PROMPT`, `build_prompt()` and `parse_output()`, so the model sees the same input it was trained on |
| Attachment block (app only) | `app/ingest.py` `sorter_view` / `attachment_note`, tests in `app/tests/test_attachments.py` | For emails with attachments the app appends, after the body, `[Anhang: … – Inhalt:]` + PDF text + `[Ende Anhang]` (other files: one `… – Inhalt nicht gelesen]` line), cut to fit `MAX_TEXT_CHARS`. **This is the one input form the model was not trained on**; it is checked separately by `eval/check_attachments.py`, not by the held-out eval ([EVAL.md](EVAL.md#limitations)). The safety net gets `safety_text()` (subject + body only) |

## Data handling and retention

What the app stores, where, and how it is deleted. All of it stays on the practice Mac.

| Data | Where | Protection |
|---|---|---|
| Messages, transcripts, model results, FTS5 index, PDF attachment text and its translations (`anhaenge` column) | `var/offlinic.db` (`OFFLINIC_DATA_DIR`, `app/config.py:32`) | SQLCipher AES-256 (`app/store.py:90`), key in the macOS login Keychain (`app/keystore.py`), file mode 600, `PRAGMA secure_delete=ON` |
| Voicemail audio | `var/uploads/` | directory 700, files 600; a failed upload is removed at once (`app/ingest.py:175`) |
| Analytics tables | `var/chdb/` | inside the encrypted snapshot (`app/analytics.py`) |
| Original inbox files (mails, voicemails from the inbox folder) | `inbox/verarbeitet/`, rejected ones in `inbox/abgelehnt/` (`app/ingest.py:201`) | files 600, **not encrypted** (FileVault recommended) |
| Audit log (who did what, no message content) | `audit_log` table in the same database (`app/store.py:61`) | same as above |

**Retention, as built:** nothing is deleted automatically. A message marked `erledigt` leaves the
"Heute" view after the day it was done, but stays searchable. To delete everything, quit the app and
remove the `var/` folder plus `inbox/verarbeitet/` and `inbox/abgelehnt/` (the archived originals are
not inside `var/`); without the database file the Keychain key unlocks nothing.

**Retention, as intended (not implemented):** the inbox is a work queue, not the patient record.
Anything clinically relevant belongs in the practice management system (PVS), which has its own
legal retention duties. GDPR storage limitation (Art. 5(1)(e)) therefore points to a short inbox
retention: we suggest deleting `erledigt` messages and their audio after a period the practice sets
(e.g. 30 days) and keeping the audit log longer. This is a roadmap item, not a feature.

## Development tools

| Tool | What for |
|---|---|
| Python 3.12 (venv via uv) | All code. 3.12 matches the distil labs guide |
| pytest | `shared/` and `app/` tests |
| `distil` CLI 0.43 | All distil labs platform jobs |
| Hugging Face Hub | Hosting the GGUF for `scripts/setup.sh`. Only setup downloads from it, never the app at runtime |
| ffmpeg | Also used at runtime (see runtime table); in dev: optional background noise for the audio test set |
| `app/pdftext.py` `build_pdf` | Writes minimal real PDFs with a text layer (no extra library) for the attachment tests, `eval/check_attachments.py` and the video's demo mail (`scripts/make_demo_pdf_mail.py`); the app itself never writes PDFs |
| Claude Code | Coding assistant during the hackathon |

## ClickHouse (chDB): why and how

**Why chDB.** The practice cockpit asks analytical questions: messages per category per day,
p50/p95 model latency, time from arrival to "erledigt" per priority, load per hour. Those are
column scans with quantiles and time buckets: ClickHouse's home turf, and awkward in SQLite.
But Offlinic must stay **one offline process with no server and no open port**. chDB is the real
ClickHouse engine embedded in Python: same SQL and functions, persisted to `var/chdb/`, nothing
to install or run, nothing listening. SQLite stays the transactional store (one row per message,
FTS5 search); chDB is the analytical side (append-only event log).

**What goes in** (`app/analytics.py`, database `offlinic`):

| Table | Rows | Written by |
|---|---|---|
| `ereignisse` | one per classification: time, channel, category, final priority, model (base/tuned), backend, latency, transcription time, safety-net raise | ingest worker, `POST /api/classify` (base↔tuned toggle runs are tagged `quelle='vergleich'`) |
| `erledigt` | one per "erledigt" click: time, priority, seconds from arrival to done | `POST /api/nachricht/{id}/erledigt` |
| `bench_<run>` | every benchmark measurement (`bench/runs/<run>.jsonl`) | loaded at app start with ClickHouse's `file(..., 'JSONEachRow')` reader |
| `eval_latest`, `eval_<run>` | A's eval results (`eval/results.json`, `eval/results/*.json`) | same loader |

On first start, 14 days of **synthetic** history (`quelle='seed'`, fixed random seed) are inserted
so the cockpit has something to show in the demo.

**Queries** (all in `app/analytics.py` `QUERIES`, returned verbatim by `GET /api/cockpit` in
`abfragen` so the UI can show them):

```sql
-- model latency per model and channel
SELECT modell, kanal, round(quantile(0.5)(latenz_ms)) AS p50_ms,
       round(quantile(0.95)(latenz_ms)) AS p95_ms, count() AS n
FROM offlinic.ereignisse WHERE backend = 'llama.cpp' GROUP BY modell, kanal;

-- time to done per priority, last 14 days
SELECT prioritaet, round(avg(dauer_s) / 60, 1) AS mittel_min,
       round(quantile(0.5)(dauer_s) / 60, 1) AS median_min, count() AS n
FROM offlinic.erledigt WHERE ts >= today() - 13 GROUP BY prioritaet;
```

Ad hoc, e.g. comparing benchmark runs across Macs:

```python
from chdb import session
s = session.Session("var/chdb")   # stop the app first: a chDB data dir has one writer
print(s.query("SELECT cpu, metric, median(value) FROM offlinic.bench_m2_pro_16gb GROUP BY ALL", "Pretty"))
```
