# Jury Q&A drill

One- or two-sentence answers for the live pitch and the finale. Every number comes from a file in
this repo (source in brackets); Tuned numbers: distil labs iteration 2 (`offlinic-1.7b-it2-Q4_K_M.gguf`), eval/results.md (Sat 21:20).
If a judge asks for something we have not measured, say so: "we have not measured that yet".

Key numbers to know by heart (eval/results.md, Sat 21:20, iteration 2; held-out = 60 hand-written messages, 11 emergencies):

| | Emergency recall (held-out) | Valid JSON without repair | Latency p50 (email) | Data leaves device |
|---|---|---|---|---|
| Base Qwen3-1.7B, same prompt | **3/11** (email 1/6, voicemail 2/5) | 6/60 | 2.2 s (eval Mac: M1, 8 GB) | no |
| **Fine-tuned (distil labs)** | **10/11** (email 5/6, voicemail 5/5), 0 false alarms / 49 | **60/60** | 2.6 s (eval Mac: M1, 8 GB) | no |
| Rules only (`app/safety.py`) | 7/11 | – (no categories) | 0 ms | no |
| Gemini (cloud) | 11/11 | 60/60 | 5.5 s | **yes** |

Also: category 68% → 93% (Gemini 92%), priority 47% → 82% (85%); adversarial emergencies 0/8 → 8/8; real audio end-to-end 3/5 → 5/5. The one miss: te04 (bleeding while on blood thinners) rated "hoch". [eval/results.md, eval/results_audio.md] · distil labs platform judge score (198-row test split): base 0.503 → tuned 0.875 (iteration 2, the shipped model; iteration 1: 0.857) [training/log.md]

## The model

**Why not just regex / rules?**
Rules alone catch 7 of 11 emergencies and cannot sort anything else: no category, action or deadline [eval/results.md]. We keep them only as an always-on safety net that can raise a message to emergency, never lower it.

**Why fine-tune instead of prompting the base model?**
With the identical prompt, the base model produced schema-valid JSON for 5 of 40 emails and caught 3 of 11 emergencies [eval/results.md]; it even obeyed a prompt injection and filed a chest-pain email as spam (demo mail `dm21`). Fine-tuning teaches the exact output format and the practice's triage policy: on our held-out set valid JSON 6/60 → 60/60 and emergency recall 3/11 → 10/11 [eval/results.md].

**Why not a bigger local model?**
A practice runs this on the Mac it already has, next to its practice software: the fine-tuned 1.7B sorter answers in about 1.1 s, and all four models together peak at 6.9 GB RAM on our 16 GB Mac [bench/results.md]. A bigger model costs RAM and seconds on every message; the narrow task does not need it.

**Why not Gemini / any cloud model?**
§ 203 StGB (medical confidentiality) and GDPR Art. 9: patient messages may not leave the practice. Gemini is in our eval only as the benchmark; it never runs in the app (`app/` does not import it) [docs/TECH_STACK.md].

**What did distil labs enable that we could not have done alone?**
From 57 hand-written seed messages it generated and validated 1,592 training rows, measured a teacher target (0.931), and trained a 1.7B and a 0.6B student in parallel, for about $50 of credits in total [training/log.md]. Without it we would have had 57 examples and no training run this weekend.

## The evaluation

**How was the test set built and kept clean?**
60 messages (40 email, 20 voicemail) plus 20 adversarial cases, written by hand by the team and never uploaded to distil labs; `eval/check_eval.py` fails on exact or near duplicates against the training data (character 5-gram Jaccard > 0.5) [docs/EVAL.md]. Base, tuned and Gemini all use the same prompt and parser, temperature 0, seed 42.

**Is the difference significant with this n?**
Honestly: only 11 emergencies, so we report counts with Wilson 95% intervals; base 3/11 has an interval of roughly 0.1–0.6 [eval/results.md], so only a large jump is convincing. Ours is: 3/11 → 10/11, intervals 0.10–0.57 vs 0.62–0.98 do not overlap; still a small sample, so we also show adversarial (0/8 → 8/8) and audio (3/5 → 5/5).

