# Submission checklist – target 13:30, hard limit 14:00 (Sun 29 Nov)

Shared by A and B: tick the boxes (`[x]`) and push. Open the submission form once at the start and check its fields against this list.

## By 12:00 – rehearsal passed (G5 = GO)
- [x] B has ticked the 8-step G5 checklist on the demo Mac (`review/from_A.md` → G5), ✅ in `review/from_B.md`
- [x] New lsof evidence in `docs/security/evidence/`, pushed
- [x] `pypdf` installed on the demo Mac; `eval/check_attachments.py` → **PASS 14/14**, at14 red, at13 calm (B, M2 Pro, `4e2c57d`, table in `review/from_B.md` G5; **with the 1.7B sorter**; the shipped 4B (`ea096df`) and later `engine.py` / `ingest.py` commits came after this run, so it does **not** describe the shipped model). Say "in our test", never "catches emergencies in attachments"
- [ ] Optional: re-run `eval/check_attachments.py` on the demo Mac with the shipped 4B (~2 min) and paste the table in `review/from_B.md`; until then, attachment results in Q&A are "with the 1.7B" only
- [ ] Optional: audio end to end with the shipped 4B, `eval/run_eval_audio.py` (1.7B: 3/5 → 5/5); paste the result in `review/from_B.md`
- [ ] Optional: summary judge with the shipped 4B, `eval/run_eval.py score --judge` (1.7B: 2.67 → 3.60; needs the Gemini key); paste the result in `review/from_B.md`
- [x] PDF demo mail dry run: `scripts/make_demo_pdf_mail.py` → open "Labor Nord" → **Translate → English**: mail **and** PDF text in English. Do it in the app session you record in (the translation is then cached)
- [ ] **2FA re-check on the demo Mac before recording (~10 min, B):** after G5 the 2FA code changed twice (`2af0811` Vonage → offline recovery codes; an SMS login was added and reverted, `9ea90bb` / `4aed986`). `git pull` (must include `4aed986`) → `scripts/preflight.sh` ALL PASS → Wi-Fi off → fresh start → set up 2FA (recovery codes on paper, **never filmed**) → log out → PIN + app code → inbox → (optional, off camera: one recovery code once; it is used up) → voicemail red → dm31 toggle (base hoch → tuned notfall; needs the 4B files from setup.sh) → `scripts/offline_check.sh --save`, evidence pushed. Same steps as the note at the top of `review/from_B.md`: tick both
- [ ] From here: **no app commits**

## 12:00–12:45 – video (Loom, on the demo Mac)
- [ ] UI switched to **English** in the language menu; light theme, full screen, Do Not Disturb on, Dock hidden
- [ ] Flow as in `docs/VIDEO_SCRIPT.md`: problem (§ 203) → **Wi-Fi visibly off** → emergency voicemail red at the top → base ↔ tuned toggle (dm31) → search + chat → eval table → **translate the PDF demo mail (mail + PDF text)** → cockpit + Aikido + "runs fully offline"
- [ ] Key number **15/19 → 19/19** on screen for at least 3 s: film `docs/video_eval_slide.html` full screen (or use `docs/video_eval_slide.png`)
- [ ] English captions for every German UI moment: load `docs/video_captions_en.srt` (22 cues, incl. the PDF lab report at 1:38–1:50); re-time if the cut differs from the shot list
- [ ] **No 2FA QR code, no secret, no recovery codes** on screen
- [ ] No claim that the safety net covers attachments, that scans/photos are read (no OCR), or that the held-out eval numbers include attachments (the attachment check is separate). The attachment-check result (PASS 14/14, PDF-only emergency red) is **Q&A only**: not in the video, the captions or the eval slide (one tested case; `docs/VIDEO_SCRIPT.md` "Do not")
- [ ] Length **≤ 2:00**, audio understandable, opens with the problem, not the logo

