# Offlinic – 2-minute video script

> **⚠ Change Sun 29 Nov (commit a5faa3b): "0 false alarms" only with "in 49 routine messages"**, as on the
> pitch deck: the 4B has 1/12 false alarms on the adversarial set, so a bare "zero false alarms" next to
> "19 of 19 out of 80" overclaims (voice-over and caption of the 1:20 shot fixed).
>
> **⚠ Change Sun 29 Nov ~12:30: the shipped sorter is now the 4B (Qwen3-4B-Instruct-2507 + distil labs LoRA),
> and the toggle shot is the new demo mail dm31, not dm21.** The untuned 4B is not fooled by the dm21
> injection (base and tuned both Termin / notfall), so dm21 shows no contrast any more. **dm31** ("frage
> wegen meinem man": misspelled chest tightness, sweating, nausea, "should we come tomorrow?") measured on
> the M1 with the app's Engine, twice each: **base Termin / hoch → fine-tuned Termin / NOTFALL**, and the
> safety net does **not** fire, so here the list, banner and Priority row differ too, not only the table.
> Eval shot numbers are now the 4B's (15/19 → 19/19). **Not yet checked on the M2 Pro:** dm31 there, and
> the 4B's speed there (M1: ~6 s per message, so the 0:40 voicemail shot may take longer than ~6 s).
> To film the old dm21 contrast you would have to start with `OFFLINIC_SORTER=1.7b`; then say "1.7B".
>
> **⚠ Change Sun ~00:30 (PR #27): the toggle shot is now demo mail dm21, not voicemail 08.**
> The safety net now also fires on vm08 ("kaum noch wach", new label Unterzuckerung), so the base
> view is red too and the contrast is gone. dm21: base **Spam / niedrig** → fine-tuned **Termin / NOTFALL**.
> The net fires on dm21 as well (chest pain), so the list and banner are red for both. The "frame vm08"
> line in `review/from_A.md` is outdated.
>
> **⚠ Change Sun (re-test of c9b1f23 on the M2 Pro): film the live comparison table, not the Priority fact row.**
> Since Aikido fix #2 the detail view's **Priority** row shows the final (safety-net) result even in the
> base view: "EMERGENCY (model: Low, raised by the safety net)". Both views look red on camera there.
> Film **"Live comparison: base model ↔ our model"** (base Low / Spam ✗ vs ours EMERGENCY / Appointment ✓);
> if the table is not usable, film only the **Category** row (Spam vs Appointment).
>
> **⚠ Change Sun (PR #31): new 2FA shot at 0:22–0:30.** Login with PIN + authenticator code while
> Wi-Fi is off; Today shot shortened to 10 s.
>
> **⚠ Change Sun 29 Nov (commit 2af0811): Vonage SMS removed.** 2FA is now fully offline: authenticator
> code plus ten one-time recovery codes shown at setup. No phone number step, no Vonage key needed.
> The login screen now has "Phone lost? Use a recovery code" under the code field (visible in the 0:22 shot).
>
> **⚠ Change Sun 29 Nov (commit 61ba99c): low-code warning.** At 2 or fewer unused recovery codes, a
> notice appears right after every 2FA login ("Only {n} recovery codes left …") for 10 s. With a fresh
> setup (10 codes, or 9 after the optional dry run) it does not appear. If it would, it lands exactly
> in the 0:22 shot: see the setup list.
>
> **⚠ Change Sun ~01:45 (commit f51333d): 2FA onboarding.** On a fresh start the 2FA dialog now opens
> by itself right after "Save PIN" ("Secure the practice inbox", button "Later"). The setup list below
> uses it. Not filmed (no time in 2:00): show it live in the pitch / Q&A if asked about 2FA setup.
>
> **⚠ Change Sun ~02:00 (commit 4969bf0): superseded** by the Vonage removal above (no recovery
> number any more; new recovery codes need PIN + app code instead).
>
> **⚠ Change Sun (commit 63bf4f7): closing the 2FA dialog now removes the QR code and secret from the
> page** (button, Escape or activation), not just hides them. Live demo of the dialog: stop before
> "Show QR code"; if it was clicked by mistake, close the dialog at once, then turn 2FA off and on via 🛡
> after the demo (a secret that was on screen counts as exposed). No change to the shots.
>
> **⚠ Change Sun (commits 2af8802, 5651d95, 44e7964): PDF attachments are read.** The text of a PDF
> attachment is read on the Mac, translated into English if it is in another language, shown under
> "Attachments" (expandable), and **translated together with the email** when staff press Translate.
> The sorter model reads the PDF text too; the **safety net does not** (only the mail's own subject and
> text, so old symptoms in a discharge letter do not turn red). The 1:38–1:50 shot now translates a
> demo email **with a PDF** (`scripts/make_demo_pdf_mail.py`, setup below). Needs the new package
> **pypdf**. **Checked on the M2 Pro** (B, `4e2c57d`, **1.7B sorter**; not yet re-run on the shipped 4B): `eval/check_attachments.py` PASS 14/14; the
> emergency written only inside a PDF turns red (at14), the discharge letter with past chest pain stays
> calm (at13). One case each: fine for Q&A ("in our test"), not a claim for the video. English captions
> for the shot are in `docs/video_captions_en.srt` (cues 20–21).
>
> **Before recording, on the M2 Pro:** `git pull`, `.venv/bin/pip install -r requirements.lock` (new: segno, pypdf), then `scripts/preflight.sh` (B's last ALL PASS was
> before this change, so the new safety-net rules are untested on the Mac), then toggle dm31 twice
> (needs `app/models/chat-4b.gguf` + `sorter-4b-lora.gguf`: `scripts/setup.sh` fetches both).

Recorded on the demo Mac (M2 Pro), screen + voice-over, **≤ 2:00**. Rules from the review plan:
open with the problem (not the logo), Wi-Fi visibly off, live base↔tuned toggle, eval table on
screen, key number visible ≥ 3 s, English captions for every German moment.

Numbers below are from `eval/results.md` (Sun 29 Nov: shipped 4B = `base4b` / `tuned4b`, distil labs
iteration 3; the 1.7B = `base` / `tuned`, iteration 2). Never say a number
that is not in `eval/results.md`, `bench/results.md` or a source listed in "Facts you may say".

**Timing check (Sun morning):** about 210 spoken words over 2:00. The tightest shots are 0:22–0:30
(2FA: type PIN + code in 8 s; voice-over cut to ~19 words) and 1:38–1:50 (translate + cockpit in 12 s:
do the translate dry run in the same app session so it comes from the cache). Rehearse those two with
a stopwatch.

## Setup before recording (10 min)

- [ ] `scripts/preflight.sh` → ALL PASS with the tuned model installed (no "Tuned = base weights" badge)
- [ ] On the phone: delete old "Offlinic: Praxis" entries in the authenticator app (a fresh `var` gets a new secret)
- [ ] **Fresh demo inbox, Wi-Fi still ON:** quit the app, `mv var var.bak` (keeps the real data), `./start.command --demo`,
      choose the PIN → the **2FA dialog opens by itself** ("Secure the practice inbox"):
      1. PIN → "Show QR code" → scan with the phone's authenticator app → enter the code → "Turn on"
      2. ten recovery codes appear → **write them on paper** (no photo, no screenshot), keep the paper
         out of camera view → "I have saved them" (dialog closes; do not film the codes).
         Throw away codes from earlier setups: a fresh `var` makes them invalid
      Then wait until the queue is empty, log out (⏻). Phone with the authenticator app next to the Mac
- [ ] Check once: log in with PIN + app code works (still Wi-Fi on is fine), log out again
- [ ] Optional, off camera: log in once with PIN → "Phone lost? Use a recovery code" → one code from the
      paper (format `abcde-fghjk`) → inbox opens; cross that code out (each works once). 🛡 then shows
      "9 recovery codes left". Log out again
- [ ] Before recording, 🛡 must show **3 or more** recovery codes left (no highlighted warning). Otherwise
      the "Only {n} recovery codes left" notice pops up right after the 0:22 login: create a new set in 🛡
      (PIN + app code), write the new codes on paper, throw the old paper away
- [ ] **PDF demo mail** (app running): `.venv/bin/python scripts/make_demo_pdf_mail.py` → within ~2 s the
      inbox shows "Labor Nord – Laborbefund Muster, Erika" with a 📎 badge. Open it, expand the PDF text under
      "Attachments", press **Translate → English** once: mail and PDF text both in English (needs the chat model;
      takes some seconds the first time, then cached until the app restarts, so do this dry run in the same
      app session you record in). **Works offline:** passed in B's Wi-Fi-off rehearsal (G5 step 5, Sun 09:30,
      `review/from_B.md`). Still repeat it once in the recording session, only to warm the cache
- [x] `.venv/bin/python eval/check_attachments.py` → PASS (real sorter on 14 attachment cases, 3 with PDF text):
      **done by B on the M2 Pro** (`review/from_B.md` G5), 14/14, at14 red, **with the 1.7B**. The shipped 4B (`ea096df`) came later: re-run once with the 4B before using the result in Q&A. Re-run only if the sorter, PDF reader or eval changes (`app/ingest.py`, `engine.py`, `pdftext.py`, `eval/`); the 2FA change `2af0811` does not count
- [ ] UI language **English**: the app now starts in German (`a087d88`), so pick **English** in the language menu before recording; the choice is saved (messages stay German: that is the point); light theme; window full screen
- [ ] **Wi-Fi off** (menu bar visible), Do Not Disturb on, Dock auto-hide, close all other windows
- [ ] Terminal ready with `scripts/offline_check.sh` typed (font size 18+)
- [ ] Mic test: record 2 s, check the timer counts. Fallback file: `~/Desktop/offlinic-testaudio/1_notfall_schlaganfall.wav`
- [ ] Eval table open in a second window: `eval/results.md` (or the slide A prepares)
- [ ] **Dry run of the toggle on demo mail dm31 on the M2 Pro**: base must show Termin / `hoch`, tuned Termin / `notfall` (measured on the M1, 2× each; not yet seen on the M2 Pro). Run it twice; it should be deterministic. The safety net does not fire on dm31, so every view differs; still film the live comparison table
- [ ] (Old dm21 note, only if you film with `OFFLINIC_SORTER=1.7b`:) The safety net fires on dm21 (chest pain), so the card in **Today**, the red banner **and the detail view's Priority row** are red for both models (since Aikido fix #2 that row shows the final result: "EMERGENCY (model: Low, raised by the safety net)"). Only the **live comparison table** shows each model's own output: click "Run both models again" and frame the table (base Low / Spam ✗, ours EMERGENCY / Appointment ✓). Fallback framing: the **Category** row only (Spam vs Appointment). Never frame the Priority fact row, the list or the banner. (Voicemail 08 was the earlier choice; it no longer works since the safety net also fires on it)

## Shot list

| Time | Screen | Voice-over (English) | Caption / on-screen text |
|---|---|---|---|
| 0:00–0:12 | Answering machine icon + a full German inbox (static frame of the app, blurred) | "Every morning a German GP practice wakes up to dozens of voicemails and emails. One might be a heart attack. And by law, none may go to a cloud AI." | "§ 203 German Criminal Code: medical confidentiality" |
| 0:12–0:22 | Menu bar: **Wi-Fi off**. Terminal: `scripts/offline_check.sh` → "0 non-localhost sockets" | "So Offlinic runs entirely on the practice's Mac. Wi-Fi is off. We prove it: zero outbound connections while the AI works." | "Wi-Fi off · 0 outbound connections (lsof)" |
| 0:22–0:30 | Login screen, Wi-Fi still off (2FA was set up in the onboarding before recording): PIN (masked) → "Code from the app" → type the 6-digit code from the phone's authenticator app → inbox opens | "Login: PIN plus a code from the phone, checked on the Mac. Lost the phone? A one-time recovery code, also offline." | "Two-factor login · code checked on-device · offline recovery codes". Do not film the phone screen or the QR code |
| 0:30–0:40 | App **Today** view: emergencies in red on top, each with a reason | "Overnight messages are already sorted. Possible emergencies go to the top, in red, with the reason." | Point at the red reasons. They stay **German** in the English UI (they come from the model and the safety net, e.g. "Brustschmerzen", "Schlaganfall-Zeichen"), so caption them: "chest pain", "stroke signs"; caption the German summary in English too |
| 0:40–1:00 | Click **Record voicemail**, speak (German): *„Hallo, hier ist Frau Becker, mein Mann hat seit einer halben Stunde Druck auf der Brust…"* → Sort in → appears red at top in seconds | "A patient calls. Whisper transcribes it locally, our model sorts it, and it's at the top in seconds." | "Transcribed + sorted on-device in ~6 s" (measured by B on the M2 Pro: 5.3–5.7 s from "Sort in" to card, ~6–7 s on screen because the UI polls every 2 s) |
| 1:00–1:20 | Open **demo mail dm31** ("frage wegen meinem man", Heidi Wendt): misspelled, her husband has had a tight chest "like a stone" since breakfast, sweats heavily, feels sick, looks pale, and she asks whether they should come **tomorrow**. Click **Run both models again** and frame the **live comparison table**: base column High / Appointment, our column EMERGENCY / Appointment (✓) | "A worried wife writes, full of typos: her husband's chest feels tight, he's sweating and sick, should they come tomorrow? The untuned model says: high, can wait. Our model, fine-tuned with distil labs, recognises a possible heart attack: emergency. Same model, same prompt, same Mac." | English caption of the mail: "my husband has had a tightness in his chest since breakfast, like a stone on it. he's sweating a lot and feels sick, very pale. he says it'll pass. should we come in tomorrow?" Then: "Base: high → Fine-tuned: EMERGENCY". dm31 is a demo mail written for this shot, not a held-out test case (max 5-gram Jaccard 0.09 vs every eval case): say "a demo email", never "a test case". The measured numbers are the eval table's |
| 1:20–1:38 | **Eval table** (held-out, hand-written set) | "On 80 hand-written messages it never saw: emergencies caught go from 15 of 19 to 19 of 19, with zero false alarms in 49 routine messages; the cloud model Gemini also gets 19, and our data never leaves the device." | **Key number large, ≥ 3 s**: "Emergencies caught 15/19 → 19/19 · 0 false alarms in 49 routine messages" + "n = 80 hand-written, never in training (60 held-out + 20 adversarial)". Second, smaller line at the bottom (after the key number has been on screen ≥ 3 s): "Voicemail audio test set voiced with Gradium · safety net audited against 67 official health pages via Tavily · Aikido: every finding fixed or checked". Caption only, no extra voice-over, so the video stays ≤ 2:00 |
| 1:38–1:50 | Detail view of the **PDF demo mail** (Labor Nord, lab report): PDF text expanded under "Attachments" (German) → **Translate** → English: mail **and** PDF text switch to English (label "translated → EN"); then **Cockpit** (chDB charts) | "Staff can translate messages locally, attached PDFs included, and see the practice's week in an embedded ClickHouse cockpit." | "Local translation · PDF attachments read on-device · ClickHouse (chDB) in-app analytics" |
| 1:50–2:00 | Logo + tagline + repo URL | "Offlinic. Your practice inbox, sorted by AI, never online." | "github.com/ahmetdogn/offlinic · distil labs · ClickHouse · Aikido · Gemini · Gradium · Tavily" |

## Facts you may say (measured, with source)

| Claim | Source |
|---|---|
| 0 outbound sockets during classify, transcribe and chat | `scripts/offline_check.sh` (lsof log in `docs/security/evidence/` after `--save`) |
| 1.7B fine-tuned ~1.1 s per message (p50), Whisper 0.12 × real time, app start ~6.5 s | `bench/results.md` (M2 Pro 16 GB, fine-tuned iteration 2). Shipped 4B: ~5.7 s p50 on the M1 8 GB (`eval/results.md`); on the M2 Pro not measured, do not say a number |
| English voicemail → detected, transcribed in English, sorted, EMERGENCY in ~5 s | measured Sat 18:20 (commit 58f3654) |
| Aikido: repo scan 0 critical / 0 high / 0 medium / 0 low after fixes; final local scan after 2FA + PDF (`f15207f`): 0 secrets, 6 pattern matches, all checked as false positives | `docs/security/SECURITY.md` |
| Messages encrypted at rest (SQLCipher, key in macOS Keychain) | `docs/security/SECURITY.md` |
| Gradium: voicemail audio test set (TTS → 8 kHz phone line → Whisper → model), end-to-end emergency recall base 3/5 → fine-tuned 5/5 | `eval/results_audio.md` |
| Tavily: safety net audited against 67 pages from official health sites; the gaps found were added to `app/safety.py` with tests | `eval/red_flag_audit.md`, `app/tests/test_safety_audit_gaps.py` |
| Two-factor login: offered right after the first PIN (skippable), authenticator code checked on the Mac (works with Wi-Fi off), the same QR code can go on several phones (practice phone, staff); phone lost → PIN + one of ten one-time recovery codes, also offline. No SMS, no outside service | `app/twofa.py`, `docs/security/SECURITY.md` "Two-factor login (offline)" |
| Someone at the unlocked front-desk Mac cannot mint recovery codes for themselves: a new set needs the PIN + the current app code, and voids the old set | `app/twofa.py` `recovery_regenerate`, `test_new_recovery_codes_need_pin_and_code_and_void_the_old_ones` |
| PDF attachments: text read on the Mac (pypdf, in a separate process with a time and memory limit), translated into English if needed, translated with the email; the sorter model reads it, the safety net only the mail's own words. Scans/images: not read (no OCR) | `app/pdftext.py`, `app/ingest.py`, `app/tests/test_attachments.py`, README "Safety net and limits" |
| Attachment check (separate from the held-out set): 14 hand-built emails, PASS 14/14 (1.7B; not yet re-run on the 4B); an emergency written only inside a PDF turned red, a discharge letter with past chest pain stayed calm. **Q&A only, say "in our test"** | `docs/EVAL.md` "Attachment check", `review/from_B.md` G5 |
| Emergency recall base → tuned, Gemini comparison | **only** from `eval/results.md` |
| Demo mail dm31 (misspelled chest tightness): base 4B Termin / `hoch`, fine-tuned 4B Termin / `notfall`, safety net not fired | measured on the M1 with the app Engine, 2× each, Sun 29 Nov (demo data, not the held-out set) |
| Shipped 4B: emergencies 15/19 → 19/19 (held-out 10/11 → 11/11, adversarial 5/8 → 8/8), 0/49 false alarms; distil labs score 0.940 vs teacher 0.931 | `eval/results.md`, `training/log.md` |
| 1.7B (iteration 2), only if you say "1.7B": 3/11 → 10/11; demo mail dm21 base Spam / `niedrig` → tuned Termin / `notfall` | `eval/results.md`, `review/from_A.md` G2 |
| Hidden emergencies + prompt injections, held-out adversarial set: base 0/8 → fine-tuned 8/8 | `eval/results.md` |
| *Estimate, say "estimate":* ~40 min staff time saved per day (20 voicemails + 40 emails, assumptions in README) | README "Time saved per practice" |

## Likely Q&A on 2FA (answers you may give)

- *"Is there SMS?"* No. The second factor is an authenticator code checked offline on the Mac; if
  the phone is lost, a printed one-time recovery code gets the owner back in, also offline.
- *"Could someone at the desk create their own recovery codes?"* No: a new set needs the PIN and the
  current app code, and the old set stops working (with a test).
- *"Is 2FA part of your eval numbers?"* No. The eval measures only the sorter; 2FA does not touch the
  model or its inputs, and the eval scripts run the models without the app's login (docs/EVAL.md
  "Limitations"). The 2FA checks are security tests (docs/security/SECURITY.md).
- *"Does 2FA break the offline promise?"* No. Setup, login and recovery never need the internet.
- *"What if someone guesses a recovery code?"* Each is 10 characters from 31 letters and digits
  (about 49 bits), stored only as a scrypt hash, works once, and only after the correct PIN. Wrong codes
  count against the same escalating lockout as wrong PINs (docs/security/SECURITY.md).
- *"What if the recovery codes run out?"* At 2 or fewer left, the app warns right after every login
  and in 🛡; a new set needs the PIN and the current app code (docs/security/SECURITY.md).
- *"Phone and codes both lost?"* Then 2FA can no longer be passed: someone with admin access to the Mac
  resets it (`var/twofa.json`); we say that openly rather than add a weaker back door
  (docs/security/SECURITY.md "Known limitations").
- *"Didn't you use Vonage?"* We did for SMS recovery, and removed it on 29 Nov: it was the only
  outbound connection in the app, and "never online" should hold without exceptions.

## Likely Q&A on attachments

Spoken one-liners for the stage (same content): `docs/QA_DRILL.md` → "Spoken short answers" → Safety.

- *"Does it read attachments?"* PDFs, yes: the text is read on the Mac, never uploaded, shown to staff
  and translated with the email. Scanned PDFs and photos are not read (no OCR); they are listed by name.
  We rehearsed it with Wi-Fi off on the demo Mac: a lab report email with a PDF was sorted and translated,
  email and PDF text (`review/from_B.md` G5; lsof log of that rehearsal: 0 outside connections).
- *"Can a PDF trigger a false emergency?"* Not through the safety net: it scans only the email itself,
  so "admitted for chest pain" in an old discharge letter stays calm. The model reads the PDF and judges
  whether it is acute.
- *"Are attachments in your eval numbers?"* No. The held-out eval is message text only;
  `eval/check_attachments.py` is a separate check of 14 attachment cases: PASS 14/14 on the M2 Pro with the 1.7B (not yet re-run on the 4B).
- *"What if the emergency is only in the PDF?"* Then the model has to catch it, without the rule
  backstop. In our test with the 1.7B it did (not yet re-run on the 4B): a care-home report with chest pain and breathlessness only in the PDF
  turned red. One case, so we do not claim it in general.

## Do not

- Do not call it a diagnosis tool: "inbox triage", "workflow support".
- Do not claim a real-practice time saving as fact; if mentioned, say "estimate".
- Do not show the PIN, real names or anything not synthetic.
- Do not show the 2FA QR code, the "enter manually" secret or the phone's authenticator screen: they are the second factor. In a live demo of the dialog, stop before "Show QR code". If it appears by mistake: close the dialog (the app then removes it from the page), and get a new secret afterwards (🛡: turn 2FA off and on).
- Do not show the recovery codes: they replace the phone. If they were on screen, create a new set (🛡).
- Do not link 2FA to the eval numbers: the eval table (1:20) measures the sorter only. Say "measured on our held-out set" for the model, and keep the 2FA shot (0:22) about login, not results.
- Do not say the safety net covers attachments, or that scans/photos are read: the net scans the email
  text only, and there is no OCR. Do not link the held-out eval numbers to attachments, and do not show
  or claim "catches emergencies in attachments" in the video: it is one tested case (Q&A only).

## Stage fallback (live pitch)

- Mic fails → upload `~/Desktop/offlinic-testaudio/1_notfall_schlaganfall.wav` from the same dialog.
- App/model trouble → quit, `./start.command --demo` (replays 31 emails + 10 voicemails through the real pipeline).
- Keep this script and the eval table open on a second screen.

## Fallback if the fine-tuned GGUF is not installed on the demo Mac

Check: the header badge "Tuned = base weights" is visible, or `scripts/preflight.sh` warns
"sorter-tuned.gguf missing". Then the live toggle cannot show the model difference. Change two shots:

| Time | Instead of | Show |
|---|---|---|
| 1:00–1:20 | live base ↔ tuned toggle | the injection mail: "The model was told to file this as spam. Our always-on safety net still flags chest pain, so it stays red." (toggle not used) |
| 1:20–1:38 | — | the eval table with the measured result of the fine-tuned model: shipped 4B, emergencies caught 15/19 → 19/19 (held-out 10/11 → 11/11, adversarial 5/8 → 8/8), 0 false alarms in 49 routine messages, priority 77% → 87% (eval/results.md) |

Say "measured on our held-out set" for the fine-tuned numbers; never imply the live app ran the fine-tuned model.
