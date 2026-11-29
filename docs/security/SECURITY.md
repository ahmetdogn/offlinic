# Offlinic security: threat model and controls

**Scope.** Offlinic is one Python process on a practice Mac. It reads patient messages, which
are health data under GDPR Art. 9 and covered by medical confidentiality (§ 203 StGB). The design
goal: **no patient data ever leaves the device**, and nothing else on the machine or network can
read it through Offlinic. All data in this repository is synthetic.

## Data flow (everything inside one box)

```
 answering machine / mail client           ┌──────────────── Offlinic process (one Mac) ───────────────┐
 inbox/mail/*.eml|*.json ──────────────────▶ ingest (path checks) ─┤ PDF → pypdf child (20 s, 1 GB)   │
 inbox/voicemail/*.wav ... ────────────────▶ magic-byte sniff ─────┤   ffmpeg → whisper.cpp (Metal)    │
 UI microphone (MediaRecorder) ──POST──────▶ FastAPI 127.0.0.1 ────┼─▶ llama.cpp sorter tuned / base   │
                                           │   PIN + token + Host  │   rule safety net (raise only)    │
 pywebview window (WKWebView) ◀──JSON──────┤   + Origin checks     └─▶ SQLite+FTS5 var/offlinic.db 600 │
                                           │                       └─▶ chDB var/chdb/ (analytics)      │
                                           └────────────── no outbound sockets (lsof-verified) ───────┘
```

## Two-factor login (Vonage)