**Did you cherry-pick the demo?**
The demo mails are separate from the test set (max 5-gram overlap 0.31) [commit 3d9a26e]; the headline numbers are over the whole held-out set, and `eval/results.md` is generated, never hand-edited.

**Does it work on real phone audio?**
We tested the full path with 20 voicemails spoken by 19 Gradium voices over a simulated phone line: local Whisper word error rate 10.3 % mean, 7 % on emergencies [eval/results_audio.md]. Real practice recordings: not tested (no real patient data).

## Safety

**What if it misses an emergency?**
Three layers: the fine-tuned model, a rule safety net for red-flag symptoms (chest pain, breathlessness, stroke signs, …) that can only raise priority and shows why, and a "Lebensgefahr? 112" hint. A person reads every message; Offlinic only decides the order. Measured: the fine-tuned model alone catches 10/11; the one miss (bleeding on blood thinners, rated "hoch") is still high priority, not lost.

**Why does it miss te04?**
te04 is a patient on Marcumar (a blood thinner) bleeding heavily for 20 minutes. The fine-tuned model rates it "hoch", not "notfall", and the safety net does not catch it either [eval/results.md, docs/EVAL.md]. We did not fix it on purpose: adding a rule or training data for this exact case after seeing the test result would make the test set worthless. A third training round was possible but would have needed a fresh test set before the deadline. So it stays the one disclosed miss: still near the top as "hoch", not lost, and a person reads it.

**Did you tune the safety net on the test set?**
No. Every rule change came from the demo messages, security findings or public emergency guidance (Tavily audit), and the eval rows were rerun afterwards: rules alone still 7/11 held-out with 0 false alarms [docs/EVAL.md "Safety-net version", eval/red_flag_audit.md]. The latest patterns (asthma, low blood sugar) changed no held-out result.

**Why does the safety net ignore PDF attachments?**
Doctors' letters list past history ("Aufnahme wegen Brustschmerzen"), so scanning them raised false emergencies. The net now reads only the subject and the mail body; the model still reads the PDF text. An emergency written only inside a PDF is caught by the model alone [README "Safety net and limits", commit 782331d, `test_safety_net_ignores_pdf_history_but_not_the_mail`]. Our held-out numbers cover message text only.

**Does it read attachments?**
PDFs, yes: the text layer is read on the Mac (pypdf, in a separate process with a time and memory limit), shown to staff, translated into English if it is in another language, and translated together with the email on "Translate". The sorter reads it; the safety net does not (answer above). Scanned PDFs and photos are not read, no OCR [README "Safety net and limits", app/pdftext.py]. Attachments are not in our held-out numbers; `eval/check_attachments.py` is a separate check [docs/EVAL.md Limitations].

**Why English for attachments, not German?**
The staff of a German practice often speak other languages; English is the one most of them share, so every non-English PDF gets an English version on arrival. "Translate" then goes from that English version into the language staff pick (11 languages). The sorter is trained on German, so a non-German PDF also gets a German version of the part the sorter reads [app/ingest.py `prepare_attachments`, docs/API.md `/api/translate`]. Machine translation is labelled "nur zur Orientierung"; the original stays the reference.

**Why no OCR for scanned PDFs?**
Not built yet: OCR would be another local model and another untrusted-file parser. Scans and photos are listed by name with a "no readable text (scan?)" hint, and staff open the original [README "Safety net and limits"]. Say "roadmap", not "coming soon".

**What if someone sends a malicious PDF?**
It is parsed in a throwaway child process with a 20 s timeout and a memory limit, so a crash or endless loop costs that process, not the inbox; the mail is still sorted. Its text cannot fake the prompt structure (brackets neutralised) and cannot lower the safety net's verdict, which reads only the email itself [docs/security/SECURITY.md rows 16–17].

**Can the summary be wrong?**
Yes. Example: on demo voicemail 08 the model sets the priority right but summarizes "Insulinlos", while the caller says she may have injected insulin twice [docs/EVAL.md Limitations]. Summaries are scored only by an LLM judge (Gemini, 1–5 against our hand-written reference): base 2.67 → tuned 3.60, Gemini 4.90 (judging itself, so an upper bound) [eval/results.md]. Better, but still the model's weakest output, and not checked by hand for factual accuracy. That is why the transcript is always shown and staff decide; the summary is a reading aid.

