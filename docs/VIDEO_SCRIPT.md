# Offlinic – 2-minute video script

Recorded on the demo Mac (M2 Pro), screen + voice-over, **≤ 2:00**. Rules from the review plan:
open with the problem (not the logo), Wi-Fi visibly off, live base↔tuned toggle, eval table on
screen, key number visible ≥ 3 s, English captions for every German moment.

Numbers below are from `eval/results.md` (Sat 21:20, distil labs iteration 2). Never say a number
that is not in `eval/results.md` or `bench/results.md`.

## Setup before recording (10 min)

- [ ] `scripts/preflight.sh` → ALL PASS with the tuned model installed (no "Tuned = base weights" badge)
- [ ] Fresh demo inbox: quit the app, `mv var var.bak` (keeps the real data), `./start.command --demo`, PIN, wait until the queue is empty
- [ ] UI language **English** (messages stay German: that is the point); light theme; window full screen
- [ ] **Wi-Fi off** (menu bar visible), Do Not Disturb on, Dock auto-hide, close all other windows
- [ ] Terminal ready with `scripts/offline_check.sh` typed (font size 18+)
- [ ] Mic test: record 2 s, check the timer counts. Fallback file: `~/Desktop/offlinic-testaudio/1_notfall_schlaganfall.wav`
- [ ] Eval table open in a second window: `eval/results.md` (or the slide A prepares)
- [ ] **Dry run of the toggle on voicemail 08 on the M2 Pro** (it was measured on the M1): base must show `hoch`, tuned `notfall`. If base also says `notfall` here, use the injection mail dm21 (base Spam / niedrig → tuned Termin / notfall, seen on the M2 Pro) and change the voice-over
- [ ] The toggle shows the **model's own** priority. If someone added a safety-net rule that fires on 08 ("kaum noch wach"), the card in **Today** is red for both models anyway: show the toggle panel, not the list

## Shot list

