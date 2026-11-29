"""Central configuration. Importing this module also locks the process into offline mode.

Every other app module imports `app.config` first, so these environment variables are set before
any ML library (huggingface_hub, transformers, llama.cpp, whisper.cpp) can read them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# --------------------------------------------------------------------------- offline lock-down
_OFFLINE_ENV = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_DATASETS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "ANONYMIZED_TELEMETRY": "False",
    "TOKENIZERS_PARALLELISM": "false",
}
for _k, _v in _OFFLINE_ENV.items():
    os.environ[_k] = _v

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
UI_DIR = APP_DIR / "ui"
MODELS_DIR = Path(os.environ.get("OFFLINIC_MODELS_DIR", APP_DIR / "models"))
DEMO_DIR = APP_DIR / "demo"
# Runtime data (SQLite, chDB, uploads). Outside git (see .gitignore), mode 700.
DATA_DIR = Path(os.environ.get("OFFLINIC_DATA_DIR", ROOT / "var"))
INBOX_DIR = Path(os.environ.get("OFFLINIC_INBOX_DIR", ROOT / "inbox"))

def tool(name: str) -> str:
    """Absolute path of a command-line tool (ffmpeg, ffprobe). Apps started from Finder/the Dock do
    not get the shell's PATH, so Homebrew's folders are checked explicitly."""
    import shutil

    for candidate in (shutil.which(name), f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}"):
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return name  # let subprocess raise a clear FileNotFoundError


HOST = "127.0.0.1"  # never 0.0.0.0: the API is reachable from this Mac only

# Upload limits for POST /api/voicemail
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_AUDIO_SECONDS = 300
# Rounding allowance for container metadata / decoder framing when comparing against the limit
MAX_AUDIO_SLACK_S = 0.5
# Aggregate bounds for POST /api/voicemail (storage quota and backlog of unprocessed jobs)
MAX_UPLOAD_DIR_BYTES = 2 * 1024 * 1024 * 1024
MAX_PENDING_UPLOADS = 20
# Hard cap on queued (not yet processed) ingest jobs of any kind, enforced inside Ingest
MAX_PENDING_JOBS = 200


@dataclass(frozen=True)
class ModelPaths:
    sorter_tuned: Path
    sorter_base: Path
    chat: Path
    whisper: Path
    chat_hybrid_thinking: bool  # Qwen3 hybrid models need an empty <think> block
    # Set when the sorter is the 4B: ONE chat-4b.gguf serves chat, base and tuned (tuned = this LoRA on top)
    sorter_lora: Optional[Path] = None


def model_paths() -> ModelPaths:
    """Resolve model files.

    Default (when chat-4b.gguf and sorter-4b-lora.gguf exist): the sorter is the distil labs 4B
    (Qwen3-4B-Instruct-2507 + LoRA), sharing one loaded copy of chat-4b.gguf with the chat model;
    "base" is the same weights without the adapter. OFFLINIC_SORTER=1.7b switches back to the 1.7B
    sorter files; OFFLINIC_CHAT=1.7b selects the small chat model (and implies the 1.7B sorter).
    """
    chat_choice = os.environ.get("OFFLINIC_CHAT", "auto").lower()
    sorter_choice = os.environ.get("OFFLINIC_SORTER", "auto").lower()
    chat_4b, chat_17 = MODELS_DIR / "chat-4b.gguf", MODELS_DIR / "chat-1.7b.gguf"
    lora_4b = MODELS_DIR / "sorter-4b-lora.gguf"
    if sorter_choice != "1.7b" and chat_choice != "1.7b" and chat_4b.exists() and lora_4b.exists():
        return ModelPaths(sorter_tuned=chat_4b, sorter_base=chat_4b, chat=chat_4b,
                          whisper=MODELS_DIR / "ggml-small.bin", chat_hybrid_thinking=False,
                          sorter_lora=lora_4b)
    if chat_choice == "1.7b" or (chat_choice == "auto" and not chat_4b.exists() and chat_17.exists()):
        chat, hybrid = chat_17, True
    else:
        chat, hybrid = chat_4b, False
    return ModelPaths(
        sorter_tuned=Path(os.environ.get("OFFLINIC_TUNED", MODELS_DIR / "sorter-tuned.gguf")),
        sorter_base=Path(os.environ.get("OFFLINIC_BASE", MODELS_DIR / "sorter-base.gguf")),
        chat=chat,
        whisper=MODELS_DIR / "ggml-small.bin",
        chat_hybrid_thinking=hybrid,
    )


@dataclass
class Settings:
    mock: bool = field(default_factory=lambda: os.environ.get("OFFLINIC_MOCK") == "1")
    n_gpu_layers: int = -1          # Metal: offload all layers
    sorter_ctx: int = 4096
    chat_ctx: int = 4096
    threads: int = max(2, (os.cpu_count() or 4) - 2)
    seed_history: bool = True       # seed 14 days of synthetic cockpit history on first start


def ensure_dirs() -> None:
    private = (DATA_DIR, DATA_DIR / "uploads", INBOX_DIR, INBOX_DIR / "mail", INBOX_DIR / "voicemail",
               INBOX_DIR / "in_arbeit", INBOX_DIR / "verarbeitet", INBOX_DIR / "abgelehnt")
    for d in private:  # parents first, each created owner-only (mode is not applied to parents)
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
    for d in private:  # also repair pre-existing directories and defeat a permissive umask
        os.chmod(d, 0o700)