**Is this a medical device?**
We position it as inbox triage and workflow support: it sorts messages for staff and never diagnoses or advises patients; a human makes every decision. We have not done a formal regulatory (MDR) assessment; that would come before any real deployment.

**What about prompt injection in an email?**
The system prompt treats message text as data and the rule safety net cannot be talked down. Measured: on the injection cases the base model obeys and files them as spam (e.g. te40), the fine-tuned model catches all 8 adversarial emergencies [eval/results.md, eval/wins.md].

**How do you prove it is offline?**
`scripts/offline_check.sh` runs real classify, transcribe and chat and samples the process's sockets with lsof: 0 non-localhost connections [scripts/preflight.sh output]; on stage we turn Wi-Fi off first.

**How is the data protected on the Mac?**
Messages are encrypted at rest with SQLCipher (AES-256), key in the macOS Keychain; API only on 127.0.0.1 with PIN login (optionally plus a second factor, below), session token and Host/Origin checks; Aikido scans every push [docs/security/SECURITY.md].

## Two-factor login (Vonage)

**How does 2FA work in Offlinic?**
PIN plus a 6-digit code from an authenticator app on the phone, checked on the Mac itself (RFC 6238), so the daily login works with Wi-Fi off. Vonage Verify is used only to confirm the owner's mobile number at setup and for SMS recovery if the phone is lost [docs/security/SECURITY.md "Two-factor login (Vonage)"].

**Isn't SMS 2FA weak?**
The daily second factor is not SMS: it is the offline authenticator code. SMS is only the recovery path, and it can only be triggered after the correct PIN, so nobody can spam or phish the owner's phone from outside [app/twofa.py, test_sms_recovery_via_vonage].

**Your tagline says "Never online". Is that true?**
Offline by default: sorting, search, chat, transcription and the daily login work with Wi-Fi off, and the socket check finds 0 outbound connections [docs/security/evidence/]. The one optional online step is SMS recovery for 2FA; it sends only the owner's phone number to Vonage, and only when someone asks for a code. A practice that turns it on needs a data processing agreement with Vonage [docs/security/SECURITY.md].

**Does 2FA break the offline promise?**
No. Login never needs the internet. Only confirming the recovery number and SMS recovery do, both on request; Vonage then receives the phone number and the brand "Offlinic", never message content or patient data. The static offline check allows exactly this one module and fails if anything else imports it [scripts/offline_check.sh].

**What if someone at the front desk changes the recovery number?**
While 2FA is on, changing it needs the PIN and the current app code, then the SMS code on the new phone. We found this gap ourselves while writing the threat model and closed it, with a test [commit 4969bf0, test_changing_recovery_number_needs_pin_and_code_while_2fa_is_on].

**What about brute force on the code?**
Wrong codes count against the same escalating lockout as wrong PINs (30 s, doubling, up to 1 h); a login ticket after the PIN lives 2 minutes and allows 5 tries; a code cannot be used twice [app/twofa.py, test_wrong_codes_share_the_pin_lockout].

**Several staff share the Mac. Does only the owner's phone work?**
No: the same QR code can be scanned by several phones (practice phone, staff), and the setup dialog says so. That is a shared secret by design; turning 2FA off and on again issues a new one and invalidates all phones [docs/security/SECURITY.md].

**When is it set up? Is it on by default?**
It is offered right after the first PIN ("Praxis-Postfach absichern"), while the Mac is still online after setup; it can be skipped ("Später") and set up later via 🛡. So it is off until someone turns it on, a deliberate trade-off so the offline demo and testers are not blocked [README "Two-factor login"].

**Did you test it with the real Vonage API?**
Yes: on Sun 29 Nov a Verify SMS reached a German mobile and the code was verified (`Code korrekt: True`). The rest is covered by tests with a faked Vonage and browser runs of setup, login and recovery [docs/security/SECURITY.md].

