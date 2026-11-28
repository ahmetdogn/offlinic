# Tech stack

Every technology Offlinic uses: what it does, where it is in the code, and whether it runs in
the app at runtime (always offline) or only during development and evaluation.

**Rule:** the app makes zero network calls at runtime. Cloud services (distil labs training,
Gemini, Gradium) were used only while building and evaluating, and none of them is imported by
app code.

## Partner technologies

| Technology | What for | Where in the code | Runtime / dev | Why |
|---|---|---|---|---|
| **distil labs** | Fine-tunes the small triage model (Qwen3-1.7B / 0.6B student, GLM-5.3 teacher): synthetic data generation with a validator, teacher evaluation, training | `training/build_dataset.py`, `training/offlinic-v1/` (config, job description, seeds), `training/log.md` (every job id and price); `distil` CLI | **Training: dev only (cloud).** The resulting model runs **in the app, offline** | A 1.7B model fine-tuned for one narrow task with structured output is fast and private, and runs on the practice's Mac. It could not be trained in a weekend without generated data |
| **ClickHouse (chDB)** | Embedded ClickHouse for the practice cockpit analytics (volume per category, emergencies, response times), and for eval and benchmark results loaded as tables | `app/analytics.py`, `GET /api/cockpit`; `eval/results.json` is the input for the eval tables | **Runtime, offline** (in-process, no server, no port) | Columnar analytics without running a database server, on the same machine as the data |
| **Aikido** | Security scanning of the repo (dependencies, secrets, SAST) | repo connected to Aikido; findings and fixes in `review/from_B.md` | dev only | Medical data needs a secure build. Scans show what we fixed |
| **Gemini** (Google) | (1) drafts of seed and hard-case examples, corrected by hand; (2) the cloud comparison model in the eval; (3) judge for summary quality | `eval/run_eval.py` (`GeminiBackend`, `--judge`) | **dev / eval only**, never imported by `app/` | Shows how our offline model compares with a large cloud model on the same prompt and test set |
| **Gradium** | Text-to-speech for a realistic audio test set: the hand-written voicemail test cases spoken with different voices and emotions | `eval/run_eval_audio.py`, audio in `eval/audio/` (not in git) | **dev / eval only** | Tests the real voicemail path (audio → Whisper → model) instead of clean text |

## Runtime stack (all local)

| Technology | What for | Where | Why |
|---|---|---|---|
| **llama.cpp via llama-cpp-python** (Metal) | Runs the GGUF triage model and the chat model in-process | `app/engine.py`; same loader in `eval/run_eval.py` | No separate server (no Ollama, no llama-server). Fast on Apple Silicon |
| **whisper.cpp via pywhispercpp** | Transcribes voicemails locally | `app/engine.py` (`ggml-small.bin`) | Speech-to-text that runs on the Mac |
| **FastAPI + uvicorn** | Local API for the UI, bound to 127.0.0.1 only | `app/server.py`, `app/main.py`; endpoints in `docs/API.md` | Simple typed API; never reachable from the network |
| **pywebview** | Native macOS window that shows the UI | `app/main.py` | A desktop app instead of a browser tab, still plain HTML |
| **SQLite + FTS5** | Stores messages and powers full-text search (`GET /api/suche`) | `app/store.py` | Built into Python; a single local file |
| **Plain HTML / CSS / JS** | UI, with every asset bundled in the repo (no CDN, no web fonts) | `app/ui/` (`offlinic.css`, `theme.js`, icons, logos) | Nothing loads from the internet |

## Shared contract

| Component | Where | Notes |
|---|---|---|
| Prompt format and output parser | `shared/prompt_format.py`, tests in `shared/test_prompt_format.py` | Training, eval and app all use the same `SYSTEM_PROMPT`, `build_prompt()` and `parse_output()`, so the model sees the same input it was trained on |

## Development tools

| Tool | What for |
|---|---|
| Python 3.12 (venv via uv) | All code. 3.12 matches the distil labs guide |
| pytest | `shared/` and `app/` tests |
| `distil` CLI 0.43 | All distil labs platform jobs |
| Hugging Face Hub | Hosting the GGUF for `scripts/setup.sh`. Only setup downloads from it, never the app at runtime |
| ffmpeg | Optional background noise for the audio test set |
| Claude Code | Coding assistant during the hackathon |