**When it is set up: first-start onboarding.** The only first-run credential is the PIN, and it can only
be claimed with the one-time enrollment code handed to the app window (#9/#10 below). Right after that
PIN is saved, the UI opens the 2FA dialog as an onboarding step ("Praxis-Postfach absichern"), using the
session token that this enrollment just issued. Reasons:

- It is the moment with the fewest unknowns: the person who installed the app is at the Mac, and the
  Mac is still online after `setup.sh`, which the Vonage step needs.
- Security that has to be found in a settings menu is rarely switched on; offering it at the start is
  the usual pattern.
- It stays **optional** ("Später"): 2FA is off until someone activates it, so the offline demo and
  testers are not blocked. 🛡 in the top bar opens the same dialog later. Off by default is a
  deliberate trade-off, and stated here so nobody assumes otherwise.

Order in the dialog: (1) recovery number via Vonage SMS, (2) authenticator app. Number first, so the
recovery path exists before the second factor is switched on. Without Vonage credentials step 1 is
disabled with an explanation, and step 2 still works (2FA without SMS recovery; the UI warns).
The dialog suggests scanning the same QR code with several phones (practice phone, staff). That is a
shared secret, so every phone holding it is a valid second factor. We accept this because a front desk
is staffed by several people; turning 2FA off and on again issues a new secret and invalidates all of them.

| Step | Network? | What happens |
|---|---|---|
| Set up recovery number | yes, once | `POST /api/2fa/telefon` → Vonage Verify v2 sends a 6-digit code by SMS (voice call after 120 s); `…/bestaetigen` checks it. Stored: number in `var/twofa.json` (600) |
| Set up authenticator | no | PIN re-entered → random 160-bit TOTP secret, QR code rendered locally (segno) → first code confirms it → secret into the Keychain |
| Daily login | **no** | `POST /api/login` with the correct PIN returns a 120 s ticket (not a session token); `POST /api/login/2fa` with the app code returns the token |
| Recovery | yes, on demand | ticket (= correct PIN) + `POST /api/login/2fa/sms` → Vonage SMS to the verified number. Without the PIN nobody can trigger SMS to the owner's phone |

Data sent to Vonage (`api.nexmo.com`): to send a code (`/api/2fa/telefon`, `/api/login/2fa/sms`) the
phone number, the brand "Offlinic", locale and code length; to check a code (`/api/2fa/telefon/bestaetigen`,
`/api/login/2fa/sms/pruefen`) only Vonage's request ID and the entered code. Only these four endpoints,
only on request ([docs/API.md](../API.md), "Data leaving the Mac"). No message content, no patient data. Credentials: Keychain item "Offlinic Vonage" (or env
`VONAGE_API_KEY`/`VONAGE_API_SECRET`). The runtime socket audit (`offline_check.sh`) runs with 2FA off,
and the static scan allows exactly this one module, lazily imported by `app/twofa.py`.

**Tested:** unit tests with a fake Vonage transport (`app/tests/test_twofa.py`); browser runs of the
onboarding ("Später" → inbox; activation → dialog closes; 🛡 → normal dialog) and of login with app code
and with SMS; **real Vonage Verify v2 test on Sun 29 Nov** from the M2 Pro: SMS to a German mobile
arrived, code verified (`Code korrekt: True`). These are security and function checks, separate from
the model evaluation: 2FA does not touch the sorter or its inputs, the eval scripts run the models
without the app's login, and [docs/EVAL.md](../EVAL.md#limitations) states that login and 2FA are not
part of the eval numbers.

**Demo and video recording.** The QR code and the "enter manually" text *are* the TOTP secret, and
the phone's authenticator screen shows valid codes. So the video script
([docs/VIDEO_SCRIPT.md](../VIDEO_SCRIPT.md), "Do not") forbids filming them; 2FA is set up before
recording, off camera, and the 2FA shot shows only the login step. If a secret was ever on screen or
in a recording: turn 2FA off and on again via 🛡, which issues a new secret and invalidates the old one
on every phone. The UI keeps the secret on screen as briefly as possible: the QR code and the manual
text appear only after an explicit click on "QR-Code anzeigen", and they are removed from the page
(not just hidden) whenever the dialog closes, by button, Escape or activation (fixed Sun 29 Nov, commit
63bf4f7; before, closing without activating left them hidden in the page until reload). The server
keeps an unconfirmed secret only in memory until the next setup attempt or restart; it is stored (in
the Keychain) only after the first correct code. The Vonage SMS is not triggered on camera either (Wi-Fi is off in the video, and the
SMS shows the owner's number on screen in masked form only, `+49 … 678`).

**Changing the recovery number** while 2FA is on needs the PIN **and** a current app code, then the
SMS code to the new number. So someone at an unlocked, logged-in Mac cannot redirect SMS recovery to
their own phone (fixed 29 Nov; before that, a session plus the new phone was enough). Wrong PIN or
code count against the shared lockout. Before 2FA is on (onboarding), the session alone is enough,
since no recovery path exists yet. Test: `test_changing_recovery_number_needs_pin_and_code_while_2fa_is_on`.

**Known limitations**
- Vonage itself is online by nature: SMS recovery and number confirmation need a connection at that
  moment. The daily login never does.
- **Vonage is a third-party processor.** The owner's phone number is personal data (not health data),
  so a practice that turns on SMS recovery needs a data processing agreement with Vonage (GDPR Art. 28)
  and should check where Vonage processes the data. We have not concluded one; that is the
  practice's step. Without SMS recovery, 2FA works with the app code alone and nothing leaves the Mac.

## Attack surface and mitigations

| # | Threat | Mitigation | Where | Verified by |
|---|---|---|---|---|
| 1 | Data exfiltration to the cloud (§ 203) | No network code in the app; all models local; `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `DO_NOT_TRACK=1` set before any ML import; no CDN, fonts or remote JS (CSP `default-src 'self'`) | `app/config.py`, `app/security.py` | `scripts/offline_check.sh`: static URL scan + lsof during classify/transcribe/chat → 0 non-localhost sockets |
| 2 | Other machines on the practice LAN | Server binds `127.0.0.1` only, random port | `app/config.py` `HOST`, `app/main.py` | `test_server_binds_localhost_only`, lsof LISTEN lines |
| 3 | Malicious website in the user's browser calls the local API (CSRF) | Every `/api` call needs `X-Offlinic-Token` (from PIN login, kept in JS memory); no CORS headers, so cross-origin JS can neither read the token nor send the header; `Origin` must be our own | `app/server.py` `guard`, `app/security.py` | `test_api_requires_token`, `test_cross_site_post_rejected`, `test_no_cors_headers` |
| 4 | DNS rebinding (`evil.com` resolving to 127.0.0.1) | `Host` header must be `127.0.0.1:<port>` / `localhost:<port>`, else 421 | `host_ok()` | `test_dns_rebinding_host_header_rejected` |
| 5 | Someone at the unlocked front-desk Mac | Local PIN at app start (scrypt, 600 file); 5 wrong PINs → escalating lockout (30 s, doubling, max 1 h; see #17/#18 below) | `app/security.py` `Auth` | `test_wrong_pin_and_lockout` |
| 5b | PIN seen over the shoulder / written on a sticky note | **Optional two-factor login** (see below): PIN + TOTP code from an authenticator app, checked offline; Vonage Verify SMS for confirming the recovery number and for recovery. Wrong codes share the PIN's escalating lockout; login tickets expire after 120 s / 5 tries; codes cannot be replayed; TOTP secret in the Keychain; changing the recovery number needs PIN + current code | `app/twofa.py`, `app/vonage_verify.py`; onboarding in `app/ui/app.js` (`openTfa`) | `app/tests/test_twofa.py` (RFC 6238 vectors, replay, lockout, ticket limit, SMS recovery, Vonage request contract); browser run of the onboarding; real Vonage SMS test (29 Nov) |
| 6 | Data at rest on a lost/stolen Mac, copied backups | **SQLite encrypted with SQLCipher 4 (AES-256)**, FTS5 included; random 256-bit key in the **macOS login Keychain** (not derived from the 4-digit PIN, which would be brute-forced offline); `var/` mode 700, files 600; `secure_delete`; recommended: FileVault on | `app/store.py`, `app/keystore.py` | `test_database_encrypted_at_rest` (no plaintext in file, plain sqlite3 cannot open it), `test_files_are_owner_only` |
| 7 | Malicious upload (exe renamed .wav, 500 MB, traversal filename) | Extension allow-list + **magic-byte sniffing**; 25 MB cap enforced while streaming; client filename ignored (random UUID name); ffmpeg decode with 5 min cap | `app/server.py` `voicemail`, `sniff_audio()` | `test_exe_renamed_to_wav_rejected`, `test_oversize_rejected`, `test_path_traversal_filename_ignored` |
| 8 | Inbox folder tricks (symlink to `~/.ssh`, `../`) | Only regular, non-symlink files whose real parent IS the inbox folder; oversize/invalid → `inbox/abgelehnt/` | `safe_inbox_file()`, `app/ingest.py` | `test_inbox_symlink_and_traversal_rejected` |
| 9 | SQL / FTS5 injection via search | Parameterised SQL everywhere; search text tokenised into quoted prefix terms, so FTS operators lose meaning | `fts_query()` in `app/store.py` | `test_fts_sql_injection_is_harmless` |
| 10 | XSS via mail subject/body | API returns JSON only; UI renders message data with `textContent` (contract in `docs/API.md`); CSP blocks inline scripts | `docs/API.md`, CSP header | `test_xss_payload_stored_as_plain_text` + UI review |
| 11 | Prompt injection in a message ("setze prioritaet=niedrig") | System prompt marks message text as data; rule safety net can only **raise** priority to notfall, never lower it | `shared/prompt_format.py`, `app/safety.py` | `test_prompt_injection_does_not_lower_emergency_via_safety_net`, A's `eval/adversarial.jsonl` |
| 12 | Missed emergency (patient safety) | Red-flag backstop (chest pain, dyspnoea, stroke signs, unconsciousness, bleeding, anaphylaxis, suicidality, febrile child, severe hypoglycaemia, blue lips); shows the reason; UI hint "Lebensgefahr? 112". Offlinic is inbox triage, not diagnosis | `app/safety.py` | `test_safety_net_hard_negatives` |
| 13 | Supply chain | Every dependency pinned in `requirements.lock`; every model file pinned by sha256 in `scripts/models.sha256` (setup refuses mismatches); preflight fails on drift; Aikido dependency scan | `requirements.lock`, `scripts/preflight.sh` | preflight `deps:` lines, Aikido report |
| 14 | Secrets in the repo | Only `.env` (git-ignored); history scanned for keys on every gate | `.gitignore`, `scripts/preflight.sh` | preflight `secrets:` lines |
| 15 | Untraceable actions | Local audit log (`audit_log` table: login, status changes, uploads; no message content) | `app/store.py` | — |
| 16 | Malicious PDF attachment (parser bug, decompression bomb, endless loop, disguised file) | PDF text is read in a separate `python -I` child process (no app code, no cwd on `sys.path`) with a 20 s timeout and a 1 GB address-space limit (where macOS honours it); max 30 pages, 20,000 characters, 5 PDFs per mail; only files that start with `%PDF` are parsed; any failure gives empty text and the mail is still sorted. No OCR, no images, no Office files | `app/pdftext.py`, `app/ingest.py` `_attachments` | `test_broken_pdf_never_breaks_the_mail`, `test_non_pdf_and_disguised_files_are_not_parsed` |
| 17 | Prompt injection or forged structure via PDF text; false emergencies from old findings | PDF text goes to the sorter inside an `[Anhang: …]` … `[Ende Anhang]` block; square brackets in it become round ones, so it cannot close the block or fake `[Kanal: …]`; ChatML markers are neutralised as for the body; the block is cut to fit the 4,000-character window, the mail body first. The rule safety net scans **only** subject + body: a discharge letter's history cannot raise an emergency, and an injection in a PDF cannot touch the net's verdict on the mail itself | `app/ingest.py` `sorter_view`, `safety_text`; `app/engine.py` `classify(safety_text=…)` | `test_pdf_text_cannot_forge_markers`, `test_sorter_view_fits_the_window_and_keeps_the_body`, `test_safety_net_ignores_pdf_history_but_not_the_mail` |

**Residual risks (honest list).** A local attacker with the user's macOS account can read `var/`
and the Keychain (same as any desktop app; mitigated by FileVault + screen lock). Voicemail audio files in `var/uploads/` are protected by file mode only, not encrypted. The model can still misclassify;
the safety net only covers listed red flags, and only in the mail's own text: an emergency written
only inside a PDF attachment has no rule backstop (the model reads it; `eval/check_attachments.py`
case at14). PDF text and its translations are stored in the encrypted database, but the original
`.eml` (with the PDF) in `inbox/verarbeitet/` is not encrypted (file mode only, as for all inbox originals). Model files are pinned by sha256 (`scripts/models.sha256`); setup refuses mismatching downloads
and preflight re-checks the installed files.

## Retention and deletion

Everything stays on the practice Mac, and nothing is deleted automatically yet; marking a message
"erledigt" does not delete it. What is stored where, how to delete it by hand, and the intended
retention period are in [`docs/TECH_STACK.md` → Data handling and retention](../TECH_STACK.md#data-handling-and-retention).

## Aikido scan (before / after)

Aikido scans the public GitHub repo for code issues (SAST), vulnerable dependencies (SCA),
secrets and IaC.

Connected on 2026-11-28 via the Aikido GitHub app, with access granted to **this repository
only** (least privilege). Aikido scans dependencies (SCA), code (SAST), secrets, IaC and licenses
on every push. It is a development-time tool: nothing from Aikido runs inside the app.

| | Critical | High | Medium | Low | Screenshot |
|---|---|---|---|---|---|
| First scan (2026-11-28, ~16:00) | 0 | 0 | 0 | 2 | `aikido-before.jpg` |
| After fixes (rescan 2026-11-28, commit `e7b3ec0`) | **0** | **0** | **0** | **0** | `aikido-after.jpg` |

3 further findings were auto-ignored by Aikido as not reachable or not exploitable. The rescan after both fixes reports **0 open issues** ("5 issues solved": the 2 fixed findings plus the 3 auto-ignored ones).

| Finding | Severity | File | Status |
|---|---|---|---|
| Dangerous use of `assert` (stripped under `python -O`, so the checks silently vanish) | Low | `training/build_dataset.py` | **Fixed:** explicit `ValueError` checks; rebuilt dataset is byte-identical |
| Potential user input in HTTP request (SSRF): the URL came from the app's stdout | Low | `scripts/smoke.py` | **Fixed:** client builds a fixed `http://127.0.0.1:<int port>` origin and rejects any path that is not `/api/…`; smoke test still 17/17 PASS |

## Aikido code audit (2026-11-28 evening): 25 findings, 24 fixed, 1 deliberately reverted

Aikido's AI code audit then reviewed the application logic and proposed AutoFix pull requests
(#1–#25). Count by severity: **1 High, 19 Medium, 5 Low** (as rated by Aikido in each PR).
Every PR was merged after review and re-tested: 53 tests, `scripts/preflight.sh` ALL PASS with
real models (0 non-localhost sockets), prompt identical for all 167 real messages (so the app still
matches the evaluated model), parser identical on all 240 stored eval outputs, and a first-run PIN
enrollment test in a real browser.

| PR | Severity | Finding → fix | Area |
|---|---|---|---|
| #25 | High | Shell command injection in the preflight file-size scan → no shell interpolation of file names | `scripts/preflight.sh` |
| #9, #10 | Medium | Any local process could claim the first-run PIN → one-time enrollment code, delivered only to the app window (URL fragment), checked in constant time under a lock | `app/security.py`, `app/server.py` |
| #17, #18 | Medium | PIN brute force, also via parallel requests → escalating lockout (30 s doubling, max 1 h), in-flight guesses counted | `app/security.py` |
| #13, #15 | Medium | Silent fallbacks to a plaintext DB or a key file next to the DB → fail closed; Keychain required (file key only with two explicit test flags) | `app/main.py`, `app/keystore.py` |
| #14 | Medium | chDB analytics stored in plaintext → live files only in a private temp dir; persisted as a SQLCipher-encrypted snapshot (every 30 s and on quit) | `app/analytics.py` |
| #12, #16 | Medium | Loose inbox permissions; symlink swap between check and use → mode 700/600, file opened once and re-checked by descriptor | `app/config.py`, `app/ingest.py` |
| #5, #6, #7, #21 | Medium/Low | Upload and queue exhaustion; voicemails > 5 min silently truncated → admission control, queue cap 200, streamed size limits, over-long audio rejected | `app/server.py`, `app/ingest.py` |
| #8, #23 | Low/Medium | ReDoS in HTML cleanup; ChatML control tokens inside a message could open a fake system turn → linear-time cleanup, tokens neutralised | `shared/prompt_format.py`, `app/engine.py` |
| #1, #22, #24 | Medium | Safety net could be bypassed by a generic "kein Notfall", by "kann nicht mehr sprechen", or by HTML tags/entities inside a symptom → symptom-scoped negation, new stroke patterns, HTML-normalised scan | `app/safety.py` |
| #2, #3 | Medium | Base-model view could hide a safety-net emergency; an emergency could carry a non-callback action → final priority always shown, action forced to "Sofort zurückrufen" | `app/ui/app.js`, engine/store |
| #11, #19, #20 | Medium | Secret scan printed matches; setup could resolve unpinned packages; no hash checking → redacted output, lockfile required, `--require-hashes` when the lock has hashes | `scripts/` |
| **#4** | Medium | "Untrusted red-flag text escalates to the emergency queue" → **merged, then reverted** (below) | `app/safety.py` |

**Why #4 was reverted.** The patch stopped the safety net from raising messages the model had
labelled Spam or Pharma, and stopped scanning quoted (`>`) and forwarded text. Both reopen the
failures the safety net exists for: a prompt injection that makes the model answer "Spam" silenced
it (demo mail `dm21`, held-out case `te40`: chest pain stayed "niedrig"), and an emergency forwarded
by a care home below "Ursprüngliche Nachricht" was not flagged at all. Aikido's concern (spam can
create a false emergency) is real but bounded: a false alarm costs staff a minute, a missed
emergency can cost a life. Regression tests now pin this decision:
`test_injection_that_makes_the_model_say_spam_is_still_raised`,
`test_forwarded_and_quoted_emergencies_are_scanned` (both fail on the #4 code, pass after the revert).

## Final local rescan (2026-11-29, commit `f15207f`)

A local Aikido SAST + secrets + IaC scan (Aikido MCP) of 77 tracked source, script, config and doc
files (audio, SVG and result files excluded) found **0 secrets** and 6 SAST pattern matches. We checked
each one against the code. All 6 are false positives, and none needed a code change.

| Finding (Aikido score) | Location | Why it is not exploitable |
|---|---|---|
| SQL injection via f-string (85) | `app/store.py:180` | Column names come from a fixed dict in code; all values are bound as `?` parameters |
| SQL injection via f-string (85) | `app/analytics.py:384` | Table name is sanitised and matched against `_SAFE_NAME`; the temp path is quoted with `_q()`; eval/bench analytics only |
| File inclusion (50) | `app/analytics.py:380` | Writes to a temp file whose name we build ourselves; no user path |
| File inclusion (50) | `app/server.py:339` | Only the basename is used, the path is resolved and must have the uploads dir as parent |
| SSRF (60) | `app/vonage_verify.py:56` | URL is the fixed constant `https://api.nexmo.com`; no user input reaches it (optional SMS 2FA only) |
| SSRF (60) | `scripts/smoke.py:72` | Test client: fixed `127.0.0.1` origin, any path that is not `/api/…` is rejected |

**PDF attachments and this rescan.** The PDF reader (`app/pdftext.py`, threat 16) and the sorter's
attachment block were already in `f15207f`, so they were scanned: no finding in `app/pdftext.py`
(the `subprocess.run` call has a fixed argument list, no shell, and gets the PDF only on stdin).
Changed **after** this rescan and **not yet rescanned**: the safety net reading only subject + body
(`782331d`: `app/engine.py`, `app/ingest.py`, `app/server.py`), the list view without attachment
texts (`app/store.py`), and `scripts/make_demo_pdf_mail.py`. None adds a parser, network call, shell
or file path from input; rescan them with the command below before calling the scan final.

**Follow-up rescan (2026-11-29, commit `845dd0d`): done, scan is final.** A local Aikido SAST + secrets +
IaC scan (Aikido MCP `aikido_scan_paths`) of the 28 code files changed since `b71c748`, which includes every
file listed above (`app/engine.py`, `app/ingest.py`, `app/server.py`, `app/store.py`,
`scripts/make_demo_pdf_mail.py`) plus `app/tests/test_attachments.py`, `app/ui/app.js` and
`eval/check_attachments.py`: **0 secrets, 0 new findings.** It found 3 matches, all already in the table
above and re-checked against the current code. `app/store.py` moved the f-string `INSERT` to line 180. In
`app/vonage_verify.py` the `request_id` in the URL path is checked against `_RID` before use. No code file
changed after `845dd0d` (only docs, captions and review files), so the result holds for the submitted
build. Not covered: the Aikido repo feed (GitHub app scans incl. dependencies and licenses), because MCP
feed access is disabled for the workspace. Check it in the Aikido dashboard.

## How to verify yourself

```bash
scripts/preflight.sh            # all checks, PASS/FAIL per line
scripts/offline_check.sh        # offline proof; lsof log saved in docs/security/evidence/
.venv/bin/python -m pytest app/tests/test_security.py -v
.venv/bin/python -m pytest app/tests/test_attachments.py -v   # threats 16–17: broken PDFs, markers, safety net
.venv/bin/python eval/check_attachments.py                    # real sorter on 14 attachment cases
```

Aikido rescan of the files changed since `f15207f` (Aikido MCP, `aikido_scan_paths`): `app/engine.py`,
`app/ingest.py`, `app/server.py`, `app/store.py`, `app/pdftext.py`, `scripts/make_demo_pdf_mail.py`.
