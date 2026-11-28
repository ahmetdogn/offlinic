# Offlinic

**Your practice inbox. Sorted by AI. Never online.**

Offlinic is a macOS app for German medical practices that triages emails and answering-machine
voicemails with a small fine-tuned model (distil labs) — fully offline, because cloud AI is
ruled out by medical confidentiality law (§ 203 StGB).

> Work in progress — Big Berlin Hack 2026, distil labs track "Going Offline".
> Setup steps, results and docs follow.

**All data in this repository is synthetic. It contains no real patient data.**

## Repository layout

| Folder | Content | Owner |
|---|---|---|
| `shared/` | Prompt format + output parser used by training, eval and the app | A |
| `data/` | Synthetic training seeds (email + voicemail) | A |
| `training/` | distil labs dataset config and run log | A |
| `eval/` | Hand-written held-out test sets, eval scripts, results | A |
| `app/` | Python app: pywebview + FastAPI + in-process llama.cpp / Whisper | B |
| `app/ui/` | Plain HTML/CSS/JS UI, bundled locally (no CDN) | A |
| `scripts/` | Setup, preflight and offline checks | B |
| `bench/` | Latency / RAM benchmarks | B |
| `docs/` | Tech stack, eval methodology, API | A + B |
| `review/` | Gate reviews (`from_A.md`, `from_B.md`) | A + B |
