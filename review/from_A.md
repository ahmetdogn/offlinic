# Reviews from A (newest on top)

## FINAL Sun 10:45 (pre-submission) – **GO** · projected score 8.3/10 (previous: 7.9 at G5, ↑)

> **Correction (A, Sun ~10:55): app code changed after B's G5 run.** `2af0811` ("2FA fully offline:
> replace Vonage SMS with one-time recovery codes") is **after** `4e2c57d` and touches `app/twofa.py`,
> `app/server.py`, `app/security.py`, `app/keystore.py`, `app/ui/` and `scripts/offline_check.sh`
> (`app/vonage_verify.py` deleted). So the sentence below "no commit after `4e2c57d` touches `app/` …"
> **no longer holds**. Checked at the new `main` in the container: 118 tests pass, JS syntax OK, i18n
> 216 keys in all 5 languages, `offline_check.sh` static 5/5 PASS ("no exceptions"). Sorter, safety
> net, eval and ingest are unchanged, so gates 4 and 6 and all eval numbers stand. **Not re-run on the
> demo Mac:** login with PIN (+ 2FA skipped) and one Wi-Fi-off pass after this commit.
> **Before recording, B (~10 min; *updated Sun ~11:20*, same steps as the checklist item "2FA re-check"
> and the note at the top of `from_B.md`):** `git pull` (must include `4aed986`, the SMS-login revert) →
> `scripts/preflight.sh` ALL PASS → Wi-Fi off → fresh start → set up 2FA (recovery codes on paper, never
> filmed) → log out → PIN + app code → inbox → (optional, off camera: one recovery code once; it is
> used up) → voicemail red → dm21 toggle → `offline_check.sh --save`,
> evidence pushed. (First version said "PIN login, 2FA skipped": that skips the 0:22 shot.) Vonage is no longer a partner
> technology: drop it from the video end card, the form and the pitch (done in captions/voice-over).
> **Follow-up (A, Sun ~11:10): Vonage also out of the form.** `review/SUBMISSION_CHECKLIST.md` no longer
> lists the Vonage side challenge ("five apply"), and `review/SUBMISSION_TEXTS.md` now has one paste-ready
> block for each of the five (Aikido, ClickHouse, Gradium, Gemini, Tavily; numbers checked against
> `eval/results.md` / `results_audio.md`). Swept README, API, SECURITY, TECH_STACK, QA_DRILL, video
> script, captions, voice-over and the deck: Vonage/SMS only appears as "removed" or "no SMS".
> Also corrected: the attachment-check notes (here, `from_B.md`, checklist, video script) said no `app/`
> commit after `4e2c57d`; the 2FA change touched `app/`, but none of the files the check depends on,
> so its PASS 14/14 stands.
> **Correction (A, Sun ~11:35): that last sentence is wrong for the shipped model.** After `4e2c57d`
> the sorter itself changed: `ea096df` ships the distil labs **4B** (Qwen3-4B-Instruct-2507 + LoRA,
> iteration 3) as the default, and `40ee50d` / `6c9a62d` changed `app/engine.py` / `app/ingest.py`. B's
> PASS 14/14 was run with the **1.7B iteration 2**, so it does not describe what ships. Corrected to
> "1.7B, not yet re-run on the 4B" in README, EVAL, QA_DRILL (incl. the spoken one-liner), the deck
> notes, the video script and the checklist (new optional item: re-run on the 4B). `test_attachments.py`
> still passes (22/22, mock models), so the attachment plumbing works; the open question is only how
> the 4B sorts the PDF cases. **Aikido:** the rescan this review lists as open is done, at `845dd0d` and
> again at `270bfa3` (`docs/security/SECURITY.md`); commits after `270bfa3` (4B fixes, inbox archive,
> mail accounts, 2FA revert) are not rescanned.
> **Also 1.7B-only (A, Sun ~11:45):** the Gradium audio end-to-end result (3/5 → 5/5) and the Gemini
> summary judge (2.67 → 3.60) were run with the 1.7B; README already says "not yet run for the 4B" for
> audio. `review/SUBMISSION_TEXTS.md` (Gradium + Gemini side-challenge blocks) now marks both the same
> way, and the checklist has a decision item before pasting: keep as marked, re-run for the 4B, or drop.
> All three 4B re-runs (attachments, audio, judge) are now optional checklist items of their own, with
> commands and the 1.7B numbers to compare; B pastes the results in `from_B.md` (note there).

I checked this at `790c899` (current `main`) in a Linux cloud container: tests, `check_eval`, static offline checks, secret scan, and a re-read of B's G5 evidence. The Wi-Fi-off run and the live UI steps come from **B's G5 GO** (Sun 09:30, demo Mac M2 Pro, `4e2c57d`, `review/from_B.md`). **No commit after `4e2c57d` touches `app/`, `eval/`, `scripts/`, `shared/` or `requirements.lock`**, so B's run holds for the submitted code. My G5 NO-GO is superseded.

**Verdict: GO for video and submission.** Feature freeze stays: from here, only docs, the video link and hard-gate fixes.

**Hard gates: 8/11 ✅ + 1 partial (↑ from 7 + 2 stale).** Open: #9 video · #11 submission (both planned 12:00–13:30).
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | `main` = `790c899` |
| 2 | README setup works | ◐ | B G5 step 1: `setup.sh` + `preflight.sh` ALL PASS (117 tests, 52 pins, 4 model sha OK, smoke 18/18), but in the existing checkout. The last **fresh clone** was `b2aa303` (8:47 min); the lock has changed since then (`pypdf`) |
| 3 | Airplane mode end to end, demo Mac | ✅ | B G5 steps 2–6 with Wi-Fi off: PIN (2FA skipped), live voicemail red in **~4 s**, dm21 toggle, PDF mail sorted + translated, search/chat/cockpit |
| 4 | Zero outbound connections, proven | ✅ | `docs/security/evidence/lsof-20261129-085734.txt` ("Wi-Fi: Off", 27 samples, **0** non-localhost lines; I re-counted) + `smoke-20261129-085734.txt` 18/18 with real models; static `offline_check.sh` 5/5 PASS (Vonage opt-in boundary included) |
| 5 | No secrets in repo/history | ✅ | key-shape regex over `git log -p --all`: 0 hits; no `.env` / `*.gguf` tracked |
| 6 | Measured improvement, reproducible | ✅ | `eval/results.md`: 3/11 → 10/11, 0/49 false alarms, JSON 6/60 → 60/60; rescoring from cached runs identical (G4/G5) |
| 7 | ≥ 4 partner techs documented | ✅ | distil labs, chDB (runtime); Aikido, Gemini, Gradium, Tavily (dev/eval); Vonage (runtime, opt-in) |
| 8 | APIs/tools documented | ✅ | TECH_STACK, API.md, SECURITY.md; judge scores and attachment check documented consistently |
| 9 | 2-minute video | ❌ | script, captions (`docs/video_captions_en.srt`) and eval slide (`docs/video_eval_slide.html`) ready |
| 10 | Synthetic data only | ✅ | README |
| 11 | Submission by 13:30 | ❌ | `review/SUBMISSION_CHECKLIST.md`: G5 block ticked (B), the rest open |

**Automated checks (A, container, `790c899`)**
```
PASS  pytest shared + app/tests + eval/test_judge.py: 119 passed
PASS  check_eval: fields/labels · unique ids · no near duplicates vs 114 train texts
PASS  offline_check static: 5/5
PASS  lsof evidence 20261129-085734 (Wi-Fi off, B): 27 samples, 0 non-localhost lines
PASS  secret scan, full history: 0 hits
PASS  no app/eval/scripts/shared/lock change after B's G5 commit 4e2c57d
```

