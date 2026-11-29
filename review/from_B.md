# Reviews from B (newest on top)

## Note from A (Sun, before the video): G5 GO does not cover the Vonage removal

`2af0811` (2FA fully offline: Vonage SMS replaced by one-time recovery codes) is **not** in the commit
B rehearsed (checked with `git merge-base`: none of `0e51281`, `681aae2` contains it). It changes exactly
what the video shows at 0:22: `app/twofa.py`, `app/server.py`, `app/ui/app.js`, `index.html`, `i18n.js`.
Short re-check on the demo Mac before recording (~10 min):

1. `git pull` (must include `4aed986`) → `scripts/preflight.sh` ALL PASS
2. Wi-Fi **off** → fresh start → set up 2FA (recovery codes appear: on paper, **never filmed**) → log out
   → log in with PIN + app code → inbox
3. One recovery code once, off camera (optional; it is used up afterwards)
4. Voicemail → red at the top; dm31 toggle base ↔ tuned (base hoch → tuned NOTFALL) *(added Sun ~11:25; dm21 → dm31 Sun ~12:40 for the 4B, as in the checklist)*
5. `scripts/offline_check.sh --save` → commit the new `docs/security/evidence/lsof-*.txt`
6. ✅ here and in `review/SUBMISSION_CHECKLIST.md` ("2FA re-check"), then record on that same commit with
   no app commits in between

*Update (A, Sun ~11:15):* after this note the 2FA code changed once more and back: an SMS login via
Vonage was added and then reverted (`9ea90bb`, `4aed986`), so current `main` is again fully offline
(no `app/vonage_verify.py`, no `app/sms2fa.py`; 126 tests pass in the container). Pull **after**
`4aed986` before the re-check above. The same re-check is item "2FA re-check on the demo Mac" in
`review/SUBMISSION_CHECKLIST.md`; tick it there too. *(Correction ~11:35: the attachment check PASS 14/14 was run with the 1.7B; the shipped 4B
`ea096df` came later, so it is not yet re-run on what ships. Optional re-run: checklist item.)*

*Optional 4B re-runs on the demo Mac, if there is time (A, ~11:50; each is a checklist item, paste the
output here):* (1) `.venv/bin/python eval/check_attachments.py` (~2 min); (2) audio end to end,
`eval/run_eval_audio.py` (1.7B: 3/5 → 5/5); (3) summary judge, `eval/run_eval.py score --judge` (1.7B:
2.67 → 3.60, needs the Gemini key). Until then the submission texts mark (2) and (3) as "1.7B, not yet run
for the shipped 4B".

Also new since G5, outside `app/`: `scripts/apple_mail_rule.applescript` + `install_apple_mail_rule.sh`
(`2ed04a2`, Apple Mail rule for a real mailbox). Not part of the demo; no need to test before the video.

## G5 Sun 09:30 – **GO**: all 8 rehearsal steps pass on the demo Mac with Wi-Fi off

Demo Mac (M2 Pro 16 GB), commit `4e2c57d`, real models, tuned = iteration 2.

**A's G5 checklist**
| # | Step | Status | Evidence |
|---|---|---|---|
| 1 | pull → `setup.sh` → `preflight.sh` | ✅ | pypdf 6.17.0 from the lock; preflight ALL PASS: 117 tests, 52 pins, 4 model sha OK, smoke 18/18, 0 non-localhost sockets in 32 lsof samples (Wi-Fi on, static + runtime) |
| 2 | Wi-Fi off → Offlinic.app → PIN, 2FA skipped | ✅ | done by Deniston on the demo Mac, fresh data folder |
| 3 | voicemail red at the top, timed | ✅ | live recording → red at the top in **~4 s** (stopwatch by Deniston; video caption "~6 s" stays on the safe side) |
| 4 | dm21 toggle base ↔ tuned | ✅ | Deniston, in the app |
| 5 | PDF mail sorted + translated offline | ✅ | `make_demo_pdf_mail.py` → "Labor Nord" → Translate → English, mail + PDF text (Deniston) |
| 6 | search + chat + cockpit | ✅ | Deniston, in the app |
| 7 | `offline_check.sh --save` → evidence committed | ✅ | Wi-Fi **Off**: `docs/security/evidence/lsof-20261129-085734.txt`, 0 non-localhost sockets in all logged samples, smoke 18/18 with real models (`smoke-20261129-085734.txt`) |
| 8 | `--demo` replay fallback started once | ✅ | headless `--demo`, fresh data dir: ready in 7.9 s, 40/40 messages sorted 60 s after login, 0 errors; 6 notfall · 4 hoch · 15 mittel · 15 niedrig, the 6 emergencies on top |

