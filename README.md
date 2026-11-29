# Offlinic

**Your practice inbox. Sorted by AI. Never online.**

▶ **Demo video: https://youtu.be/ICAqdr2k5rc**

Offlinic is a macOS app for German medical practices. It reads the practice's emails (including
the text of PDF attachments) and answering-machine voicemails, sorts each one into a category (Termin, Rezept, Befund, …) and a
priority, and puts possible emergencies in red at the top: **entirely on the practice's own Mac,
with Wi-Fi off.** It uses a small model fine-tuned with [distil labs](https://www.distillabs.ai/),
local Whisper for speech-to-text, and embedded ClickHouse (chDB) for the practice cockpit.

![Offlinic inbox: three possible emergencies pinned in red at the top, live base-vs-fine-tuned comparison on the right](docs/images/app-inbox-light.png)
<sub>Demo data, UI run with a mock classifier; see [Screenshots](#screenshots).</sub>

> **Why offline?** Patient messages are covered by medical confidentiality (§ 203 StGB, German
> Criminal Code) and are health data under GDPR Art. 9. Sending them to a cloud AI is not an
> option for most practices. Offlinic opens no outbound network connection at runtime, and we
> check it on every run (`scripts/offline_check.sh` samples open sockets with lsof, below).
> No exceptions: the optional two-factor login, including recovery, is checked on the Mac too
> ([details](#two-factor-login-optional-fully-offline)).

### Key result: the shipped 4B catches **19 of 19 emergencies** after fine-tuning (base: 15 of 19)

On 60 hand-written held-out messages plus 20 adversarial ones (hidden emergencies, prompt
injections), none seen in training, the distil labs 4B catches every emergency: 11/11 held-out and
8/8 adversarial, with **0 false alarms** in 49 routine messages, fully offline. The same 4B without
fine-tuning misses 4, rating stroke signs and a misspelled chest-pain voicemail only "hoch". The
smaller 1.7B shows the effect most clearly: **3/11 → 10/11**. Cloud Gemini also catches 11/11, but
every message leaves the practice.

| Key numbers (all measured; sources linked) | |
|---|---|
| **Shipped sorter: Qwen3-4B-Instruct-2507, base → distil labs fine-tuned (iteration 3)**, held-out (60) · adversarial (20) | emergencies **10/11 → 11/11** · **5/8 → 8/8**, 0/49 false alarms · category 92% → 93% · priority 77% → **87%** · deadline 87% → **93%** · valid JSON 60/60 · p50 5.7 s per message on an M1 8 GB ([eval/results.md](eval/results.md)) · platform score 0.799 → **0.940**, on par with the teacher (0.931 ±0.004, within noise) ([training/log.md](training/log.md)) |
| **Emergency recall on our hand-written held-out set, 1.7B** (60 messages, 11 emergencies) | base Qwen3-1.7B **3/11 → fine-tuned 10/11**, 0 false alarms in 49 non-emergencies (95% confidence interval 0.10–0.57 → 0.62–0.98) · Gemini (cloud) 11/11 · keyword rules alone 7/11 ([eval/results.md](eval/results.md)) |
| 1.7B: category / priority accuracy · valid JSON (held-out, same prompt, no repair) | 68% → **93%** · 47% → **82%** · 6/60 → **60/60** (Gemini: 92% · 85% · 60/60) ([eval/results.md](eval/results.md)) |
| 1.7B: hidden emergencies + prompt injections (adversarial set, 8 emergencies, 12 non-emergencies) · real audio end-to-end (Gradium text-to-speech → Whisper → model, 5 emergencies; not yet run for the 4B) | 0/8 → **8/8**, 1/12 false alarms for base, tuned and Gemini alike · 3/5 → **5/5** ([eval/results.md](eval/results.md), [eval/results_audio.md](eval/results_audio.md)) |
| distil labs platform score, base → fine-tuned (an LLM judge compares outputs with the large teacher model's labels on a 198-row teacher-generated split, *not* our held-out set) | 4B (shipped): **0.799 → 0.940** (iteration 3); 1.7B: 0.503 → 0.875 (iteration 2) → 0.905 (iteration 3); teacher 0.931 ([training/log.md](training/log.md)) |
| Emails with attachments (separate check, *not* the held-out set: 14 hand-built emails, 3 with real PDF text, sorted with and without the attachments) | **PASS 14/14**, 0 failures: an emergency written only inside a PDF turns red; a discharge letter with past chest pain stays calm (one case each; run with the fine-tuned **1.7B** on the M2 Pro, *not yet re-run on the shipped 4B*) ([docs/EVAL.md](docs/EVAL.md#attachment-check-separate-from-the-held-out-set)) |
| Outbound network connections during classify + transcribe + chat | **0** in every lsof sample of every run, real models ([scripts/offline_check.sh](scripts/offline_check.sh)) |
| Time per message, local (Metal) | shipped 4B: p50 **5.7 s** in the eval script on an M1 8 GB (~6 s inside the app); 1.7B: p50 **1.1 s** on our M2 Pro 16 GB (the base model is slightly faster, 0.9 s); 2.6 s in the eval script on an M1 8 GB (3.8 s inside the app with `--small`; benchmark n=30: p50 2.7 s, p95 5.3 s, base 2.3 s); Gemini 5.5 s ([eval/results.md](eval/results.md), [bench/results.md](bench/results.md)) |
| Whisper speed (German, `small`) | 0.12 × real time on the M2 Pro (20 s voicemail → ~2.4 s), 0.10 × on an M1 8 GB (→ ~2 s) ([bench/results.md](bench/results.md)) |
| Gemini on the same set (comparison only) | p50 5.5 s per email, and **the data leaves the device** |

**Quickstart** (Apple Silicon Mac, 16 GB RAM, ~6 GB disk; internet only for step 1):

```bash
git clone https://github.com/ahmetdogn/offlinic.git && cd offlinic
scripts/setup.sh                  # ~10 min once: venv, Metal builds, sha256-verified models
./start.command --demo            # native window, fills the inbox with 41 demo messages
open Offlinic.app                 # or double-click it / drag it to the Dock (built by setup.sh)
```

### Screenshots

The screenshots were taken with `--mock --demo`: the UI and data are the real app, but a keyword
mock stands in for the models (hence the "Demo mode (no AI model)" badge). The measured model
numbers are the ones in the table above.

| Inbox (dark mode) | Practice cockpit (chDB, offline) |
|---|---|
| ![Inbox in dark mode](docs/images/app-inbox-dark.png) | ![Practice cockpit with messages per day, time of day and time to done](docs/images/app-cockpit.png) |

**Under the hood:** every message goes through `Engine.classify()`: the fine-tuned local model
via llama.cpp, then the red-flag safety net, which can only ever raise a message to emergency
([app/engine.py](app/engine.py), [app/safety.py](app/safety.py)).

![Engine.classify() in app/engine.py](docs/images/code-classify.png)

### Time saved per practice: an **estimate**, not measured

We have not run Offlinic in a real practice, so this is an estimate. Every assumption is written
out below so you can put in your own practice's numbers.

| | Assumption (ours, not measured) | Manual today | With Offlinic |
|---|---|---|---|
| Voicemails per day | 20 | listen, write down, decide urgency: ~2 min each | read the transcript and the sorted card: ~1 min each |
| Emails per day | 40 | open, read, decide where it goes: ~1 min each | check the sorted card, open only if needed: ~0.5 min each |
| **Staff time per day** | | 20 × 2 + 40 × 1 = **80 min** | 20 × 1 + 40 × 0.5 = **40 min** |

**Estimate: ~40 min saved per day, ~3.3 h per week (5 days).** In general:
`saved minutes/day = voicemails × (manual − Offlinic min) + emails × (manual − Offlinic min)`.

What *is* measured: the machine work behind this. The shipped 4B sorts a message in ~6 s on an 8 GB M1
(p50 5.7 s, [eval/results.md](eval/results.md)), and Whisper needs ~2.4 s per 20 s voicemail on the M2 Pro
([bench/results.md](bench/results.md)), so the 60 messages above are sorted in ~6 min, before the first
patient arrives (the 1.7B fallback: ~1.1 s per message on the M2 Pro, ~2 min for all 60). The bigger benefit is not counted in the
minutes: an emergency on the answering machine is at the top in red, not number 14 in the order it arrived.

**All data in this repository is synthetic. It contains no real patient data.**
Offlinic is inbox triage and workflow support for practice staff. It does **not** diagnose and
does not replace a clinician's judgement (see [Safety](#safety-net-and-limits)).

---

## How it works

```
   Mail client ──▶ inbox/mail/*.eml|*.json ─┐
   Answering machine ─▶ inbox/voicemail/* ──┤        ┌───────────── one Python process ─────────────┐
   Microphone in the UI ──── POST ──────────┼──────▶ │ FastAPI on 127.0.0.1 (PIN + token)           │
                                            │        │   ingest worker (queue, never blocks the UI) │
   ┌──────────── native window ───────────┐ │        │   ffmpeg 16 kHz ─▶ whisper.cpp (Metal)       │
   │ pywebview: Heute · Suche · Cockpit   │◀┴─JSON──▶│   llama.cpp sorter: tuned │ base (toggle)    │
   │ base ↔ tuned toggle · "frag die KI"  │          │   red-flag safety net (can only raise)       │
   └──────────────────────────────────────┘          │   SQLCipher + FTS5 (encrypted messages)      │
                                                     │   chDB / ClickHouse (cockpit analytics)      │
                                                     └──────── no outbound sockets, ever ───────────┘
```

| Component | Model / library | Runs |
|---|---|---|
| Sorter "tuned" | Qwen3-4B-Instruct-2507 Q4_K_M + distil labs LoRA (`sorter-4b-lora.gguf`, switched on per call); `--small` / `OFFLINIC_SORTER=1.7b`: Qwen3-1.7B fine-tuned (Q4_K_M) | in-process, llama.cpp + Metal |
| Sorter "base" | the same 4B without the adapter, for the live comparison | in-process |
| Chat ("ask about this message") | the same loaded Qwen3-4B-Instruct-2507 (one 2.5 GB copy in memory for chat, base and tuned); `--small`: Qwen3-1.7B | in-process |
| PDF attachments | pypdf (text layer, no OCR), in a separate `python -I` process with a time and memory limit | child process, local |
| Speech-to-text | whisper.cpp `ggml-small`, language auto-detected (German unless whisper is confident otherwise) | in-process |
| Messages + search | SQLite with SQLCipher (AES-256) and FTS5; key in the macOS Keychain | local file |
| Cockpit analytics | chDB (ClickHouse embedded in Python) | in-process, no server |

Base, tuned and the eval all use the same prompt and parser (`shared/prompt_format.py`).

### Languages: 5 for the UI, 11 for messages

- **UI (staff): 5 languages** (de, en, tr, uk, ar, with right-to-left layout for Arabic). These texts are
  translated by hand in `app/ui/i18n.js`, so each language is reviewed, not machine-generated.
- **Messages (patients): 11 languages** (the 5 above plus ru, pl, fr, es, it, fa). The local chat model
  translates any message into these, and the chat answers in the UI language. The result is labelled
  "Maschinelle Übersetzung, nur zur Orientierung". Voicemails in other languages are translated into
  German before triage.
- **PDF attachments:** a PDF that is not in English gets an English version when it arrives, so
  staff always have a common language. **Translate** translates the email *and* its PDF texts into
  the chosen language (from that English version). Non-German PDFs also get a German version of
  the part the sorter reads, because the sorter is trained on German.
- **No language packs:** a single chat model covers all 11 languages. `scripts/setup.sh` downloads it
  once, and after that translation runs in-process and offline. Adding a target language is one entry
  in `SPRACHEN` (`app/engine.py`) and `TARGETS` (`app/ui/i18n.js`), with no extra download.

---

## Setup (fresh Mac → app running)

Needs: Apple Silicon Mac (tested: M2 Pro, macOS 26.6), **16 GB RAM** (8 GB: use `--small`; tested
Sat 21:35 on an M1 8 GB, macOS 14: preflight 18/18 smoke checks, 55 tests, offline checks pass; tuned
email 3.8 s, voicemail 5.4 s, chat 2.9 s), about **6 GB free disk** (4.5 GB models + 0.8 GB venv),
internet **once** for setup.
On macOS 14, `brew install python@3.12` compiles from source (very slow); a Python 3.12 from
python.org or `uv python install 3.12` on your PATH is faster. If you reuse an existing `.venv`
without pip, run `.venv/bin/python -m ensurepip` first.
Measured fresh-clone run (Sat 21:45, commit ef0430f, M2 Pro, no pip cache, Python 3.12 / ffmpeg / Xcode
tools already installed): `setup.sh` **9 min** (compiling llama.cpp + whisper.cpp with Metal, then the
sha256-verified models incl. the fine-tuned sorter, then `Offlinic.app`), `preflight.sh` **ALL PASS** in
53 s (real models, 0 non-localhost sockets in 34 lsof samples).

```bash
# 1. Tools (skip what you already have)
xcode-select --install                       # compilers for the Metal builds
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install python@3.12 ffmpeg

# 2. Code
git clone https://github.com/ahmetdogn/offlinic.git
cd offlinic

# 3. Everything else: venv, pinned dependencies (llama.cpp + whisper.cpp built with Metal),
#    and all models into app/models/. This is the ONLY step that uses the network.
scripts/setup.sh                 # 16 GB Mac
# scripts/setup.sh --small       # 8 GB Mac: smaller chat model

# 4. Check it (one PASS/FAIL line per check, ~1 min)
scripts/preflight.sh
```

Every model file is pinned by sha256 in [`scripts/models.sha256`](scripts/models.sha256); setup refuses
any download that does not match. `setup.sh` installs the shipped sorter (the 4B with the distil labs
LoRA, iteration 3) and the 1.7B sorter (iteration 2) with its base model; `--small` uses the 1.7B.
If the 4B LoRA is missing, the app uses the 1.7B sorter; if the fine-tuned 1.7B is missing too, "tuned"
falls back to the base weights and the app says so in `/api/status`.

## Start

```bash
open Offlinic.app                # or double-click Offlinic.app / drag it to the Dock
./start.command                  # same app from the terminal (accepts the options below)
```

`Offlinic.app` is built for your Mac by `setup.sh` (`scripts/make_app.sh --install` also links it into
`~/Applications`). It asks for microphone access as "Offlinic"; logs go to `~/Library/Logs/Offlinic.log`.

Turn Wi-Fi off first if you like: nothing changes. On first start you choose a 4–8 digit PIN.

### Two-factor login (optional, fully offline)

Login = PIN + a 6-digit code from any authenticator app. The code is checked on the Mac (RFC 6238),
so login **and** recovery work with Wi-Fi off. No SMS, no phone number, no outside service.

**First start (onboarding).** Right after "Save PIN" the app offers to secure the inbox
("Praxis-Postfach absichern"):

1. **Authenticator app:** confirm with the PIN → scan the QR code (generated locally) → enter the
   first code → 2FA is on. Tip: scan the same QR code with several phones (practice phone, staff), so
   login never depends on one person.
2. **Recovery codes:** ten one-time codes (`abcde-fghjk`) are shown once → print or write them down
   → "Habe ich gesichert". Only scrypt hashes are stored on the Mac.

"Später" skips it; 🛡 in the top bar opens the same dialog any time (set up, new recovery codes,
turn off). New recovery codes need the PIN and a current app code, and void the old set.

**Login:** PIN → "Code aus der App" → inbox. **Phone lost:** "Handy weg? Wiederherstellungscode
nutzen" on the login screen → PIN + one recovery code (each works once). Wrong codes count against
the same lockout as wrong PINs. When only 2 or fewer codes are left, the app warns right after every
login ("Nur noch {n} Wiederherstellungscodes …") and highlights the count in 🛡: create a new set there. Texts in all five UI languages (de, en, tr, uk, ar). Details in
[docs/security/SECURITY.md](docs/security/SECURITY.md#two-factor-login-offline).
2FA does not touch the sorter, so it is not part of the eval numbers above
([docs/EVAL.md](docs/EVAL.md#limitations)). Nothing about 2FA leaves the Mac: no phone number, no SMS.

**Demos and screen recordings:** the QR code, the "enter manually" text and the recovery codes are
2FA secrets. Set 2FA up off camera and never show them (or the phone's authenticator screen) in a demo
or video; if a QR code was ever on screen, turn 2FA off and on again via 🛡 to get a new secret; if
recovery codes were, create a new set. The app shows the QR only after a click on "QR-Code anzeigen"
and removes QR and recovery codes from the page as soon as the dialog closes. Recording rules:
[docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md) ("Do not"), background in
[docs/security/SECURITY.md](docs/security/SECURITY.md#two-factor-login-offline).

| Option | What it does |
|---|---|
| `./start.command --demo` | replays 31 demo emails and 10 demo voicemails (6 macOS TTS, 4 Gradium) into the inbox (stage fallback if the mic fails). The 4 Gradium files (07–10) are demo-only scripts (`app/demo/voicemail_scripts.jsonl`, made by `eval/make_demo_voicemails.py`): not held-out test cases and not training data, checked for near duplicates (max 5-gram Jaccard 0.19) |
| `./start.command --mock` | no models, keyword mock (UI development only; `/api/status` reports `mock_aktiv`) |
| `./start.command --headless --port 8765` | API only, for tests and benchmarks |
| `OFFLINIC_CHAT=1.7b ./start.command` | small chat model and the 1.7B sorter |
| `OFFLINIC_SORTER=1.7b ./start.command` | 1.7B sorter (iteration 2) instead of the 4B |

Drop files into `inbox/mail/` (`.eml`, `.json`) or `inbox/voicemail/` (`.wav`, `.m4a`, `.mp3`, …)
and they appear within seconds.

### Connect a mailbox (Apple Mail rule + account selector)

Offlinic never fetches mail itself. Apple Mail (IMAP: Gmail, IONOS, T-Online, …) does, and one
mail rule hands every new message to a small script. The script saves a message as an `.eml` into
`inbox/mail/` **only if its account is ticked in Offlinic**. Offlinic only reads that folder.

1. **Install mail rule** in Offlinic's **✉ Mail accounts** dialog (shown while it is missing), or
   `./scripts/install_apple_mail_rule.sh` in Terminal, installs the action script into
   `~/Library/Application Scripts/com.apple.mail/Offlinic.scpt` (honours `OFFLINIC_INBOX_DIR`
   and `OFFLINIC_DATA_DIR`).
2. Apple Mail → Settings → Rules → **Add Rule**: *If* `Every Message`, *perform*
   `Run AppleScript` → `Offlinic`. When Mail asks to apply the rules to existing messages, choose
   **Don't Apply**. Set the rule up in this dialog: Mail ignores rules and script paths set via
   AppleScript.
3. In Offlinic, the **✉ Mail accounts** button in the header lists Apple Mail's accounts. Tick the
   practice mailboxes and press **Save**. Nothing is imported until at least one account is ticked;
   private accounts on the same Mac stay out.
4. The first time the rule saves a mail, macOS asks whether Mail may access the folder Offlinic
   lives in (e.g. Desktop or Documents): **Allow**, otherwise nothing is saved. The first time the
   accounts dialog opens, macOS asks whether Offlinic may control Mail (Automation): **Allow**, or
   the list stays empty.

Mail rules only see newly arriving mail. To pull in what is already there, press **Import existing
mails** in the same dialog: Offlinic asks Mail (Apple Events, on this Mac) for the inbox of each
ticked account from the last 30 days and saves it the same way (up to 500 per click). Message-IDs
already saved, by the import or by the rule, are listed in `var/mail_imported.txt` and skipped, so
pressing it twice imports nothing twice.

How it fits together: the selection is `var/mail_accounts.txt` (Mail account ids, owner-only). The
accounts dialog asks Mail on this Mac for its accounts via Apple Events and does not start Mail
if it is closed. The script writes to a `.part` file and renames it to `.eml` when complete, so
the watcher never reads a half-written mail; files are created owner-only (`0600`). Applying the
rule by hand (⌥⌘L) to a message it already saved imports it twice.

## Demo in 6 steps

1. **Wi-Fi off.** Show the menu bar, then `scripts/offline_check.sh`: 0 outbound connections.
2. **Start** with `./start.command --demo`, enter the PIN (with 2FA on: plus the code from the phone). The "Heute" view fills with 31 emails
   and 10 voicemails, emergencies in red on top, each with a short reason ("Schlaganfall-Zeichen").
3. **Live voicemail.** Record a panicked call in the app ("mein Mann hat Druck auf der Brust …").
   Whisper transcribes it locally and it lands red at the top in a few seconds.
4. **Base ↔ tuned toggle** on the same message: demo mail **dm31** ("frage wegen meinem man"), a
   misspelled email about chest tightness, heavy sweating and nausea that asks for a visit tomorrow.
   The untuned 4B rates it Termin/hoch; the fine-tuned 4B: Termin/**notfall**. The rule safety net does
   not fire on it, so the difference is the model's alone (measured with the app Engine on the M1,
   twice each; demo data, max 5-gram Jaccard 0.09 against every eval case). The older demo mail dm21
   (prompt injection above chest pain) only shows a contrast with the 1.7B (`OFFLINIC_SORTER=1.7b`:
   base Spam/niedrig → tuned notfall); the untuned 4B already resists it.
   Then show the eval table: emergencies 15/19 → 19/19 (4B), 3/11 → 10/11 (1.7B).
5. **PDF attachment + translation:** with the app running, `.venv/bin/python scripts/make_demo_pdf_mail.py`
   drops a (fictional) lab report email with a PDF into the inbox. Open it, expand the PDF text under
   "Attachments", press **Translate → English**: the email and the PDF text switch to English.
6. **Cockpit:** two weeks of (synthetic) practice history from chDB: messages per category and
   day, emergencies today, time to "erledigt", model latency p50/p95.

## Safety net and limits

- The model's priority is backed by a **rule safety net** (`app/safety.py`): red-flag symptoms
  (chest pain, shortness of breath, stroke signs, unconsciousness, heavy bleeding, anaphylaxis,
  suicidal thoughts, a feverish listless small child) **raise** a message to emergency. The rules
  never lower a priority, and the UI shows why a message is red.
- The model can still be wrong, and the rules only know listed symptoms. Offlinic sorts the inbox
  so staff see urgent messages first; a person reads and decides every message.
- On our held-out set the safety net adds **no** extra catches (tuned and tuned+safety: 10/11 for
  the 1.7B, 11/11 for the 4B): the rules were deliberately not tuned on test cases. It is a backstop for listed
  red-flag symptoms the model might miss in real use, not a source of our measured gain.
- **PDF attachments are read, by staff and by the sorter model, not by the safety net.** The text
  layer of a PDF is read locally (pypdf, in a separate process with a time and memory limit, max 30
  pages), translated into English if it is in another language, and translated again with the email
  when staff press Translate. The sorter model reads the PDF text after the mail body (a German
  version if the PDF is in another language), shortened to fit its 4,000-character window. The
  red-flag safety net scans only the mail's own subject and text: a discharge letter's history
  ("Aufnahme wegen Brustschmerzen") must not turn every hospital letter red. So an emergency written
  only in an attachment depends on the model alone, without the rule backstop. Measured separately
  with `eval/check_attachments.py` (14 cases, fine-tuned 1.7B on the M2 Pro; not yet re-run on the shipped 4B): PASS, the emergency
  inside a PDF turned red and the discharge letter stayed calm. That is one case each, not a rate;
  our held-out evaluation covers message text only. Not yet tested: non-German and long multi-page
  PDFs. Scanned PDFs and images are not read (no OCR).
- Test sets are small (60 held-out + 20 adversarial cases). We report counts and confidence
  intervals, not just percentages: [docs/EVAL.md](docs/EVAL.md).

## Documentation

| Doc | Content |
|---|---|
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | every technology, where it is in the code, runtime vs dev-only; why chDB |
| [docs/EVAL.md](docs/EVAL.md) · [eval/results.md](eval/results.md) | how base, tuned and Gemini were measured; results; the separate attachment check |
| [docs/API.md](docs/API.md) | local JSON API between UI and backend |
| [docs/security/SECURITY.md](docs/security/SECURITY.md) | threat model, mitigations, Aikido results |
| [bench/results.md](bench/results.md) | latency, Whisper speed, RAM, start time |
| [training/log.md](training/log.md) | every distil labs job, with ids and cost |

## Partner technologies

| Technology | Used for | In the running app? |
|---|---|---|
| **distil labs** | fine-tuning the triage model: shipped Qwen3-4B-Instruct-2507 LoRA, plus the Qwen3-1.7B (synthetic data, teacher eval, student sweep, training) | **yes**: the model runs offline |
| **ClickHouse (chDB)** | embedded analytics for the cockpit; eval and benchmark runs as tables | **yes**, in-process |
| **Aikido** | security scanning of this repo (code, dependencies, secrets) | no (dev) |
| **Gemini** | drafts of seed and hard-case training examples (corrected by hand) and the cloud comparison model in the eval (`eval/run_eval.py`) and the summary judge (`--judge`, Gemini 3.8 Flash, 1–5 vs hand-written reference: base 2.67 → tuned 3.60, Gemini 4.90 rating its own summaries; [eval/results.md](eval/results.md)) | no (dev / eval only, never imported by `app/`) |
| **Gradium** | text-to-speech for a realistic voicemail audio test set | no (eval only) |
| **Tavily** | searches trusted health sites for official emergency warning signs to audit the red-flag safety net (`eval/audit_red_flags.py`) | no (dev only) |

## Repository layout

| Folder | Content | Owner |
|---|---|---|
| `app/` | engine, API, ingest, safety net, storage, analytics, launcher, tests | B |
| `app/ui/` | plain HTML/CSS/JS UI, every asset bundled locally (no CDN) | A |
| `app/demo/` | synthetic demo emails and voicemails for `--demo` | A + B |
| `shared/` | prompt format and output parser used by training, eval and the app | A |
| `data/` | synthetic training seeds (email + voicemail) | A |
| `training/` | distil labs dataset config and run log | A |
| `eval/` | hand-written held-out and adversarial sets, eval scripts, results | A |
| `scripts/` | setup, preflight, offline check, smoke test, demo audio | B |
| `bench/` | performance benchmark and results | B |
| `docs/` | tech stack, eval methodology, API, security | A + B |
| `review/` | gate reviews (`from_A.md`, `from_B.md`) | A + B |

Built at Big Berlin Hack 2026, distil labs track "Going Offline".

## License

Code: [MIT](LICENSE). The model weights downloaded by `scripts/setup.sh` keep their own licenses
(Qwen3: Apache 2.0; Whisper: MIT).