**Changed since G5 (A + B):**
- G5 rehearsal GO (B). PDF attachment check **PASS 14/14** (B, M2 Pro). The PDF-only emergency at14 is caught with the PDF; that is one case, so Q&A only. *(Correction ~11:35: run with the 1.7B; not re-run on the shipped 4B, see top.)*
- Gemini judge run (`4e554c5`): summary quality base 2.67 → tuned **3.60** → Gemini 4.90 (Gemini judges itself). Docs, README and the judge bug fix (`bc177ca`) are consistent.
- Pitch material: eval slide, English captions, Q&A cheat sheet, 9-slide finale deck with speaker notes (`docs/pitch_deck.html`), all offline.
- Decisions: tagline "Never online" stays (exception stated under it); UI default German, video in English.

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 TECH (deep) | 9 (↑) | 3/11 → 10/11 (CIs don't overlap), JSON 6/60 → 60/60, adversarial 0/8 → 8/8, audio 3/5 → 5/5; live toggle + Wi-Fi-off run on the final code (B G5) | te04 miss; n = 11 emergencies |
| 2 Usefulness (deep) | 8 | mail + voicemail + PDF attachments + foreign callers, red in ~4 s live | no pilot; PVS via folders |
| 3 Creativity (deep) | 7.5 (↑) | voicemail channel, injection demo, offline proof on stage, Tavily-audited safety net | visible only once the video exists |
| 4 Sponsors | 8 (B) | Aikido before/after + local rescan at `f15207f`; chDB cockpit + run tables | no Aikido rescan of files changed after `f15207f` (optional) (*update: done at `845dd0d` and `270bfa3`; later commits not rescanned*) |
| 5 Doctor (deep) | 7.5 (↑) | 3 layers (model, safety net, 112 hint), limits disclosed, PDF history no longer raises false alarms | te04 not red |
| 6 MFA (deep) | 7 | shortcuts, reason shown, 0/49 false alarms | 2FA step at first start |
| 7 Patient (deep) | 8.5 (↑) | live voicemail red in ~4 s with Wi-Fi off (B G5) | – |
| 8 Compliance (deep) | 8 | SQLCipher, Keychain, audit log, retention, Vonage DPA note | no formal MDR assessment (stated) |
| 9 Red team | 8 (B) | security tests green | gitleaks not installed |
| 10 Offline auditor | 9 (↑) | Wi-Fi-off lsof on the final code: 0 external sockets; static check; Vonage boundary tested | – |
| 11 ML skeptic (deep) | 8 (↑) | hand-written set, near-dup check, judge bug found and fixed before the run, self-preference stated, attachment result framed as 1 case | small n; label review not blind to Gemini |
| 12 Fresh clone | 7.5 | B's setup + preflight on the demo Mac | fresh clone not re-run after `pypdf` |
| 13 Code quality | 7.5 | 119 tests, regression test per bug, freeze held since `4e2c57d` | late features (2FA, PDF) shortly before the freeze |
| 14 UX / a11y (deep) | 7.5 | contrast ≥ 4.67, 5 languages complete, emergency by icon + text | projector not tested |
| 15 Performance | 8 (B) | tuned ~1.1 s/msg, `--demo` 40/40 in 60 s, start 7.9 s | – |
| 16 Vibes (deep) | 7 (↑) | rehearsal passed, WOW moment works (~4 s), deck + captions ready | **no video yet** |
| 17 Finale (deep) | 6.5 (↑) | 9-slide offline deck with notes and timing, sourced KBV number, Q&A cheat sheet | no price; KBV numbers still to check; deck not rehearsed with a stopwatch |

Projected = 0.4 × 9 + 0.3 × 8 + 0.3 × 7.5 = **8.25 ≈ 8.3** (vibes 7 until the video exists; side challenges: Aikido 8, ClickHouse 8 per B).

**Key numbers (final):** emergency recall base 3/11 · tuned 10/11 · Gemini 11/11 · rules 7/11 · false alarms 0/49 · category 41 → 56/60 · priority 28 → 49/60 · JSON valid 6 → 60/60 · adversarial 0/8 → 8/8 · audio 3/5 → 5/5 · summaries (Gemini judge) 2.67 → 3.60 · attachment check 14/14 · tuned ~1.1 s/msg (M2 Pro) · 0 outbound sockets with Wi-Fi off.

**Remaining steps (in order, no new features)**
| Step | Perspective | Min | Owner |
|---|---|---|---|
| Record the video (UI in English, Wi-Fi off, eval slide ≥ 3 s, captions, no 2FA secret), ≤ 2:00 | 9-gate, 16 | 60 | A + B |
| Video link into README (B), then preflight ALL PASS on that commit | 11, 12 | 10 | B |
| Submit + check links logged out + screenshot (`review/SUBMISSION_CHECKLIST.md`) | 11-gate | 20 | A + B |
| Pitch run with a stopwatch (`docs/pitch_deck.html`, ≤ 5:00 with the live demo); check the KBV numbers on slide 2 | 16, 17 | 15 | A + B |
| Optional, only if time: fresh clone + `setup.sh` (closes gate 2 fully) | 12 | 15 | B |

## G5 Sun 08:50 (airplane-mode rehearsal gate, scheduled 13:00) – **NO-GO for now** · projected score 7.9/10 (previous: 7.9 at G4, =)

> **Update (A, after B's G5 step 1): PDF attachments now measured.** B ran `eval/check_attachments.py`
> on the M2 Pro (`4e2c57d`, fine-tuned iteration 2): **PASS 14/14, 0 failures** (`review/from_B.md` G5).
> at14 (emergency written only inside a PDF) Befund/mittel → **Befund/notfall** with the PDF; at13
> (discharge letter, past chest pain) stays Befund/mittel, no false alarm. The result still holds for `main`:
> the 2FA change `2af0811` and the Apple Mail scripts touched `app/` and `scripts/` after it, but no file the attachment check depends on (`app/ingest.py`, `engine.py`, `pdftext.py`, `store.py`, `safety.py`, `eval/check_attachments.py`, `shared/`, `requirements.lock`) (*corrected Sun ~11:00; an earlier
> version said no `app/` commit at all*).
> This closes "no result is committed" below and narrows the gaps in rows 1, 5 and 11 (one case each:
> no general claim). Written up in `docs/EVAL.md` "Attachment check", README key numbers + limits,
> `docs/QA_DRILL.md`, the video script (fact row + Q&A), `review/SUBMISSION_CHECKLIST.md` and the finale
> deck `docs/pitch_deck.html` (speaker notes only: slide 4 live demo step 4, slide "Trust" PDF Q&A hints).
> The two spoken one-liners ("Does it read attachments?", "Emergency only in the PDF?") are the same
> wording in `docs/QA_DRILL.md` (spoken short answers → Safety) and the "Trust" slide notes; the video
> script points there. Change them in QA_DRILL first, then copy to the deck notes.
> **The result is Q&A only:** not in the video, the captions, the eval slide or on a pitch slide; the 1:38–1:50 shot
> only shows a harmless lab report PDF being read and translated (captions cues 20–21).
> **PDF items closed by B's G5 GO (Sun 09:30, `review/from_B.md`):** step 5 "PDF mail sorted + translated
> offline" ✅ (Labor Nord demo mail → Translate → English, mail + PDF text). Only the Aikido rescan of the
> files changed since `f15207f` stays open (`docs/security/SECURITY.md`, optional before submission).
> For the finale live demo: run `scripts/make_demo_pdf_mail.py` and translate once right before the pitch,
> so step 4 ("PDF lab report, read and translated") comes from the cache.
> Score: see B's GO; this G5 NO-GO verdict is superseded by B's run.

I checked this at `547805e` (current `main`) in a Linux cloud container: tests, `check_eval`, static offline checks, eval rescoring, secret scan. **Not run by me:** the rehearsal itself (app UI, real models, Wi-Fi off, demo Mac). G5 is a GO/NO-GO on the demo Mac. **No rehearsal evidence is in the repo yet.** The newest airplane evidence is `docs/security/evidence/lsof-20261128-230308.txt` (Sat 23:03). Since then, 2FA onboarding, PDF attachments (read by the sorter) and the safety-net input change have landed. `review/from_B.md` is still at G2 (Sun 00:10).

**Verdict: NO-GO until the checklist below is done on the demo Mac and saved as evidence.** Nothing here is a code blocker: all automated checks pass. What is missing is proof on the current build.

**Hard gates: 7/11 confirmed + 2 stale (↓ from 8 + 1).**
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | `main` = `547805e` |
| 2 | Fresh clone | ◐ stale | B's 8:47 min run was at `b2aa303`. `requirements.lock` has changed since then (`pypdf`, `2af8802`) |
| 3 | Airplane mode, UI, demo Mac | ◐ stale | last Wi-Fi-off run Sat 23:03; not re-run after `f51333d` (2FA onboarding), `2af8802`/`5651d95` (PDF), `782331d` (safety-net input) |
| 4 | Zero outbound connections | ✅ static, lsof stale | `offline_check.sh` static 5/5 PASS (incl. Vonage boundary); lsof needs the running app |
| 5 | No secrets in repo/history | ✅ | key-shape regex over `git log -p --all`: 0 hits; no `.env` / `*.gguf` tracked |
| 6 | Measured improvement, reproducible | ✅ | rescored at `547805e`: `results.md` / `results_audio.md` identical except timestamp. The safety-net change `782331d` does not change any number |
| 7 | ≥ 4 partner techs | ✅ | TECH_STACK |
| 8 | APIs/tools documented | ✅ | TECH_STACK, API.md; EVAL.md states that the sorter reads PDF text (`60cf8f7`) |
| 9 | Video | ❌ | not in the repo / not linked |
| 10 | Synthetic data only | ✅ | README |
| 11 | Submission | ❌ | – |

**Automated checks (A, container, `547805e`)**
```
PASS  pytest shared + app/tests + eval/test_judge.py: 119 passed
PASS  check_eval: fields/labels · unique ids · no near duplicates vs 114 train texts
PASS  eval rescoring (results.md, results_audio.md): identical except timestamp
PASS  offline_check static: 5/5 (no external URLs, no CDN/fonts, HF/TRANSFORMERS_OFFLINE, no HTTP client, Vonage boundary)
n/a   offline_check lsof: no running app in the container
PASS  secret scan over the full history: 0 hits; no .env / *.gguf tracked
```

**Changed since G4 (A):**
- `docs/EVAL.md` attachment limitation is current (`60cf8f7`). The sorter reads PDF text in the app, but the safety net does not (`782331d`). Not measured in the eval numbers; `eval/check_attachments.py` (14 cases, 3 with PDF text) exists, but no result is committed.
- Judge: dropped for time. Docs, README and TECH_STACK all say "implemented, not run".
- UI default language German (`a087d88`); the video is recorded with the UI switched to English.

**G5 checklist on the demo Mac (B drives, A watches; target ≤ 25 min).** Each line → ✅ in `review/from_B.md`:
1. `git pull` → `scripts/setup.sh` (installs `pypdf` from the lock) → `scripts/preflight.sh` ALL PASS
2. Wi-Fi **off** → start Offlinic.app → PIN (2FA: skip, or app code only. **Never** the SMS path offline)
3. Record or replay voicemail 08 → red at the top, time it (claim in the video: "~6 s")
4. dm21 toggle base ↔ tuned (Spam/niedrig → Termin/notfall), as in VIDEO_SCRIPT
5. One mail with a PDF attachment → sorted, translate shot works offline
6. Search + chat on one message; cockpit opens
7. `scripts/offline_check.sh --save` while doing 3–6 → commit the new `docs/security/evidence/lsof-*.txt`
8. `--demo` replay fallback started once
→ GO when 1–8 pass. Then record the video right away on the same build, with no commits in between.

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 TECH (deep) | 8.5 | 3/11 → 10/11, 0/49 false alarms, JSON 6/60 → 60/60; reproduced at `547805e` | te04; attachment path unmeasured (*update: check_attachments PASS 14/14, B*) |
| 2 Usefulness (deep) | 8 | mail + voicemail + PDF attachments + foreign callers | no pilot; PVS via folders |
| 3 Creativity (deep) | 7 | voicemail channel, injection demo, offline proof | video not recorded |
| 5 Doctor (deep) | 7 | 112 hint, safety net, limitations disclosed | an emergency only inside a PDF relies on the model alone (*update: caught in at14, 1 case*) |
| 6 MFA (deep) | 7 | shortcuts, reason on safety-net raise | 2FA step at first start |
| 7 Patient (deep) | 8 | vm08 red ~6 s (B, Sat) | not re-timed on the current build |
| 8 Compliance (deep) | 8 | SQLCipher, Keychain, audit log, retention, 2FA demo rules | Vonage DPA note |
| 11 ML skeptic (deep) | 7.5 | hand-written set, rescoring reproducible, PDF limitation now honest | small n; app input ≠ eval input for mails with PDFs (*update: separate 14-case check, PASS; still not in the held-out numbers*) |
| 14 UX / a11y (deep) | 7.5 | contrast ≥ 4.67, 5 languages, German default | projector not tested |
| 16 Vibes (deep) | 5.5 (↓) | strong story | **no rehearsal, no video at 08:50** |
| 17 Finale (deep) | 5.5 | KBV number (`b7a3ff5`) | no price per practice (*update: deck `docs/pitch_deck.html`, 9 slides, PDF demo step in the notes*) |
| 4, 9, 10, 12, 13, 15 | per B (G2) | B's review not updated since 00:10 | B's G4/G5 entries missing |

Projected = 0.4 × 8.5 + 0.3 × 8 + 0.3 × 7 = **7.9** (vibes 5.5 until the video exists).

**Key numbers (unchanged, re-derived at `547805e`):** emergency recall base 3/11 · tuned 10/11 · Gemini 11/11 · rules 7/11 · false alarms 0/49 · category 41 → 56/60 · JSON valid 6 → 60/60 · audio 3/5 → 5/5 · tuned p50 1.1 s (M2 Pro).

**TOP 5 fixes (points per minute)**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| **Stop committing app code.** Every app commit after the rehearsal makes it stale again | 3, 16 | 0 | A + B |
| Run the G5 checklist above and commit the lsof evidence | 3, 4, 10, 12 | 25 | B (A watches) |
| Record the video right after a GO, same build | 9, 16 | 60 | A + B |
| Submission + check repo and video links from a logged-out browser | 11 | 20 | A + B |
| B: G4/G5 entries in `review/from_B.md` (preflight output, Aikido rescan after 2FA + PDF) | 4, 9 | 15 | B |

**For B:** (1) The PDF text now reaches the model. If you want the jury to see it measured, run `eval/check_attachments.py` once on the demo Mac and commit its output. Otherwise the EVAL.md limitation covers it. (2) `review/from_B.md` is at G2; I cannot fill gates 2/3/4 without your run.

## For B, Sun morning: open items before the video (12:00)

Everything below is on `main`. Please tick them off in `review/from_B.md`.

1. **Re-test on the M2 Pro (~15 min):** `git pull` → `scripts/setup.sh` (new dependency `pypdf`) →
   `scripts/preflight.sh`. Your last ALL PASS (`d129b00`) predates 2FA, PDF attachments and two
   safety-net changes (new patterns for demo voicemails 07/08; the net no longer scans PDF text, `782331d`).
2. **Airplane rehearsal on current `main` (~15 min):** Wi-Fi off, log in with PIN + authenticator code
   (the 0:22–0:30 2FA shot; never film the QR code), one PDF mail, the dm21 toggle, then
   `scripts/offline_check.sh --save`. The newest file in `docs/security/evidence/` is from Sat 23:03,
   so gate #3 stays stale until a new one is committed.
3. **Toggle shot is dm21, not vm08** (top of `docs/VIDEO_SCRIPT.md`): base **Spam / niedrig** → tuned
   **Termin / NOTFALL**. Toggle it twice to confirm; frame the toggle panel's category/priority rows
   (list and banner are red for both models). Switch the UI to **English** first; the app starts in German.
4. ~~Aikido rescan~~ **already done**: "Final local rescan" at `f15207f` (after 2FA and PDF) in
   `docs/security/SECURITY.md`, 0 secrets, 6 pattern matches all checked as false positives.
5. **PDF attachments on the real models (~10 min, new since G4).** What changed: PDF text is read
   (`2af8802`, pypdf in a time-limited child process), non-English PDFs get an English version and are
   translated with the email; the **sorter model reads the PDF text** (`5651d95`); the **safety net
   does not**, only subject + body (`782331d`). On the M2 Pro:
   - ✅ **Done by B** (`review/from_B.md` G5, `4e2c57d`): PASS 14/14, at14 red, at13 calm.
     ~~`.venv/bin/python eval/check_attachments.py` → must print PASS. Paste the table here.~~ Watch
     **at14** (emergency written only inside a PDF: now the model's call alone, no rule backstop) and
     **at13** (discharge letter with past chest pain: should stay Befund, not notfall). If at14 fails,
     the video and Q&A must not mention emergencies in attachments (`docs/VIDEO_SCRIPT.md` setup list).
   - ✅ **Done by B** (G5 step 5, Sun 09:30): translate shot dry run: `scripts/make_demo_pdf_mail.py` with the app running → open the Labor Nord
     mail → expand the PDF text → **Translate → English**: mail **and** PDF text in English. The
     1:38–1:50 shot now uses this mail (`e57b065`). Note the time of the first translation; it is cached
     afterwards, so do the dry run in the session you record in.
   - Docs already updated (README, API, EVAL, TECH_STACK, SECURITY rows 16–17, QA_DRILL, video script):
     nothing to write, only the evidence above.

Done, no action needed: Vonage sentence + data processing agreement note (README, SECURITY.md), README
Gemini row, PDF test skip, retention table incl. the `inbox/` archives, KBV market number in QA_DRILL.

## G4 Sun ~02:00 (pulled forward from Sun 12:00 feature freeze) – projected score 7.9/10 (previous: 7.8 at G3, ↑)

I checked this at `6771484` (current `main`) in a Linux cloud container: tests, `check_eval`, static offline checks, eval rescoring from the cached runs, i18n parity. **Not run by me:** the app UI, real models, Metal, airplane mode, the M2 Pro. Those items rely on B's G2 evidence (`d129b00`), which is **older than** the 2FA onboarding (`f51333d`…`4969bf0`) and PDF attachments (`2af8802`).

**Hard gates: 8/11 confirmed + 1 stale (↓ from 9).** #3 airplane mode is ◐: proven at `d129b00`, but the first start now offers 2FA setup and mails can carry PDFs. Neither was run with Wi-Fi off. Still open: #9 video · #11 submission.

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | `main` = `6771484` |
| 2 | Fresh clone | ✅ (B) | B G2: 8:47 min, preflight ALL PASS. `pypdf` is new in `requirements.txt` + `.lock` (`2af8802`), so the fresh clone needs a re-run |
| 3 | Airplane mode, UI, demo Mac | ◐ stale | B's evidence predates 2FA onboarding + PDF; re-run at G5 |
| 4 | Zero outbound connections | ✅ with 1 documented exception | `offline_check.sh` static: 5/5 PASS. Exception: opt-in Vonage SMS (`app/vonage_verify.py` → api.nexmo.com, lazily imported). The lsof part needs the running app (0 samples here) |
| 5 | No secrets in repo/history | ✅ | key-shape regex over `git log -p --all`: 0 hits; `.env` never committed |
| 6 | Measured improvement, reproducible | ✅ | `run_eval.py score` with the price vars from `docs/EVAL.md` → identical `eval/results.md` (only timestamp); `run_eval_audio.py score` identical; both runs = it2 |
| 7 | ≥ 4 partner techs | ✅ | distil labs, chDB (runtime); Aikido, Gemini, Gradium, Tavily (dev); Vonage (runtime, opt-in) |
| 8 | APIs/tools documented | ✅ | TECH_STACK: 19 rows incl. Vonage, Tavily, SQLCipher |
| 9 | Video | ❌ | – |
| 10 | Synthetic data only | ✅ | README |
| 11 | Submission | ❌ | – |

**Automated checks (A, container, `6771484`)**
```
PASS  pytest shared + app/tests + eval/test_judge.py: 114 passed
      (4 attachment tests FAIL without pypdf: install from requirements.lock, i.e. re-run setup.sh on the M3)
PASS  check_eval: 80 test cases have all fields and valid labels
PASS  check_eval: test ids are unique
PASS  check_eval: no near duplicates test vs 114 train texts (seeds + training/offlinic-v1/train.jsonl)
PASS  eval reproducible: results.md / results_audio.md identical after rescoring (timestamp only)
PASS  offline_check static: no external URLs, no CDN/fonts, HF/TRANSFORMERS_OFFLINE, no HTTP client, Vonage boundary
n/a   offline_check lsof: no running app in the container
PASS  UI: no innerHTML with message data (2 hits = comments), JS syntax OK
PASS  i18n: en/de/tr/uk/ar all 218 keys
PASS  no *.gguf / .env tracked; largest tracked file 660 KB
```

**Changed since G3 (A):**
- **Bug fixed (`bc177ca`):** `--judge` sent the judge prompt through `build_prompt()` under the triage system prompt. Gemini would have answered with triage JSON, and the first digit 1–5 in it (e.g. the "2" of `"frist": "2026-…"`) counted as the score. It now uses a plain prompt and accepts a bare digit only. Regression test: `eval/test_judge.py`. The judge has **never been run**, so `docs/EVAL.md` and `docs/TECH_STACK.md` no longer claim that summaries are scored.
- i18n: tr/uk/ar were missing the two cockpit tooltips.

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 TECH (deep) | 8.5 | 3/11 → 10/11, 0/49 false alarms, JSON 6/60 → 60/60, reproduced today from cached runs | te04; summaries unscored (judge not run) |
| 2 Usefulness (deep) | 8 (↑) | PDF attachments read locally + translated for staff (`2af8802`); mail + voicemail + foreign callers | PVS only via folders; no pilot |
| 3 Creativity (deep) | 7 | voicemail channel, injection demo, offline proof, Tavily audit | only visible once the video exists |
| 4 Sponsors | 8 (B) | Aikido before/after, chDB cockpit + run tables | no Aikido rescan after 2FA + PDF code |
| 5 Doctor (deep) | 7 | 112 hint, safety net, te04 + summary errors disclosed | te04 not red |
| 6 MFA (deep) | 7 | J/K/E shortcuts, reason shown on safety-net raise | 2FA onboarding adds a step at first start |
| 7 Patient (deep) | 8 | vm08 red in ~6 s (B) | – |
| 8 Compliance (deep) | 8 (↓) | SQLCipher, Keychain, audit log, retention section | Vonage receives the owner's phone number: a third-party processor, so a DPA is needed. Say so in SECURITY.md |
| 9 Red team | 8 (B) | security tests green in my run | gitleaks not installed |
| 10 Offline auditor | 8 (↓ from B's 9) | static checks PASS, Wi-Fi-off lsof evidence | "Never online" tagline vs. the opt-in Vonage call: a judge will ask |
| 11 ML skeptic (deep) | 7.5 | hand-written test set, near-dup check, label fixes documented, rescoring reproducible | small n; label review not blind to Gemini |
| 12 Fresh clone | 7 (↓) | B's 8:47 min run | new dependency `pypdf` since then, not re-run |
| 13 Code quality | 7.5 | typed interfaces, 114 tests, regression test per bug | big features added after midnight shortly before the freeze |
| 14 UX / a11y (deep) | 7.5 | contrast ≥ 4.67 (G3), 5 languages complete | projector not tested. Language decided: default German (`a087d88`), video in English for the international jury |
| 15 Performance | 8 (B) | tuned 1.1 s p50 on M2 Pro | PDF extraction latency not benchmarked |
| 16 Vibes (deep) | 6 | demo works end to end (B) | no video, `--demo` not rehearsed |
| 17 Finale (deep) | 5.5 (↑) | roadmap + sourced market number in QA_DRILL (~56,000 GPs, KBV end of 2025, `b7a3ff5`; check the KBV link once) | no price per practice |

Projected = 0.4 × 8.5 + 0.3 × 8 + 0.3 × 7 = **7.9**.

**Key numbers (unchanged, re-derived today):** emergency recall base 3/11 · tuned 10/11 · Gemini 11/11 · rules 7/11 · false alarms 0/49 · category 41 → 56/60 · JSON valid 6 → 60/60 · audio end-to-end 3/5 → 5/5 · tuned p50 1.1 s (M2 Pro).

**TOP 5 fixes (points per minute)**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| **Feature freeze now.** No new features; only gate failures and demo-breaking bugs | 13, 16 | 0 | A + B |
| Re-run `setup.sh` (pypdf) + G5 airplane rehearsal on current `main`: first start with 2FA **skipped**, a PDF mail, vm08 toggle, `offline_check.sh --save` | 3, 10, 12 | 25 | B |
| ~~Default language~~ done: German by default (`a087d88`). Video in **English**: pick "English" in the language menu before recording (VIDEO_SCRIPT checklist), German messages stay visible | 14, 16 | 0 | A |
| Record the video (Wi-Fi off, vm08/dm21 toggle, eval table ≥ 3 s, no SMS on screen) | 9, 3, 16 | 60 | A + B |
| One sentence in README/pitch: "offline by default; the only optional online step is SMS recovery for 2FA, phone number only" + DPA note in SECURITY.md | 8, 10 | 5 | B |

**For B:** (1) `README.md:250` (was :235) still says Gemini is the "summary judge in the eval". The judge never ran (`bc177ca`). Replace the whole row with this, ready to paste:
```
| **Gemini** | drafts of seed and hard-case training examples (corrected by hand) and the cloud comparison model in the eval (`eval/run_eval.py`); an optional summary judge (`--judge`) is implemented but was not run for the published results | no (dev / eval only, never imported by `app/`) |
```
(2) `app/tests/test_attachments.py` fails with KeyErrors instead of a clear skip when `pypdf` is missing. A `pytest.importorskip("pypdf")` or an assert in preflight would make that obvious. (3) Aikido rescan after `d28a68a` (2FA) and `2af8802` (PDF parsing = new attack surface).

## G3 Sat 23:00 (pulled forward from Sun 10:30) – projected score 7.8/10 (previous: 7.6 at G2, ↑)

I checked this on the M1 at `d0d020e` plus my uncommitted doc/UI-text changes. **Not run by me:** app UI, airplane mode, the M2 Pro.

**Hard gates: 9/11 (↑1).** #3 now ✅ on B's evidence (`docs/security/evidence/lsof-20261128-221154.txt`, "Wi-Fi: Off", smoke 18/18; vm08 toggle base hoch → tuned notfall on the demo Mac). Still open: #9 video · #11 submission.

**Automated checks (A, M1)**
```
PASS  shared/test_prompt_format.py: 18 passed
PASS  check_eval: 80 test cases have all fields and valid labels
PASS  check_eval: test ids are unique
PASS  check_eval: no near duplicates test vs 114 train texts (seeds + training/offlinic-v1/train.jsonl;
      the 3,861-row platform download is not on this machine, G2 checked it: PASS)
PASS  no *.gguf / .env tracked; no tracked file > 10 MB
PASS  http(s):// in app/*.py + app/ui: only http://{HOST} (app/main.py:106)
PASS  WCAG contrast, 36 token pairs per theme: min light 4.67 · dark 5.11 · contrast 7.23 (AA = 4.5)
```

**Changed since G2 (A):**
- `docs/EVAL.md` limitations now cover two things: summaries can be wrong even when the priority is right (vm08 "Insulinlos" vs "injected twice"), and the te04 miss.
- `docs/TECH_STACK.md` has a new section "Data handling and retention": what is stored where, how it is protected, and how to delete it. Automatic deletion is **not built** and the section says so.
- UI German: "Fragen zu dieser Nachricht" (formal address, like the rest of the UI), "Mittelwert" instead of "Mittel" (that clashed with priority *mittel*), and a queue sentence that no longer reads "1 Nachricht(en) werden".

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 TECH (deep) | 8.5 | 3/11 → 10/11 emergency recall, JSON 6/60 → 60/60, toggle vm08 live on the demo Mac (B) | te04; not seen by me in the UI |
| 2 Usefulness (deep) | 7.5 (↑) | README time-saved estimate, labeled as an estimate (6dc3c05) | PVS only via folders |
| 3 Creativity (deep) | 7 | voicemail channel, injection case, offline proof | only visible once the video exists |
| 5 Doctor (deep) | 7 | 112 hint, te04 and summary errors disclosed | te04 not red |
| 6 MFA (deep) | 7 | shortcuts J/K/E, reason shown when the safety net raises | alarm fatigue cannot be measured at this n |
| 7 Patient (deep) | 8 | vm08 red in ~6–7 s on screen (B) | – |
| 8 Compliance (deep) | 8.5 (↑) | retention section + SQLCipher/Keychain/audit log | automatic deletion not built |
| 11 ML skeptic (deep) | 7.5 | limitations complete, label fixes documented | label review not blind to Gemini |
| 14 UX / a11y (deep) | 7.5 (↑) | contrast measured (all ≥ 4.67), German proofread | projector not tested |
| 16 Vibes (deep) | 6 | strong story; caption fixed to "~6 s" | no video, `--demo` not rehearsed |
| 17 Finale (deep) | 5 | roadmap in QA_DRILL | no sourced market number, no price |
| 4, 9, 10, 12, 13, 15 | as G2 / per B | – | – |

Projected = 0.4 × 8.5 + 0.3 × 7.5 + 0.3 × 7 = **7.8**.

**Key numbers (unchanged):** emergency recall base 3/11 · tuned 10/11 · Gemini 11/11 · false alarms 0/49 · category 41 → 56/60 · JSON valid 6 → 60/60 · tuned p50 1.14 s (M2 Pro).

**TOP 5 fixes (points per minute)**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Record the video (frame vm08 on priority/action, not the summary) | 9-gate, 3, 16 | 60 | A+B |
| G5 airplane rehearsal incl. `--demo` fallback | 16 | 20 | A+B |
| Ask on Discord whether dev-only use (Gemini/Gradium) counts toward the 4 partner techs | 4 | 2 | A |
| Auto-delete `erledigt` messages + audio after N days (setting) | 8 | 30 | B (after freeze: no) |
| One sourced market number for the finale pitch | 17 | 15 | A |

**For B:** (1) My retention section says nothing is deleted automatically. If you build auto-delete, update the table in `docs/TECH_STACK.md` or tell me. (2) I changed only `app/ui/i18n.js` strings and `brand-demo.html`, not `app.js`.

## G2 Sat 22:10 (pulled forward from Sun 09:00) – projected score 7.6/10 (previous: 7.4 at G1b, ↑)

I checked this at commit `d6d1d7b` on the M1 (8 GB) by reading files, running A's checks and running the Layer-4 cold read. B's evidence for the tuned toggle, preflight and fresh clone comes from B's status message and `b2aa303`. **Not run by me:** the app UI, the airplane-mode run, any app run on the M2 Pro.

**Hard gates: 8/11 pass (↑1)**. Still open: #3 airplane mode with the UI · #9 video · #11 submission.

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | github.com/ahmetdogn/offlinic, 138 commits, `main` = origin |
| 2 | README setup from a fresh clone | ✅ (↑ from ◐) | B `b2aa303`: fresh clone of `main`, no pip cache, `setup.sh` 9 min, `preflight.sh` ALL PASS in 53 s, 0 non-localhost sockets in 34 lsof samples (README "Setup"); 8 GB M1 `--small` run in README, 18/18 smoke |
| 3 | Airplane mode, UI, demo Mac | ❌ | not run yet; next step, B is ready to `--save` |
| 4 | Zero outbound connections | ✅ | static: only `http://{HOST}` (`app/main.py:106`) in `app/*.py` + `app/ui/*`; B's lsof: 0 in 29 + 34 samples. Airplane `--save` evidence missing (`docs/security/evidence/` does not exist yet) |
| 5 | No secrets in repo or history | ✅ | key-shape regex over `git log -p --all` (138 commits): 0 hits; `.env` never in any commit |
| 6 | Measured tuned vs base, held-out, reproducible | ✅ | `eval/results.md`: 3/11 → 10/11, JSON 6/60 → 60/60 |
| 7 | ≥ 4 partner techs documented | ✅ | distil labs, chDB, Aikido, Gemini, Gradium in `docs/TECH_STACK.md` |
| 8 | All APIs/tools documented | ✅ | `docs/API.md`, `docs/TECH_STACK.md` |
| 9 | 2-min video | ❌ | Sun 12:00, script `docs/VIDEO_SCRIPT.md` |
| 10 | Synthetic data only, stated | ✅ | README, bold |
| 11 | Submission | ❌ | Sun 13:30 |

**Automated checks (A, M1, `d6d1d7b`)**
```
PASS  shared/test_prompt_format.py: 18 passed
PASS  check_eval: 80 test cases have all fields and valid labels
PASS  check_eval: test ids are unique
PASS  check_eval: no exact/near duplicates test vs 3861 train texts (5-gram Jaccard > 0.5)
PASS  no *.gguf / *.part tracked; no tracked file > 10 MB; .env never committed
PASS  secrets: 0 key-shape hits over full history (gitleaks not installed)
B (M2 Pro, 5325762 + b2aa303): preflight ALL PASS – 55 tests, 18/18 smoke, sha256 OK, fine-tuned sorter installed, 0 non-localhost sockets
B tester: 111 pass, 1 warn (dm05 K⁺ 6.4 → mittel)
```

**Layer 4, cold read (fresh subagent, no context, README top only for step 1):** "what is it" ✅, "why offline" ✅, "key number" ◐ (present but buried among 8 rows plus the judge score). It also found 8 doc problems: emergency count 31 vs 19, a stale "tuned runs on base weights" sentence, a log placeholder, adversarial false alarms left out, latency M1 2.6 vs 3.8 s unexplained, Whisper row without a source, "we prove it", and the base model being faster but never mentioned. **All fixed in `d6d1d7b`.** The README now opens with a headline key result, and the safety net is stated honestly as adding 0 measured catches.

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 distil track TECH (deep) | 8.5 (↑) | B: the installed tuned model reproduces `eval/runs/tuned.jsonl` 12/12 (it1: 0/12); live toggle dm21 base Spam/niedrig → tuned Termin/notfall, dm13/dm26 hoch → notfall; tuned p50 1.14 s on the M2 Pro | toggle not seen by me in the UI; one miss (te04) |
| 2 Usefulness (deep) | 7 | inbox mail + voicemail, red with reason, chat, translation, cockpit | no labeled time-saved estimate; PVS only via folders |
| 3 Creativity (deep) | 7 | voicemail channel with Whisper noise, injection case, raise-only net, offline check | not visible until the video exists |
| 4 Sponsors | 8 | Aikido 25 findings, chDB real queries, Gemini cost measured (~$2.7/1,000) | – |
| 5 Doctor (deep) | 7 | 112 hint, assists-never-decides, te04 disclosed | te04 missed by model and net; dm05 (K⁺ 6.4) → mittel in B's tester |
| 6 MFA (deep) | 7 (↑) | B tester: chat answers in the UI language, MT label, 111 pass | dm05 under-triaged; alarm fatigue untestable at this n |
| 7 Patient (deep) | 8 | new demo voicemails 07 (asthma) and 08 (low blood sugar) both red with tuned, in the real app on the M1 | – |
| 8 Compliance (deep) | 8 | SQLCipher + Keychain, audit log, MDR wording | retention/deletion policy still not written |
| 9 Red team | 8 | per B | – |
| 10 Offline auditor | 8 | static + lsof, 0 sockets | airplane-mode `--save` file |
| 11 ML skeptic (deep) | 7.5 (↑) | demo voicemails 07–10 replaced by demo-only scripts (not held-out, max 5-gram Jaccard 0.19); safety-net column stated as 0 gain; count fixed; base faster disclosed | label review not blind to Gemini; one team wrote seeds and test set |
| 12 Fresh clone | 7.5 (↑) | 9 min, ALL PASS (B); M1 8 GB `--small` documented | not timed by me |
| 13 Code quality | 7 | per B | Aikido leftovers (duplicate import) |
| 14 UX / a11y (deep) | 7 | icon + text NOTFALL, EN/DE | contrast not measured; German strings not proofread |
| 15 Performance | 8 | tuned 1.14 / 1.07 s, RTF 0.12, start 6.5 s, RSS 6.9 GB (M2 Pro) | p95 on M1 in-app only (3.8 s) |
| 16 Vibes (deep) | 6 | story strong | not rehearsed; no video; `--demo` fallback not rehearsed |
| 17 Finale (deep) | 5 | roadmap + who pays in `docs/QA_DRILL.md` | no sourced market numbers, no price |

Projected = 0.4 × 8.5 + 0.3 × 7 + 0.3 × 7 = **7.6** (vibes 6; side challenges strong).

**Key numbers** (`eval/results.md`, n = 60, 11 emergencies): emergency recall base **3/11** · tuned **10/11** · Gemini **11/11** · rules 7/11; false alarms 0/49 for all; category 41/60 → 56/60 (Gemini 55/60); JSON valid 6/60 → 60/60; tuned p50 1.14 s on the M2 Pro vs Gemini 5.5 s; Gemini ~$2.7 per 1,000 messages, local 0 € API cost.

**TOP 5 FIXES (points per minute)**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Airplane-mode run with the UI on the M2 Pro + `offline_check.sh --save` → `docs/security/evidence/` | 3, 10 (hard gate 3) | 15 | B + A |
| ~~Swap demo voicemails 07–10~~ **done** (`bcea51f`, README `7bb1cdc`): `--demo` replay on the M1, 07 and 08 red, 09 Rezept/hoch, 10 Pharma/niedrig; on 08 base says hoch, tuned NOTFALL (use 08 for the video toggle) | 11, 16 | – | A |
| Time-saved estimate, **labeled as an estimate**, with the assumptions written out (messages/day × minutes saved), in README + pitch | 2, 17 | 15 | A |
| Retention/deletion policy in two sentences in `docs/security/SECURITY.md` (what is kept, how "delete" works) | 8 | 10 | B |
| Q&A drill out loud once (`docs/QA_DRILL.md`), especially "te04 miss" and "is it significant at n = 11" | 16, 17 | 15 | A + B |

**Demo voicemails 07–10 swapped and verified (Sat 22:15, M1 8 GB)**
The four new Gradium files are demo-only scripts in `app/demo/voicemail_scripts.jsonl`. `eval/make_demo_voicemails.py check` passes: the highest 5-gram Jaccard against 3,941 test, seed and train texts is 0.19. Each file went through the app's own `Engine` (Whisper `small`, then both sorters, without the chat model):

| file | expected | base | tuned | safety net |
|---|---|---|---|---|
| 07 asthma, child, blue lips (panicked, noise) | Termin / notfall | unklar / notfall (JSON repaired) | **Termin / notfall** | no hit |
| 08 hypoglycaemia, barely rousable (panicked) | Termin / notfall | Termin / **hoch** ✗ | **Termin / notfall** | no hit |
| 09 urgent repeat prescription | Rezept / hoch | Rezept / hoch | Rezept / hoch | – |
| 10 pharma rep (bored) | Pharma / niedrig | Pharma / mittel ✗ | **Pharma / niedrig** | – |

Tuned gets 4/4 and base 1/4 fully right. All 4 tuned outputs are valid JSON; all 4 base outputs needed repair. **Voicemail 08 is the cleanest live toggle for the video**: base hoch → tuned notfall, a real emergency the base model misses. Whisper got the content right. Its errors were names only ("Pol", "NoWarmt", "Sprei"). Latency on the 8 GB M1 with both sorters loaded was 4.3–8.6 s per call, slower than the eval run's 2.6 s p50, probably due to memory pressure. Re-measure on the M2 Pro.

**Findings for the partner (B)**
- `app/safety.py` matched nothing on voicemail 07 ("kriegt … kaum noch Luft", "kann nicht mal mehr ganze Sätze sprechen", "Lippen … bläulich") or 08 (diabetic, "kaum noch wach"). The README says the rules cover shortness of breath, so 07 looks like a pattern gap. Only the model caught both. Do not tune the rules on held-out cases, but this is demo data, so it is fair game.
- Consider using voicemail 08 for the toggle shot in `docs/VIDEO_SCRIPT.md`, which is your file.
- dm05 (lab value K⁺ 6.4, potassium) → `mittel`, from your tester. A potassium of 6.4 is clinically urgent, so that is under-triage. It is a demo mail, not a test case, so we should not change it to fit. Either keep dm05 out of the video, or show it as an honest limitation.
- `docs/security/evidence/` does not exist yet. The airplane-mode `--save` output belongs there and gets linked from README gate 4.
- `review/from_B.md` still ends at G1 (21:20). Please add your G2 delta, mainly the toggle screenshots, so both scorecards cite the same evidence.

**Decision, not a fix:** iteration 3 on B's $200 for te04-style cases (bleeding on anticoagulants). It would need a fresh eval and doc rewrite, and the test set must stay frozen. The earliest it could land is Sun morning, which risks the 12:00 freeze for +1/11 at best. My recommendation is **no**: keep te04 as the disclosed miss.

## G1b Sat 22:00 – projected score 7.4/10 (previous: 7.2 at G1, ↑)

Delta review after three fixes (commits `4dca37e`, `b0d66ee`, plus B's `ef0430f` and `4081c87`). Checked in the repo and from the files; I did not run the app UI, the airplane-mode run or a fresh clone.

**Hard gates: 7/11 pass, unchanged** – FAILS/OPEN: #3 airplane mode with the UI · #9 video · #11 submission; #2 still partial (re-time after the `setup.sh` changes).

| Fix from G1 | Status | Evidence |
|---|---|---|
| Tuned GGUF installed and benchmarked on the demo Mac (M2 Pro) | ✅ by B | `bench/results.md` 21:41: tuned p50 1.14 s mail / 1.07 s voicemail, base 0.94 s; peak RSS 6.87 GB; `app/models/sorter-tuned.gguf` present on both Macs now |
| Iteration-2 judge score recorded | ✅ A | log, README, EVAL.md: base 0.503 → tuned 0.875 (iteration 1: 0.857), 40/40 emergencies on the platform split |
| Gemini cost row filled | ✅ A | about $2.7 per 1,000 messages at the list price (thinking tokens measured separately); method in `docs/EVAL.md` |
| 8 GB M1 run | ◐ | B's commit `4081c87` says "8 GB tested on M1 (--small)"; I have not re-run it |
| Chat answers in the UI language | ✅ | `sprache: I.get()` in `app/ui/app.js:577` since `abbcd33` (not re-tested in the UI) |
| Demo Mac named correctly | ✅ | M2 Pro in `EVAL.md` and this file |

| Perspective | G1 | Now | Why |
|---|---|---|---|
| 1 distil track TECH | 7.5 | 8 | shipped model's score now documented, tuned installed and measured on the demo Mac, cost row measured; still no live base↔tuned toggle verified in the UI |
| 4 Sponsors | 8 | 8 | Gemini cost now measured, not "n/a" |
| 11 ML skeptic | 7 | 7 | unchanged: label review not blind to Gemini; demo voicemails 07–10 are held-out cases |
| 12 Fresh clone | 6.5 | 6.5 | 8 GB claim unverified by me; re-time still open |
| 15 Performance | 7.5 | 8 | tuned p50 1.1 s on the M2 Pro, RTF 0.12, start 6.5 s, RSS 6.87 GB |
| all others | – | unchanged | |

Projected = 0.4 × 8 + 0.3 × 7 + 0.3 × 7 = **7.4** (vibes 6).

**Key numbers** (unchanged, `eval/results.md`, n = 60, 11 emergencies): emergency recall base **3/11** · tuned **10/11** · Gemini **11/11** · rules 7/11; false alarms 0/49 for all; category 41/60 → 56/60; JSON valid 6/60 → 60/60. New: tuned p50 1.1 s on the M2 Pro; Gemini about $2.7 per 1,000 messages.

**TOP 5 FIXES now**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Airplane-mode run with the UI + `offline_check.sh --save` on the M2 Pro | 3, 10 | 15 | B + me |
| Look at the UI toggle with the tuned GGUF: base vs tuned on demo voicemail 07 (anaphylaxis), screenshot for the video | 1, 16 | 10 | B + me |
| Replace or label demo voicemails 07–10 (they are held-out cases) | 11 | 15 | A |
| Fresh-clone timed re-test after the `setup.sh` changes | 12, 2 | 20 | B |
| Cold-read jury agent on the README top, then fix what it can't answer | 2, 3, 17 | 15 | A |

**Not done:** the Layer-4 cold read, the video check (no video), the Q&A drill.

## G1 Sat 21:45 – projected score 7.2/10 (previous: none; B's G1 says 7.0)

Evidence below was checked in the repo at commit `5325762` on 2026-11-28 ~21:40 (M1, 8 GB). Not run from here: the airplane-mode UI run, the fresh-clone setup, any app run on the M2 Pro, the cold-read jury agent.

**Hard gates: 7/11 pass** – FAILS/OPEN: #3 airplane mode with the UI · #9 video · #11 submission. #2 is partial (README steps were last timed before the Aikido `setup.sh` changes).

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Repo public, full source | ✅ | github.com/ahmetdogn/offlinic, 126 commits, `main` in sync with origin |
| 2 | README setup from a fresh clone | ◐ | B timed 10 min at 18:25; `setup.sh` changed after that → re-test |
| 3 | Airplane mode, UI, M2 Pro | ❌ | not run |
| 4 | Zero outbound connections | ✅ | `app/*.py` + `app/ui/*` contain no external URL (only `http://{HOST}` in `app/main.py:106`); B's lsof: 0 non-localhost sockets in 26 samples. `--save` run in airplane mode still pending |
| 5 | No secrets in repo or history | ✅ | pattern scan over `git log -p --all` (Google, OpenAI, HF, Groq key shapes): 0 hits; `.env` never in any commit; `.env` is chmod 600, in `.gitignore` |
| 6 | Measured tuned vs base, held-out, reproducible | ✅ | `eval/results.md`: emergency recall 3/11 → 10/11, JSON-valid 6/60 → 60/60; `eval/run_eval.py score` reproduces |
| 7 | ≥ 4 partner techs documented | ✅ | distil labs, chDB, Aikido, Gemini, Gradium all in `docs/TECH_STACK.md` |
| 8 | All APIs/tools documented | ✅ | `docs/API.md`; the SQLCipher/Keychain/ffmpeg/Offlinic.app rows B flagged as missing are now in `TECH_STACK.md` (lines 30–35) |
| 9 | 2-min video | ❌ | script ready (`docs/VIDEO_SCRIPT.md`), not recorded |
| 10 | No real patient data; README says synthetic | ✅ | README states it in bold |
| 11 | Submission | ❌ | Sun 13:30 |

**Automated checks (A's side)**
```
PASS  80 test cases have all fields and valid labels
PASS  test ids are unique
PASS  no exact/near duplicates test vs 3861 train texts (5-gram Jaccard > 0.5)
PASS  shared/test_prompt_format.py: 18 passed
PASS  .gitignore keeps *.gguf / *.wav / .env out; git ls-files shows only the 10 demo wavs under app/demo/voicemails/
PASS  models: sha256 of local tuned (e8ff4a4b…) and base (079397b7…) GGUFs match scripts/models.sha256; both HF URLs return HTTP 200
NOT RUN  preflight.sh (needs app deps, only on B's Mac), gitleaks (not installed; regex scan used instead)
```

| Perspective | Score | Evidence | Biggest gap |
|---|---|---|---|
| 1 distil track TECH (deep) | 7.5 | same prompt + parser for base/tuned/Gemini/rules; hand-written set; counts + Wilson CIs + confusion matrices; adversarial 0/8 → 8/8; audio 3/5 → 5/5; tuned vs Gemini 10/11 vs 11/11 framed honestly; failure analysis (`te04`) now in EVAL.md | the judge score for the shipped **iteration-2** model is not recorded: README and EVAL.md still quote iteration-1's 0.857; live toggle not yet shown with the tuned GGUF |
| 2 Usefulness (deep) | 7 | inbox with mail + voicemail, red emergencies with reason, chat, translation of foreign calls, cockpit | no time-saved estimate, no PVS story beyond folders |
| 3 Creativity (deep) | 7 | voicemail channel with Whisper-noise data, hard negatives, prompt-injection case, offline proof, raise-only safety net | novelty not yet visible in a video |
| 4 Sponsors | 8 | Aikido 25 findings fixed/justified; chDB with real queries; Gemini + Gradium used for eval only | Gemini cost/1,000 messages still "n/a" in `results.md` (price env vars unset) |
| 5 Doctor (deep) | 7 | safety net only raises; 112 hint; "assists, never decides" | one missed emergency (`te04`, anticoagulated patient bleeding) and the net does not catch it; 10/11 has CI 0.62–0.98 |
| 6 MFA (deep) | 6.5 | reason shown on red items, keys, done in 1 click; chat now sends `sprache: I.get()` (`app.js:577`) | UI chat not re-tested after that fix; false alarms 0/49 but small n |
| 7 Patient (deep) | 8 | chest-pain voicemail red in ~3–4 s per B; local only | – |
| 8 Compliance (deep) | 8 | SQLCipher + Keychain, audit log, no telemetry, MDR wording in README | retention/deletion policy not written |
| 9 Red team | 8 | per B | – |
| 10 Offline auditor | 8 | static scan clean; lsof per B | airplane-mode `--save` evidence |
| 11 ML skeptic (deep) | 7 | leakage check passes; label fixes listed; limitations section; small n stated | label review "was not blind to Gemini's outputs" (disclosed in EVAL.md); demo voicemails 07–10 are held-out cases (B's finding); one Whisper-noise style, one team |
| 12 Fresh clone | 6.5 | B: 10 min, sha256-pinned | re-test after `setup.sh` change; **8 GB Mac untested**; this Mac has a partial `app/models/sorter-tuned.gguf.part` and no tuned model installed |
| 13 Code quality | 7 | typed modules, tests, small commits | per B: Aikido patches left a duplicate import and repeated literals |
| 14 UX / a11y (deep) | 7 | icon + text for NOTFALL, EN/DE UI, calm theme, "maschinell übersetzt" label | contrast not measured; German strings not proofread end to end |
| 15 Performance | 7.5 | tuned p50 2.6 s, p95 3.2 s on the eval Mac; Whisper RTF 0.08 (audio eval) | tuned Q4 not benchmarked on the M2 Pro; no M1 numbers |
| 16 Vibes (deep) | 6 | strong story: Wi-Fi off → panicked call → red in seconds | not rehearsed, no video, `--demo` replay fallback untested by me |
| 17 Finale (deep) | 5 | who pays and roadmap in `docs/QA_DRILL.md` | no sourced market numbers, no price; none will be invented |

Projected = 0.4 × 7.5 + 0.3 × 7 + 0.3 × 7 = **7.2** (vibes 6; side challenges: Aikido + ClickHouse strong, Gemini/Gradium used honestly as dev-only).

**Key numbers** (n = 60 held-out, 11 emergencies; `eval/results.md`, prompt v1, temperature 0)
- Emergency recall: base **3/11** · tuned **10/11** (= tuned+safety) · Gemini **11/11** · rules 7/11
- False alarms: 0/49 for every setup; adversarial set: 1/12 for base, tuned and Gemini
- Category accuracy 41/60 → 56/60 (Gemini 55/60) · priority 28/60 → 49/60 (Gemini 51/60)
- JSON valid without repair: 6/60 → 60/60
- Latency p50 (p95): base 2.3 s (2.9) · tuned 2.6 s (3.2) · Gemini 5.5 s (12.7)
- Audio end to end (n = 5 emergencies): 3/5 → 5/5; Whisper WER 0.103 mean

**TOP 5 FIXES (points per minute)**
| Fix | Perspective | Min | Owner |
|---|---|---|---|
| Install the tuned GGUF on the M2 Pro (`scripts/setup.sh` now fetches it from HF); confirm the base↔tuned toggle shows a difference in the UI | 1, 15, 16 | 15 | B |
| Airplane-mode run with the UI + `offline_check.sh --save` | 3, 10 | 15 | B + me |
| Record iteration-2's distil labs judge score in `training/log.md`, README, EVAL.md (all three quote iteration 1) | 1, 11 | 10 | A |
| Fresh-clone timed re-test after the Aikido `setup.sh` changes, plus one run on the 8 GB M1 | 12, 2 | 20 | B + A |
| Fill the Gemini cost/1,000 row from the pricing page, or label it "not measured" | 1, 4 | 10 | A |

**Findings for the partner**
- `app/models/sorter-tuned.gguf.part` on the M1 is an interrupted download; the tuned model is not installed there. That is local, not in git.
- Demo voicemails 07–10 reuse held-out test cases (your own finding #11). If they are shown in the video, say so or replace them, otherwise the ML skeptic will say they are test data.
- `preflight.sh` could not be run on the M1 (no app deps). I need your latest PASS/FAIL output pasted here for G2.

**Not done in this review:** Layer 4 cold-read with a fresh subagent, video check (no video), Q&A drill rehearsal. Do the cold read right after the README top is final.