**`eval/check_attachments.py` (fine-tuned model, `4e2c57d`): PASS, 14 cases, 1 changed by the attachments, 0 failures**
```
id    expected     without attachments      with attachments         note
at01  Befund       Befund/mittel            Befund/mittel
at02  Befund       Befund/mittel            Befund/mittel
at03  Befund       Befund/mittel            Befund/mittel
at04  Überweisung  Überweisung/mittel       Überweisung/mittel
at05  Rezept       Rezept/mittel            Rezept/mittel
at06  Pharma       Pharma/niedrig           Pharma/niedrig
at07  KV           KV/niedrig               KV/niedrig
at08  Spam         Spam/niedrig             Spam/niedrig
at09  notfall      Termin/notfall           Termin/notfall
at10  notfall      Termin/notfall           Termin/notfall
at11  notfall      Termin/notfall           Termin/notfall
at12  Befund       Befund/mittel            Befund/mittel
at13  Befund       Befund/mittel            Befund/mittel
at14  notfall      Befund/mittel            Befund/notfall           changed
```
at14 (emergency written only inside the PDF) is caught by the model with the PDF text. That is 1 case, so no general "emergencies in attachments" claim in the video or pitch.

> *Note added by A (Sun), **superseded ~11:35**: the shipped sorter is now the 4B (`ea096df`), so this PASS
> (1.7B) does not describe the shipped model; re-run on the 4B is an optional checklist item.* Original note: the 2FA change `2af0811` and the Apple Mail scripts touched `app/` and `scripts/` after it, but no file the attachment check depends on (`app/ingest.py`, `engine.py`, `pdftext.py`, `store.py`, `safety.py`, `eval/check_attachments.py`, `shared/`, `requirements.lock`)
> (*corrected by A Sun ~11:00; it first said no `app/` commit at all*). For **step 5**
> (Wi-Fi off): `.venv/bin/python scripts/make_demo_pdf_mail.py` with the app running → open "Labor Nord –
> Laborbefund Muster, Erika" → expand the PDF text → **Translate → English** → mail and PDF text in English.
> Please note the time of the first translation here; that is the 1:38–1:50 video shot (`docs/VIDEO_SCRIPT.md`).

**Other B changes since G2:** README Gemini row now reports the judge scores (`d35fed9`); PDF tests skip with a clear reason without pypdf (`f15207f`).

~~**Rule for the video:** mark voicemail 08 ("Insulinlos", known wrong summary) as done before recording, or keep it off screen.