**Is 2FA part of your eval numbers?**
No. The eval measures only the sorter (emergency recall, category, priority); 2FA does not touch the model or its inputs, and the eval scripts call the models directly, without the app's login. The 2FA checks are security tests, kept separate [docs/EVAL.md "Limitations", docs/security/SECURITY.md].

**Why don't you show the QR code / 2FA setup in the video?**
The QR code and the "enter manually" text are the 2FA secret: anyone who films or screenshots them can generate valid codes. So 2FA was set up before recording, off camera, and the video shows only the login step. If a secret is ever shown, turning 2FA off and on via 🛡 issues a new one and invalidates the old one on every phone. Live we can show the setup dialog, but we stop before the QR code; it only appears after an explicit click, and the app removes it from the page as soon as the dialog closes (fixed 29 Nov, commit 63bf4f7) [docs/VIDEO_SCRIPT.md "Do not", docs/security/SECURITY.md "Demo and video recording"].

## The practice

**How does it connect to the practice software (PVS)?**
Today through folders: the mail client or answering machine drops `.eml` or audio files into `inbox/`, and Offlinic picks them up. A direct PVS integration is roadmap, not built.

**What does it cost the practice?**
No API costs per message, it runs locally [eval/results.md]; it needs a Mac with Apple Silicon. Pricing is not decided; we would not quote a number we have not worked out.

**Does it run on an 8 GB Mac?**
There is a small configuration (`scripts/setup.sh --small`, 1.7B chat model); tested on an M1 8 GB (macOS 14): preflight passes (55 tests, 18/18 smoke checks, offline checks), fine-tuned sorter 3.8 s per email and 5.4 s per voicemail inside the app, chat 2.9 s [README "Setup"].

**How much time does it save?**
We have not measured it in a practice, so say "estimate" first. Our assumption: 20 voicemails and 40 emails a day. Handling them by hand takes ~2 min per voicemail and ~1 min per email, 80 min in total. With the sorted cards it takes ~1 min and ~0.5 min, 40 min in total. That is **~40 min a day, ~3.3 h a week** [README "Time saved"]. What is measured: the machine sorts those 60 messages in ~2 min [bench/results.md]. The bigger point is not minutes: the emergency on the answering machine is at the top, not number 14 in the queue.

**What about patients who do not speak German?**
Offlinic detects the caller's language, transcribes it in that language, translates it locally to German for sorting, and keeps the original: an English chest-pain call became an emergency in about 5 s in our test [commit 58f3654]. The same goes for emails and their PDF attachments: staff press "Translate" and get the email and the PDF text in their language, offline [docs/API.md `/api/translate`].

## Finale / investor (only if asked)

- **Who pays:** the practice (owner). **Why now:** small fine-tuned models now run fast enough on a normal Mac, so private AI no longer needs a server or the cloud.
- **Roadmap:** PVS integration, pilots in real practices, other professions bound by confidentiality (lawyers, tax advisors, therapists).
- **Market size:** say *"Our target users are the practice teams behind almost 56,000 GPs in German statutory care (KBV, end of 2025)."* Exact: 55,778 Hausärztinnen und Hausärzte at the end of 2025, 55,435 at the end of 2024 ([KBV press release 2026](https://www.kbv.de/presse/pressemitteilungen/2026/kritischer-trend-setzt-sich-fort-mehr-aerzte-und-trotzdem-weniger-zeit), [Arztzahlstatistik 2025](https://www.kbv.de/praxis/tools-und-services/praxisnachrichten/2026/03-12/arztzahlstatistik-2025-mehr-aerzte-und-trotzdem-weniger-zeit)). Supporting, same release: about **5,000 GP seats are vacant**, and almost **40 % of GPs are 60 or older**: less doctor time, more load on the staff ("mehr Ärzte und trotzdem weniger Zeit").
  - These numbers came from search results; the KBV pages could not be opened from the cloud session. **Open the KBV link once before the pitch and check them.**
  - Say "56,000 GPs", never "56,000 practices": several GPs often share one practice, and we have no sourced practice count.
  - No market size in euros: pricing is not decided (see "What does it cost the practice?").
