# Submission form texts (copy and paste)

All numbers from `eval/results.md`, `eval/results_audio.md`, `bench/results.md`, `training/log.md` and
`docs/security/SECURITY.md`. Pick the block that fits each form field. Fill in the Loom link before submitting.

## Project name
Offlinic

## Tagline / one-liner
Your practice inbox. Sorted by AI. Never online.

## Short description (252 characters)
Offlinic sorts a medical practice's emails and voicemails with a 4B model fine-tuned via distil labs, entirely on the practice's Mac with Wi-Fi off. Emergencies go to the top in red: 19 of 19 caught on hand-written test data (base: 15), 0 false alarms.

## Track
distil labs – Going Offline

## Problem
Every morning a German GP practice opens dozens of emails and answering-machine voicemails, and an emergency can sit far down the queue. AI could sort this in seconds, but patient messages are covered by medical confidentiality (§ 203 German Criminal Code) and are health data under GDPR Art. 9, so sending them to a cloud AI is not an option.

## Solution
Offlinic is a macOS app that runs entirely on the practice's own Mac. Emails (including the text of PDF attachments) and voicemails come in. Whisper transcribes the voicemails locally, and a 4B model (Qwen3-4B-Instruct) fine-tuned with distil labs sorts every message into category, priority, action, deadline and a one-line summary. Possible emergencies jump to the top in red, with the reason. A rule safety net for red-flag symptoms can only raise a priority, never lower it. A human reads and decides every message: Offlinic is inbox triage, not diagnosis.

## How it works
One Python process: a pywebview window → FastAPI on 127.0.0.1 only → models loaded in-process (llama-cpp-python with Metal, whisper.cpp) → SQLite + FTS5 encrypted with SQLCipher for messages and search → embedded ClickHouse (chDB) for the practice cockpit. There is no server, no telemetry and no outbound connection at runtime. The two-factor login, including recovery codes, is checked on the Mac too.

## Results
60 hand-written held-out messages plus 20 adversarial ones, never used in training; same prompt and parser for every model.
- Shipped 4B, emergencies caught: base **15/19 → fine-tuned 19/19** (held-out 10/11 → 11/11, hidden emergencies and prompt injections 5/8 → 8/8), 0 false alarms in 49 routine messages (Gemini in the cloud: 11/11, but the data leaves the device). The base 4B rated stroke signs and a misspelled chest-pain voicemail only "high".
- 4B priority 77% → 87%, deadline 87% → 93%, valid JSON 60/60; distil labs score 0.799 → **0.940, on par with the teacher (0.931 ±0.004)**
- The 1.7B shows the training effect most clearly: emergencies 3/11 → 10/11, valid JSON 6/60 → 60/60, hidden emergencies 0/8 → 8/8, real phone audio end to end 3/5 → 5/5
- ~6 s per message on an 8 GB MacBook (one copy of the 4B serves sorting and chat); €0 API cost vs $2.73 per 1,000 messages for Gemini
- 0 outbound connections, measured with lsof while classifying, transcribing and chatting with Wi-Fi off

## Partner technologies
- **distil labs:** turned 57 hand-written seeds into 3,598 validated training rows over three iterations, measured the teacher target, and fine-tuned seven small models; the best, Qwen3-4B-Instruct (0.940, on par with the teacher's 0.931 within noise), runs in the app as a LoRA adapter.
- **ClickHouse (chDB):** embedded in the app for the practice cockpit (volume per category, emergencies, response times, model latency) and for eval and benchmark runs as tables. Runs offline.
- **Aikido:** scans the repo for code, dependencies, secrets and IaC. The repo scan is at 0 critical / 0 high / 0 medium / 0 low after fixes; before/after in `docs/security/SECURITY.md`.
- **Gemini:** development and evaluation only. It drafted hard training examples (corrected by hand), served as the cloud comparison model, and acted as the summary judge. Never used in the app.
- **Gradium:** voiced our hand-written voicemail test set in 19 German voices for the end-to-end audio eval. Development only.
- **Tavily:** audited the red-flag safety net against official health guidance pages. Development only.

## Side challenges (if the form asks)
- **Aikido – Most Secure Build:** threat model, SQLCipher encryption at rest with the key in the macOS Keychain, API bound to 127.0.0.1 with session token and Host/Origin checks, upload validation, pinned dependencies and model hashes, fully offline 2FA. Aikido findings fixed; before/after in `docs/security/SECURITY.md`.
- **ClickHouse – Best Build on ClickHouse:** chDB runs inside the app process, with no server and offline, for the cockpit analytics and the eval/benchmark tables. Queries are in `app/analytics.py`; why chDB is explained in `docs/TECH_STACK.md`.
- **Gradium – Best use of voice with Gradium:** our 20 hand-written held-out voicemails, spoken in 19 German Gradium voices (speed and temperature for panicked vs calm callers), degraded to an 8 kHz phone line and run through the app's own Whisper and models: Whisper WER 0.10, emergencies caught end to end with the 1.7B base 3/5 → fine-tuned 5/5 (`eval/results_audio.md`; not yet run for the shipped 4B). Four Gradium voicemails are also in the demo inbox. Development only: no Gradium call at runtime.
- **Google DeepMind – Best use of Gemini:** Gemini is the cloud baseline on the same prompt and test set (11/11 emergencies, but the data leaves the device; ~$2.73 per 1,000 messages), the summary judge (1.7B base 2.67 → tuned 3.60, Gemini 4.90 on a 1–5 scale; not yet run for the shipped 4B), and drafted hard training examples that we corrected by hand. Never used in the app.
- **Tavily – Best use of Tavily:** we searched only official health sites (gesund.bund.de, 116117.de, NHS, …) for "call 112 now" warning signs and checked every sentence against our red-flag safety net: 67 pages audited, the gaps found were added to `app/safety.py` with tests (`eval/red_flag_audit.md`). Development only.

## Challenges we ran into
Getting a small model to produce exact JSON and catch emergencies hidden in noisy, Whisper-transcribed voicemails; fitting a 4B for sorting and chat into an 8 GB Mac (one shared copy, LoRA switched per call; larger students ran out of GPU memory until we cut the batch size); keeping the test set clean (hand-written, near-duplicate check against training data); and proving "offline" with measurements instead of claims.

## What's next
Integration with practice management software, pilots in real practices, and other professions bound by confidentiality: lawyers, tax advisors, therapists.

## Links
- Repo: https://github.com/ahmetdogn/offlinic
- Video: https://youtu.be/XoAASYrSKaI

## Team
Ahmet Dogan (TU Berlin) · Deniston Antony (Uni Bonn)
