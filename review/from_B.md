# Reviews from B (newest on top)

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