| Time | Screen | Voice-over (English) | Caption / on-screen text |
|---|---|---|---|
| 0:00–0:12 | Answering machine icon + a full German inbox (static frame of the app, blurred) | "Every morning a German GP practice wakes up to dozens of voicemails and emails. One of them might be a heart attack. And by law, none of them may go to a cloud AI." | "§ 203 German Criminal Code: medical confidentiality" |
| 0:12–0:22 | Menu bar: **Wi-Fi off**. Terminal: `scripts/offline_check.sh` → "0 non-localhost sockets" | "So Offlinic runs entirely on the practice's Mac. Wi-Fi is off. We prove it: zero outbound connections while the AI works." | "Wi-Fi off · 0 outbound connections (lsof)" |
| 0:22–0:40 | App **Today** view: emergencies in red on top, each with a reason | "Overnight mail and voicemail are already sorted: category, priority, action, deadline. Possible emergencies go to the top, in red, with the reason." | Point at "Stroke signs", "Chest pain"; caption the German summary in English |
| 0:40–1:00 | Click **Record voicemail**, speak (German): *„Hallo, hier ist Frau Becker, mein Mann hat seit einer halben Stunde Druck auf der Brust…"* → Sort in → appears red at top in seconds | "A patient calls. Whisper transcribes it locally, our model sorts it, and it's at the top in seconds." | "Transcribed + sorted on-device in ~6 s" (measured by B on the M2 Pro: 5.3–5.7 s from "Sort in" to card, ~6–7 s on screen because the UI polls every 2 s) |
| 1:00–1:20 | Open **demo voicemail 08** (caller "unbekannt", Gerhard Pohl: wife is diabetic, sweaty, confused, *„ich krieg sie kaum noch wach"*). Play 3 s of the audio. Toggle **Base model** → Termin / **hoch**. Toggle **Our model** → Termin / **NOTFALL** | "A husband calls: his diabetic wife is confused and he can barely wake her. That is a low blood sugar emergency. The untuned base model says 'high priority', so it waits in the queue. Our model, fine-tuned with distil labs, flags it as an emergency. Same model size, same prompt, same Mac." | English caption of the call: "My wife is diabetic, sweaty, talking nonsense, I can barely wake her." Then: "Base: high → Fine-tuned: EMERGENCY". Measured Sat 22:15 through the app's Engine (`review/from_A.md`, G2 addendum). 08 is a demo-only script, not a held-out test case: say "a demo call", never "a test case" |
| 1:20–1:38 | **Eval table** (held-out, hand-written set) | "On 60 hand-written messages it never saw: emergency recall goes from 3 of 11 to 10 of 11, with zero false alarms; the cloud model Gemini gets 11, and our data never leaves the device." | **Key number large, ≥ 3 s**: "Emergency recall 3/11 → 10/11 · 0 false alarms" + "n = 60 hand-written, held-out" |
| 1:38–1:50 | Detail view: **Translate** a German message into English; then **Cockpit** (chDB charts) | "Staff can translate messages locally and see the practice's week in an embedded ClickHouse cockpit." | "Local translation · ClickHouse (chDB) in-app analytics" |
| 1:50–2:00 | Logo + tagline + repo URL | "Offlinic. Your practice inbox, sorted by AI, never online." | "github.com/ahmetdogn/offlinic · distil labs · ClickHouse · Aikido · Gemini · Gradium" |

## Facts you may say (measured, with source)

| Claim | Source |
|---|---|
| 0 outbound sockets during classify, transcribe and chat | `scripts/offline_check.sh` (lsof log in `docs/security/evidence/` after `--save`) |
| fine-tuned model ~1.1 s per message (p50), Whisper 0.12 × real time, app start ~6.5 s | `bench/results.md` (M2 Pro 16 GB, fine-tuned iteration 2) |
| English voicemail → detected, transcribed in English, sorted, EMERGENCY in ~5 s | measured Sat 18:20 (commit 58f3654) |
| Aikido: 0 critical / 0 high / 0 medium / 0 low after fixes | `docs/security/SECURITY.md` |
| Messages encrypted at rest (SQLCipher, key in macOS Keychain) | `docs/security/SECURITY.md` |
| Emergency recall base → tuned, Gemini comparison | **only** from `eval/results.md` |
| Demo voicemail 08: base `hoch`, fine-tuned `notfall`; on the 4 demo voicemails 07–10 tuned 4/4, base 1/4 right | `review/from_A.md` G2 addendum (demo data, not the held-out set) |
| *Estimate, say "estimate":* ~40 min staff time saved per day (20 voicemails + 40 emails, assumptions in README) | README "Time saved per practice" |

## Do not

- Do not call it a diagnosis tool: "inbox triage", "workflow support".
- Do not claim a real-practice time saving as fact; if mentioned, say "estimate".
- Do not show the PIN, real names or anything not synthetic.

## Stage fallback (live pitch)

- Mic fails → upload `~/Desktop/offlinic-testaudio/1_notfall_schlaganfall.wav` from the same dialog.
- App/model trouble → quit, `./start.command --demo` (replays 30 emails + 10 voicemails through the real pipeline).
- Keep this script and the eval table open on a second screen.

## Fallback if the fine-tuned GGUF is not installed on the demo Mac

Check: the header badge "Tuned = base weights" is visible, or `scripts/preflight.sh` warns
"sorter-tuned.gguf missing". Then the live toggle cannot show the model difference. Change two shots:

| Time | Instead of | Show |
|---|---|---|
| 1:00–1:20 | live base ↔ tuned toggle | the injection mail: "The model was told to file this as spam. Our always-on safety net still flags chest pain, so it stays red." (toggle not used) |
| 1:20–1:38 | — | the eval table with the measured result of the fine-tuned model: emergency recall 3/11 → 10/11, 0 false alarms, valid JSON 6/60 → 60/60 (eval/results.md) |

Say "measured on our held-out set" for the fine-tuned numbers; never imply the live app ran the fine-tuned model.