## 12:45–13:00 – repo final
- [ ] `main` is current and `scripts/preflight.sh` is ALL PASS on exactly this commit
- [ ] Video link near the top of `README.md` (one line, committed by B)
- [ ] README top answers in 60 s: what is it, why offline, key number, how to run it
- [ ] PDF attachments described consistently (already done, spot-check only): README "Safety net and limits", `docs/API.md`, `docs/EVAL.md` "Attachment check" + Limitations, `docs/TECH_STACK.md`, `docs/security/SECURITY.md` rows 16–17, `docs/QA_DRILL.md`, `docs/BRAND.md`, `docs/VIDEO_SCRIPT.md`, `docs/video_captions_en.srt`
- [x] Aikido rescan of the files changed since `f15207f`: **done** at `845dd0d` (0 secrets, 0 new findings, 3 known false positives; no code change after that), "Follow-up rescan" in `docs/security/SECURITY.md` (#39)
- [ ] README says "all data is synthetic", lists the partner technologies and links TECH_STACK, EVAL, API and SECURITY
- [ ] No `.env`, `*.gguf` or secrets in the repo
- [ ] Optional: tag the submitted commit: `git tag submission && git push origin submission`

## 13:00–13:15 – airplane-mode rehearsal with the live pitch flow (if not done before the video)
- [ ] Full run with Wi-Fi off, including one PDF mail (read + translated offline); both know the `--demo` replay fallback

## 13:15–13:30 – submit
- [ ] Copy the form texts from `review/SUBMISSION_TEXTS.md` (fill in the Loom link)
- [ ] Decide before pasting: the Gradium block (audio end to end 3/5 → 5/5) and the Gemini block (summary judge 2.67 → 3.60) quote **1.7B** results, marked "not yet run for the shipped 4B". Keep them as marked, re-run for the 4B (`eval/run_eval_audio.py`, `eval/run_eval.py score --judge`) if there is time, or drop the numbers from those two blocks
- [ ] Project name **Offlinic**, tagline "Your practice inbox. Sorted by AI. Never online.", track **distil labs – Going Offline**
- [ ] Repo link `https://github.com/ahmetdogn/offlinic` + Loom link
- [ ] Partner technologies (≥ 4): distil labs, ClickHouse/chDB, Aikido, Gemini, Gradium (plus Tavily)
- [ ] Side challenges, if the form asks (five apply): Aikido "Most Secure Build", ClickHouse "Best Build on ClickHouse", Gradium "Best use of voice with Gradium" (voicemail audio test set + demo voicemails), Google DeepMind "Best use of Gemini" (cloud comparison in the eval), Tavily "Best use of Tavily" (safety-net audit against official health sites). One ready-to-paste block per challenge in `review/SUBMISSION_TEXTS.md` → "Side challenges" (all five; numbers checked against `eval/results.md` / `results_audio.md`). Vonage is no longer used: do not enter its challenge
- [ ] Both team members with name and GitHub account
- [ ] **Open both links in an incognito window, logged out**: repo publicly readable, Loom set to "anyone with the link"
- [ ] Submit, **screenshot the confirmation**, share it in the team chat

## After submission
- [ ] No more commits to `main` (or only after asking the organizers)
- [ ] Go through the answers in `docs/QA_DRILL.md` out loud once (new: attachments, "did you test attachments?", "what if the emergency is only in the PDF?", malicious PDF, English pivot, no OCR; the short versions are in `docs/VIDEO_SCRIPT.md` "Likely Q&A on attachments")
- [ ] Open the KBV link (~56,000 GPs) once and check the number
- [ ] Finale pitch (5 min): Mac charged, fresh demo data, `--demo` ready; deck `docs/pitch_deck.html` (offline, N = speaker notes, F = full screen); check the KBV numbers on slide 2 first
- [ ] Right before the finale (app running, Wi-Fi off): `scripts/make_demo_pdf_mail.py` → open "Labor Nord" → **Translate → English** once, so live demo step 4 (PDF lab report) comes from the cache. No "catches emergencies in attachments" on stage: that stays Q&A only (one tested case). The two spoken PDF one-liners are word-for-word the same in `docs/QA_DRILL.md` (spoken short answers → Safety) and the "Trust" slide notes; if you reword one, change QA_DRILL first and copy it to the deck

**Buffer:** if something breaks, priority is repo link + video submitted > video quality > extras. Submit **by 13:50 at the latest**, whatever the state.