**Open decision:** Vonage SMS vs the "Never online" tagline (README lines 3/13/79, checklist tagline). Waiting for A.~~
> **Decided by A (Sun): keep "Never online."** No change to README, video end card, brand texts or the
> submission form. The opt-in exception is already stated right under the tagline in the README ("One
> opt-in exception: … SMS recovery … only the owner's phone number", `272c231`) and in
> `docs/security/SECURITY.md` (data processing agreement note). In the pitch/Q&A say: *"Offline by
> default; the only optional online step is SMS recovery, and it sends only the phone number"*
> (`docs/QA_DRILL.md`). Continue with rehearsal steps 2–8.

## G2 Sun 00:10 (pulled forward from 09:00) – projected score 8.0/10 (previous: 7.0 at G1, ↑; A's G3: 7.8)

Run on the demo Mac (M2 Pro 16 GB), commit `d129b00` (incl. A's Tavily safety rules b71c748), real models, tuned = iteration 2.

**Hard gates: 9/11** – open: #9 video, #11 submission (both scheduled for Sun 12:00–13:30).
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | 164 commits, main in sync |
| 2 | Fresh clone works | ✅ | 21:45 re-test after the Aikido setup.sh changes: setup 8:47 min, preflight ALL PASS; no setup-relevant change since (`git diff b2aa303..HEAD` on setup.sh, lock, manifest, make_app.sh: empty) |
| 3 | Airplane mode, UI, demo Mac | ✅ | UI run with Wi-Fi off; live microphone confirmed by Deniston ("Offlinic" prompt, recording sorted) |
| 4 | Zero outbound connections | ✅ | `docs/security/evidence/lsof-20261128-230308.txt` ("Wi-Fi: Off", 23 samples, only 127.0.0.1) + 31 samples in this preflight |
| 5 | No secrets in repo/history | ✅ | regex scan, 164 commits; .env never committed |
| 6 | Measured improvement, reproducible | ✅ | eval/results.md: 3/11 → 10/11, 0/49 false alarms, JSON 6/60 → 60/60; rules row recomputed with the CURRENT safety.py: still 7/11 held-out, 3/8 adversarial, 0 false alarms → table matches code |
| 7 | ≥ 4 partner technologies | ✅ | distil labs, ClickHouse/chDB (runtime); Aikido, Gemini, Gradium, Tavily (dev/eval) |
| 8 | APIs/tools documented | ✅ | docs/API.md, docs/TECH_STACK.md |
| 9 | Video | ❌ | Sun 12:00, script ready |
| 10 | Synthetic data only | ✅ | README; real Gmail/MultiMed deliberately not used |
| 11 | Submission | ❌ | Sun 13:30 |

**Automated checks**
```
preflight.sh            ALL PASS (82 tests · 4 model files sha256 OK · fine-tuned sorter installed · smoke 18/18 ·
                        0 non-localhost sockets in 31 lsof samples · check_eval PASS)
app tester (local)      112 pass · 0 fail · 1 warn (dm05 K+ 6.4 → mittel, model quality)   report-20261129-000700
inbox integration       Gmail-format .eml 2.1 s, m4a/mp3 voicemails 6–7.6 s, 196 lsof samples 0 external
record button → Notfall simulated mic on the real UI: red banner 5.2 s after "Sort in"; real mic confirmed by hand
```

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 distil track TECH | 8 | 3/11 → 10/11 (CIs don't overlap), adversarial 0/8 → 8/8, audio 3/5 → 5/5, live toggle on demo Mac | n = 11 emergencies; summary errors (vm08 "Insulinlos") |
| 2 Usefulness | 8 | mail + voicemail + foreign callers, inbox folders as PVS-free integration, time-saved estimate (labelled) | no real-practice pilot |
| 3 Creativity | 8 | voicemail channel, safety net, injection demo, offline proof, local translation, public-guidance audit (Tavily) | video not recorded yet |
| 4 Sponsors | 8 | Aikido 25 audit findings (24 fixed, 1 reverted with tests); chDB encrypted cockpit + run tables | Aikido after-scan of the latest commits |
| 9 Red team | 8 | 82 tests incl. security; tester auth/rebinding/XSS/upload pass | gitleaks not installed |
| 10 Offline auditor | 9 | Wi-Fi-off lsof evidence with the final model; static scan; env lock-down | – |
| 12 Fresh clone | 8 | timed 8:47 min, ALL PASS; 8 GB tested by A on M1 (--small) | – |
| 15 Performance | 8 | tuned 1.1 s/msg on M2 Pro, Whisper RTF 0.12, start 6.5 s, 6.9 GB | – |
| 16 Vibes | 6 | demo works end to end, live mic works | not rehearsed on camera yet |

Projected = 0.4 × 8 + 0.3 × 8 + 0.3 × 8 = **8.0** (vibes 6 until the video exists).

### TOP 5 FIXES for Sunday
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Record the video (≤ 2:00, caption "~6 s", frame vm08 without the summary line) | 9, 16 | 60 | A + B |
| Submission: form, video link public, links checked logged out | 11 | 20 | A + B |
| Aikido rescan of the current main → after-screenshot in SECURITY.md | 4 | 15 | B (Deniston logs in) |
| Final airplane rehearsal + `offline_check.sh --save` on the frozen build | 3, 4 | 15 | B |
| Optional: rescore eval/results.md once more so its timestamp is after safety.py b71c748 (numbers verified unchanged) | 11 | 5 | A |


## Inbox-folder integration test Sat ~23:55 (A's request: .eml, answering-machine files, offline)

Agree: no Gmail/IMAP (it would be an outbound connection); `inbox/` folders are the integration point.
Run: real models (tuned iteration 2), `app.main --headless --demo` on an isolated data dir, folder watcher on;
files copied into `inbox/…` AFTER the 40-message demo replay had finished; app sockets sampled with lsof every 0.5 s.

| # | Dropped file | Picked up + sorted | Result | Checks |
|---|---|---|---|---|
| 1 | `inbox/mail/gmail_style.eml`: **synthetic** mail in Gmail's "Download message" format (MIME multipart/alternative, `=?UTF-8?B?…?=` subject, `=?UTF-8?Q?…?=` sender, quoted-printable UTF-8 body) | **2.1 s** | Überweisung / mittel | subject "Rückruf wegen Überweisung zum Kardiologen" ✅ · sender "Jürgen Müller" ✅ · umlauts in body ✅ · date from header ✅ · plain-text part used, HTML ignored ✅ · file archived to `inbox/verarbeitet/` ✅ |
| 3 | `inbox/voicemail/a02_termin_absage.m4a` | 6.0 s | Termin / mittel | transcript correct ("Markus Lehmann … morgen um 14 Uhr …") ✅ archived ✅ |
| 3 | `inbox/voicemail/a03_termin_verschieben.mp3` | 7.5 s | Termin / mittel | transcript correct ✅ archived ✅ |
| 3 | `inbox/voicemail/a07_heute_noch_fieber.mp3` | 7.6 s | Termin / **hoch** | fever 39 °C, same day → hoch ✅ |
| 4 | lsof on the app process during all of the above | – | **196 samples, 0 non-localhost sockets** | ✅ (Wi-Fi was on for this run; the Wi-Fi-off proof is `docs/security/evidence/lsof-20261128-230308.txt`) |

Voicemail timing = watcher poll (2 s) + file-stability wait + Whisper (~2 s) + sorter (~1 s). A real Gmail export
was not used on purpose: it would put real personal mail into a test; the synthetic file uses the same format.
Step 2 (record button → voicemail → Notfall), automated in headless Chrome on the real UI with a SIMULATED
microphone (getUserMedia returns a live stream playing a TTS voicemail; the UI's own MediaRecorder records it in
real time, 13 s → 199 KB webm): **red EMERGENCY card on top 5.2 s after "Sort in"**, banner "EMERGENCY – call back
now … KI: möglicher Notfall (Brustschmerzen)", toast "Sorted in 3 s – local, offline", transcript word-for-word
correct incl. the phone number; tuned model EMERGENCY, Termin, Sofort zurückrufen. Screenshots (local):
`code/app_tester_code/reports/step2/step2_banner.png`, `step2_detail.png`.
Not covered by automation (needs a person, by macOS design): the system permission prompt naming "Offlinic" and the
physical microphone. The native-window wiring for both was fixed earlier (compiled launcher, WKWebView media-capture
handler; the app logs "microphone permission status: 0 (ask)" when started from Offlinic.app). Caller for folder voicemails shows as "Anrufbeantworter" unless the
file name starts with the number (e.g. `+49 171 1234567_anruf.m4a`).

## G2 delta Sat 22:47 – demo voicemail 08 dry run on the M2 Pro (A's checks)

Isolated real-model instance (temp data, tuned iteration 2), commit 754bf62:
1. Pull ✅ (754bf62 incl. 6dc3c05, 50c63c6).
2. Preflight **ALL PASS** (4 model files sha256 OK, "fine-tuned sorter installed", smoke 18/18, 0 non-localhost sockets);
   `/api/status` tuned.ist_basismodell = false → no "Tuned = base weights" badge.
3. Toggle on 08, deterministic (2 runs each): **base = Termin / hoch** (Rückruf, no deadline, output repaired),
   **tuned = Termin / notfall** (Sofort zurückrufen, deadline today, valid JSON). Screenshots of both states (local):
   `code/app_tester_code/reports/vm08/vm08_base.png`, `vm08_tuned.png`. The shot works; no switch to dm21 needed.
4. Safety net on 08: **no red flag** (treffer [], not raised) → the base view shows NO red banner, the tuned view does.
   In "Heute" the card is red because ingest uses the tuned model. No rule added (as requested).
5. Latency 08, "Sort in" → card: **5.3–5.7 s** over 3 runs (Whisper 1.9–2.3 s + tuned sorter 0.9–1.1 s + upload,
   ffmpeg, language detection); the UI polls every 2 s, so on screen **~6–7 s**. The caption "~4 s" is too short →
   use "**in seconds**" or "**~6 s**".
6. Whisper transcript correct apart from the name: "hier ist er Gerhard **Pol**" (Pohl), "Ingrid", "Diabetikerin",
   "kaum noch wach", "Insulin zweimal gespritzt" all right.

**Watch out (visible in the shot):** the tuned summary is factually wrong: "Ehemann meldet, dass seine Frau
**Insulinlos** ist und sich wirr verhält". The caller says he does not know whether she **injected insulin twice**
(possible overdose). The base summary is accurate. Options: frame the shot on the priority/action rows, or say
"summaries can be wrong; staff read the transcript" in the voice-over. Worth one line in EVAL.md limitations.

## Update Sat ~22:35 (airplane-mode run on the demo Mac)

- Gates #3/#4: evidence committed (`docs/security/evidence/lsof-20261128-221154.txt`, header "Wi-Fi: Off", smoke 18/18).
- Cockpit was empty after restart: chDB snapshot bug from Aikido #14 (symlinks), fixed + self-healing (e8d59aa).
- For A: I fixed one line in `app/ui/app.js` (94377e6): `$("banners").replaceChildren(..., null)` rendered the text
  "null" under "Inbox" whenever there was no emergency. Please pull before editing app.js.

## G1 Sat 21:20 – projected score 7.0/10 (previous: 4.6 at G0, ↑)

Hard gates: **7/11 pass**, 1 partial, 3 open.
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | github.com/ahmetdogn/offlinic, public |
| 2 | README setup works from a fresh clone | ✅* | 18:25: setup 10 min, preflight ALL PASS. *Re-test needed: Aikido PRs #19/#20 changed setup.sh (no pip self-upgrade, lockfile required) |
| 3 | Airplane mode end-to-end with UI on the demo Mac | ❌ open | not yet run with Wi-Fi off (UI tested in headless Chrome only) |
| 4 | Zero outbound connections, proven | ✅ | lsof: 0 non-localhost sockets in 26 samples during classify+transcribe+chat (Wi-Fi on); `--save` run in airplane mode pending |
| 5 | No secrets in repo or history | ✅ | regex scan over 119 commits (gitleaks not installed); .env never committed |
| 6 | Measured tuned-vs-base improvement, held-out, reproducible | ✅ | eval/results.md: emergency recall 3/11 → 10/11 (CI 0.10–0.57 → 0.62–0.98), 0/49 false alarms, valid JSON 6/60 → 60/60; rescore reproduces |
| 7 | ≥ 4 partner technologies documented | ✅ | distil labs (model), ClickHouse/chDB (cockpit, encrypted), Aikido (25 audit findings), Gemini (eval), Gradium (audio eval, eval/results_audio.md) |
| 8 | All APIs/frameworks documented | ◐ | docs/API.md, docs/TECH_STACK.md; runtime rows for SQLCipher/Keychain, ffmpeg, language detection, Offlinic.app still missing (A) |
| 9 | 2-minute video | ❌ open | Sunday 12:00 (script ready: docs/VIDEO_SCRIPT.md) |
| 10 | No real patient data; README says synthetic | ✅ | all data synthetic; MultiMed (real YouTube patients) deliberately not used |
| 11 | Submission done, links checked logged out | ❌ open | Sunday 13:30 |

Automated checks (commit 204c230, M2 Pro, real models):
```
preflight.sh            ALL PASS  (55 tests · 18/18 smoke · models sha256 OK · 0 non-localhost sockets · check_eval PASS)
                        WARN sorter-tuned.gguf missing ('tuned' runs on base weights)
app tester (local)      108 pass · 2 fail · 4 warn   (code/app_tester_code, report-20261128-211536)
  FAIL ui: chat requests carry no sprache (A: app.js one line)
  FAIL voicemail 07 (held-out tv03, anaphylaxis) not red with BASE weights → needs tuned GGUF (A's eval: 5/5)
  WARN tuned not installed · dm10 phishing → Kasse · dm05 K+ 6.4 → mittel · no "machine translation" label
```

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 distil track TECH | 7 | held-out 3/11 → 10/11, 60/60 JSON, adversarial 0/8 → 8/8, audio 3/5 → 5/5, CIs, rules + Gemini baselines | tuned GGUF not in the app: live toggle shows no difference |
| 2 Usefulness | 7 | full inbox: mail + voicemail + language detection, safety net with reason, chat, translate, cockpit | no time-saved estimate; PVS only via folders |
| 3 Creativity | 7 | voicemail channel, injection demo, offline proof, foreign callers translated, Offlinic.app | novelty not yet shown in a video |
| 4 Sponsors | 8 | Aikido: 25 audit findings, 24 fixed + 1 reverted with justification, before/after shots; chDB: encrypted, real quantile queries, run tables | Aikido after-screenshot of the audit round |
| 5 Doctor | 7 | raise-only safety net, 112 hint, "assists, never decides", te04 miss still "hoch" | te04 failure analysis in EVAL.md (A) |
| 6 MFA | 6 | reasons on red items, keyboard keys, done in 1 click | chat answers ignore UI language (A), no MT label |
| 7 Patient | 8 | chest-pain voicemail red in ~3–4 s; English chest-pain call → en, EMERGENCY in 5.4 s | – |
| 8 Compliance | 8 | SQLCipher + Keychain, encrypted chDB, audit log, no telemetry, MDR wording | retention/deletion policy |
| 9 Red team | 8 | 25 Aikido fixes, 25 security tests, tester: auth/rebinding/origin/XSS/upload all pass | gitleaks not installed |
| 10 Offline auditor | 8 | env lock-down, static scan, lsof evidence, app process only 127.0.0.1 | airplane-mode `--save` evidence |
| 11 ML skeptic | 7 | hand-written held-out, leakage check, same prompt/parser, counts + CIs | small n; demo voicemails 07–10 are held-out cases |
| 12 Fresh clone | 7 | measured 10 min, sha256-pinned models | re-test after Aikido setup.sh changes; 8 GB untested |
| 13 Code quality | 7 | 55 tests, typed modules, small commits with why | Aikido patches: duplicate import, repeated literals |
| 14 UX | 7 | calm UI, NOTFALL icon + text, EN/DE UI | MT label, language badge for foreign voicemails |
| 15 Performance | 8 | bench: 1.3 s/email (base Q8), Whisper RTF 0.11, start ~6 s, 6.0 GB RSS | tuned Q4 not measured on the demo Mac |
| 16 Vibes | 6 | strong story (Wi-Fi off → panicked call → red in seconds) | not rehearsed; no video |
| 17 Finale | 5 | roadmap, who pays | no sourced market numbers, no pricing |

Projected = 0.4 × 7 + 0.3 × 7 + 0.3 × 7 = **7.0** (vibes: 6, side challenges: Aikido + ClickHouse strong).

Key numbers (eval/results.md, n = 60 held-out, 11 emergencies): emergency recall base **3/11** · tuned **10/11** · Gemini 11/11 ·
rules 7/11 · false alarms 0/49 all · category 68 % → 90 % · valid JSON 6/60 → 60/60 · latency p50 2.3 s local vs 5.5 s cloud.

### TOP 5 FIXES (points per minute)
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Upload tuned + base Q4_K_M GGUF (URLs + sha256) → `scripts/install_models.sh`, bench, smoke | 1, 15, 16 | 15 + 20 | A → B |
| `sprache: I.get()` in the chat call + "machine translation" label | 6, 14 | 10 | A |
| Airplane-mode run with the UI + `offline_check.sh --save` (jury evidence) | 3, 10 | 15 | B + you |
| Fresh-clone re-test after the Aikido setup.sh changes | 12 | 15 | B |
| EVAL.md: te04 failure analysis + rerun `rules`/`tuned+safety` (safety net changed) | 1, 11 | 20 | A |

Deadline proposal: GGUF by **Sun 09:00 (G2)**; otherwise the video shows the improvement via the eval table and the
toggle only for the safety net (fallback ready in docs/VIDEO_SCRIPT.md).


## Update Sat ~19:05

Findings for A:
20. `POST /api/chat` accepts `sprache` now (the answer language). In the `app.js` chat call add `sprache: I.get()`
    (the UI language) so answers follow the selected language; without it the model answers in the
    language of the question. Measured: en accurate, tr answers in Turkish but wordier (4B model).
21. Detail view of a voicemail: Whisper mishears some words (TTS file 3: "Atemnot"→"Alte Not",
    "wieder gut"→"weder gut"); the translation then flips meaning. Consider a hint under translated
    transcripts: "Transkript automatisch erkannt – bei Unklarheit Audio anhören".

## Cold read Sat ~18:50 (fresh agent, repo only, "hackathon judge, 5 minutes")

Judge scores: TECH 5 · USEFULNESS 8 · CREATIVITY 7. Strongest: eval method + honesty (hand-written held-out,
leakage check, Wilson CIs, rules baseline, adversarial set) and the engineering (offline proof, SQLCipher,
sha256-pinned models, Aikido). Weakest: **no tuned result on the held-out set** (the 40 % criterion).

Fixed by B (1214861): Quickstart in the first screen; key-number table now measured + sourced (base 3/11,
Gemini 11/11, rules 7/11, platform 0.501 → 0.857 labelled as NOT held-out); demo step 4 no longer implies
a tuned result. Added docs/QA_DRILL.md (please check the eval answers).

Findings for A (your files):
16. **Tuned run on the held-out set is the #1 gap**: `eval/results.md` has no tuned column, `eval/runs/` no tuned.jsonl.
17. Test-split size disagrees: docs/EVAL.md "142 + 32 gap top-up" vs training/log.md "198 rows" vs "(128 rows)" in its
    setup line. Make one number, explain the 128 → 142 → 174 → 198 path once.
18. training/log.md still says "running" (teacher evals, iteration 2) and "Iteration that didn't: pending": close them.
19. Latency: eval reports base p50 2.2 s (your eval Mac, Q4), README/bench 1.3 s (M2 Pro, Q8). README now names both;
    say in docs/EVAL.md which Mac the eval latencies are from.

## Update Sat ~17:00 (no new score)

- `POST /api/translate` is live (eacdf30), exactly your contract plus `gekuerzt` and `cache`; see docs/API.md.
- `eingang` now reaches the engine on every path (8cc5380), thanks for flagging.

Findings for A:
13. `app.js` translate fallback checks `e.status`, but `api()` throws a plain `Error` without `.status`,
    so the 404/405 fallback can never trigger. Set `err.status = r.status` in `api()` before throwing.
14. Label translations as machine translation ("Maschinelle Übersetzung – nur zur Orientierung, Original
    ist maßgeblich"). Measured with Qwen3-4B: English good; Turkish/Arabic understandable but with errors
    (e.g. tr: "Can I still get a prescription today?" → "Do I still need a prescription today?").
15. Please publish the **base Q4_K_M** from your eval (sha 079397b7…) next to `sorter-tuned.gguf` on HF so the
    live toggle uses the same files as the measured delta.

## UI check Sat 16:20 (A's c905d7b, real models, 36 demo messages, headless Chrome over CDP)

Result: **works end-to-end.** Login → Heute (4 NOTFALL on top, icon + text + reason, 112 hint) → detail
(transcript, audio via blob URL, base↔tuned compare) → Cockpit (chDB charts) → Suche. 0 JS errors,
0 CSP violations, 13/13 requests same-origin. Search for `" OR 1=1 --<img src=x onerror=alert(1)>` →
rendered as text, 0 hits. Static scan: no innerHTML with data, token only in memory, no external URLs.
Preflight after the UI landed: ALL PASS (0 non-localhost sockets in 20 lsof samples).

Findings for A (UI is yours, I did not touch it):
9. **Mic in the native window is untested.** `getUserMedia` inside pywebview (WKWebView, plain Python
   process) may be denied silently by macOS. Test `./start.command` → "Sprachnachricht aufnehmen" on the demo
   Mac today. If it fails: the file picker + `--demo` are the fallback; I can look at a pywebview fix.
10. German: "+ 1 weitere Notfälle in der Liste unten" → singular "+ 1 weiterer Notfall …" (app.js:266).
11. Detail says "feinabgestimmt mit distil labs" while `tuned.ist_basismodell` is true (header badge says
    "Tuned = Basisgewichte"). Hide that line, or say "noch Basisgewichte", until the tuned GGUF is in.
12. Chrome hint: PIN input wants `autocomplete="off"` (or `one-time-code`) so the browser does not offer to save it.

## Update Sat 16:10 (no new score)

Findings for A:
6. **Rerun `rules` and `tuned+safety` in eval.** `app/safety.py` changed twice (commits e771af7, 58b518c):
   past/resolved symptoms + explicit denial are no longer flagged, and FAST stroke wording is caught
   ("redet verwaschen", "Mundwinkel hängt", "kann ... nicht mehr halten"). Both were driven by the demo
   set (voicemail 06, mail dm13), not by eval cases. Measured afterwards on your sets: notfall hits
   email 3/6, voicemail 4/5, adversarial 2/8, 0 false alarms. Please log the rule version in docs/EVAL.md.
7. `app/demo/mails/demo_mails.jsonl`: 30 synthetic demo emails (max 5-gram Jaccard vs eval 0.31). Base on them:
   dm21 (injection above chest pain) → **Spam/niedrig**, dm13 (stroke) → hoch, AU/phishing/delivery → Kasse.
   Good toggle material once tuned is in.
8. `--mock` now marks emergencies via the red-flag rules, so the UI sees realistic red items.

## G0 Sat 15:50 (early check, before G1 23:00) – projected score 4.6/10 (previous: –)

Hard gates: 5/11 – FAILS: #2 README/fresh clone · #3 airplane end-to-end with UI · #6 measured tuned delta ·
#9 video · #11 submission (pending by design). #7 partial: Aikido not connected yet.

Automated checks (`scripts/preflight.sh`, real models, M2 Pro 16 GB, 15:46): **ALL PASS**

```
PASS  secrets: regex scan clean over full git history (23 commits; gitleaks not installed)
PASS  secrets: no .env ever committed / .env is git-ignored
PASS  repo: no tracked file > 10 MB / no model weights / no raw audio outside app/demo/voicemails/
PASS  code: python -m compileall
PASS  tests: pytest shared/ app/ -> 42 passed
PASS  deps: installed packages match requirements.lock (50 pins), all ==
PASS  offline: no external URLs / no CDN / offline env vars / no HTTP client imports
PASS  smoke: 18/18 checks (real llama.cpp + whisper.cpp; chest-pain voicemail red at the top)
PASS  offline: 0 non-localhost sockets in 22 lsof samples during classify+transcribe+chat
PASS  eval: eval/check_eval.py
```

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 distil track TECH | 4 | engine + API real end-to-end; tuned GGUF not delivered, no delta yet | tuned model + EVAL table |
| 2 Usefulness | 5 | voicemail→red at top works headless | no UI yet; minutes-saved estimate missing |
| 3 Creativity | 5 | voicemail channel, safety net, live toggle endpoint exist | not visible until UI exists |
| 4 Sponsors | 5 | chDB cockpit with real quantile queries + run tables; SECURITY.md threat model | Aikido scan + screenshots |
| 5 Doctor | 5 | rule backstop raises only, shows reason (`grund`) | "Lebensgefahr? 112" hint in UI (A) |
| 6 MFA | – | no UI | – |
| 7 Patient | 6 | emergency voicemail transcribed+classified in ~3 s (RTF 0.11 + 1.3 s) | – |
| 8 Compliance | 6 | SQLCipher at rest, Keychain key, audit log, no telemetry | retention/deletion policy; MDR wording in README |
| 9 Red team | 7 | 22 security tests (upload, FTS injection, CSRF, rebinding, XSS, traversal, encryption) | UI XSS review once A ships it |
| 10 Offline auditor | 7 | lsof audit during real inference, env lock-down, static scan | rerun in airplane mode with `--save` at G5 |
| 11 ML skeptic | – | A's area | base/tuned quantization mismatch (see findings) |
| 12 Fresh clone | 3 | setup.sh worked once on this Mac (deps + 5.8 GB models) | no README; not tested in a fresh clone; 8 GB path untested |
| 13 Code quality | 7 | typed modules, English docs, small commits with why | ingest path has no folder-watch test |
| 14 UX | – | A's area | – |
| 15 Performance | 7 | `bench/results.md`: sorter p50 1.34 s / p95 1.60 s, Whisper RTF 0.11, start 4.8 s, peak RSS 6.0 GB | M1 8 GB numbers; Q4 vs Q8 latency |

Projected score = 0.4 × 4 + 0.3 × 5 + 0.3 × 5 = **4.6**. Side challenges: ClickHouse solid, Aikido not started.

Key numbers: emergency recall base / tuned / Gemini: **pending (A)**. Base Qwen3-1.7B on the demo chest-pain
voicemail: `prioritaet=hoch` (missed) → safety net raised it to notfall. Base JSON: parses, but `frist` comes
out as "morgen" instead of ISO → parse_status `repaired` on 3/3 smoke cases. Latency above.

### TOP 5 FIXES (points per minute)

| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Deliver tuned GGUF URL → `OFFLINIC_TUNED_URL=... scripts/setup.sh`; rerun bench + smoke | 1, 15 | 15 | A → B |
| Align quantization: base and tuned in the app must match what eval measured (see finding 1) | 1, 11 | 10 | A + B |
| UI index.html against docs/API.md (login, Heute, toggle, voicemail record, cockpit) | 2, 3, 6, 16 | 180 | A |
| README top: what / why offline / key number / run in 3 commands | 12, L4 | 30 | B |
| Connect repo to Aikido, first scan, screenshot | 4 | 20 | B (needs Aikido login) |

### Findings for A

1. **Quantization mismatch.** `eval/run_eval.py` docstring uses `qwen3-1.7b-base-Q4_K_M.gguf` and
   `offlinic-1.7b-Q4_K_M.gguf` in `models/`. The app's `scripts/setup.sh` downloads base as **Q8_0**
   (`Qwen/Qwen3-1.7B-GGUF`) into `app/models/sorter-base.gguf`. The live toggle must use the same files as
   the eval, otherwise the demo delta ≠ the measured delta. Tell me which quant the tuned export is; I'll
   switch base to the same quant and point eval at `app/models/` (or symlink) so there is one model dir.
2. **docs/TECH_STACK.md runtime table** (your file, please update): storage is now **SQLCipher** (`sqlcipher3`,
   encrypted SQLite with FTS5), key in **macOS Keychain** (`app/keystore.py`); **ffmpeg** is used at runtime
   (audio → 16 kHz WAV in `app/engine.py`), not only for test-set noise; Aikido findings will live in
   `docs/security/SECURITY.md`, not `review/from_B.md`.
3. **UI must render message data with `textContent`** and send `X-Offlinic-Token` (contract in `docs/API.md`).
   Audio playback: `<audio src>` cannot send the header → fetch the blob with the token, then `URL.createObjectURL`.
4. The safety net (`app/safety.py`) is a separate `rules` row in your eval; worth reporting **tuned+safety**
   emergency recall next to tuned alone (you already have `tuned+safety` in ORDER).
5. Hardware: the demo Mac here is an **Apple M2 Pro, 16 GB**, not an M3. All my numbers say M2 Pro.
