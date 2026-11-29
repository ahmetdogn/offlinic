# Submission checklist – target 13:30, hard limit 14:00 (Sun 29 Nov)

Shared by A and B: tick the boxes (`[x]`) and push. Open the submission form once at the start and check its fields against this list.

## By 12:00 – rehearsal passed (G5 = GO)
- [ ] B has ticked the 8-step G5 checklist on the demo Mac (`review/from_A.md` → G5), ✅ in `review/from_B.md`
- [ ] New lsof evidence in `docs/security/evidence/`, pushed
- [ ] From here: **no app commits**

## 12:00–12:45 – video (Loom, on the demo Mac)
- [ ] UI switched to **English** in the language menu; light theme, full screen, Do Not Disturb on, Dock hidden
- [ ] Flow as in `docs/VIDEO_SCRIPT.md`: problem (§ 203) → **Wi-Fi visibly off** → emergency voicemail red at the top → base ↔ tuned toggle (dm21) → search + chat → eval table → cockpit + Aikido + "runs fully offline"
- [ ] Key number **3/11 → 10/11** on screen for at least 3 s
- [ ] English captions for every German UI moment
- [ ] **No 2FA QR code, no secret, no SMS code** on screen
- [ ] Length **≤ 2:00**, audio understandable, opens with the problem, not the logo

## 12:45–13:00 – repo final
- [ ] `main` is current and `scripts/preflight.sh` is ALL PASS on exactly this commit
- [ ] Video link near the top of `README.md` (one line, committed by B)
- [ ] README top answers in 60 s: what is it, why offline, key number, how to run it
- [ ] README says "all data is synthetic", lists the partner technologies and links TECH_STACK, EVAL, API and SECURITY
- [ ] No `.env`, `*.gguf` or secrets in the repo
- [ ] Optional: tag the submitted commit: `git tag submission && git push origin submission`

## 13:00–13:15 – airplane-mode rehearsal with the live pitch flow (if not done before the video)
- [ ] Full run with Wi-Fi off; both know the `--demo` replay fallback

## 13:15–13:30 – submit
- [ ] Project name **Offlinic**, tagline "Your practice inbox. Sorted by AI. Never online.", track **distil labs – Going Offline**
- [ ] Repo link `https://github.com/ahmetdogn/offlinic` + Loom link
- [ ] Partner technologies (≥ 4): distil labs, ClickHouse/chDB, Aikido, Gemini, Gradium (plus Tavily, Vonage)
- [ ] Side challenges, if the form asks: Aikido "Most Secure Build", ClickHouse "Best Build on ClickHouse"
- [ ] Both team members with name and GitHub account
- [ ] **Open both links in an incognito window, logged out**: repo publicly readable, Loom set to "anyone with the link"
- [ ] Submit, **screenshot the confirmation**, share it in the team chat

## After submission
- [ ] No more commits to `main` (or only after asking the organizers)
- [ ] Go through the answers in `docs/QA_DRILL.md` out loud once
- [ ] Open the KBV link (~56,000 GPs) once and check the number
- [ ] Finale pitch (5 min): Mac charged, fresh demo data, `--demo` ready

**Buffer:** if something breaks, priority is repo link + video submitted > video quality > extras. Submit **by 13:50 at the latest**, whatever the state.
