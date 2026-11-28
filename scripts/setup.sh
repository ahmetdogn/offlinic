#!/usr/bin/env bash
# Offlinic one-time setup for macOS (Apple Silicon).
#
# This is the ONLY place that touches the network. It creates a Python 3.12 venv, installs the
# pinned dependencies (llama-cpp-python built with Metal), and downloads every model into
# app/models/. After it finishes, the app runs with Wi-Fi off.
#
# Usage:
#   scripts/setup.sh            # install + download models
#   scripts/setup.sh --small    # 8 GB Macs: download the 1.7B chat model instead of the 4B one
#   scripts/setup.sh --lock     # regenerate requirements.lock from requirements.txt (dev only)
#   scripts/setup.sh --no-models
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODELS="$ROOT/app/models"
VENV="$ROOT/.venv"

SMALL=0; LOCK=0; NO_MODELS=0
for arg in "$@"; do
  case "$arg" in
    --small) SMALL=1 ;;
    --lock) LOCK=1 ;;
    --no-models) NO_MODELS=1 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

say() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------- 1. prerequisites
say "Checking prerequisites"
[[ "$(uname -s)" == "Darwin" ]] || die "Offlinic targets macOS."
[[ "$(uname -m)" == "arm64" ]] || echo "WARNING: not Apple Silicon - Metal acceleration unavailable."

PY="$(command -v python3.12 || true)"
if [[ -z "$PY" ]]; then
  command -v brew >/dev/null || die "Python 3.12 missing. Install Homebrew (https://brew.sh) then re-run."
  brew install python@3.12
  PY="$(command -v python3.12)"
fi
echo "python: $PY ($("$PY" --version))"

if ! command -v ffmpeg >/dev/null; then
  command -v brew >/dev/null || die "ffmpeg missing. Install Homebrew then: brew install ffmpeg"
  brew install ffmpeg
fi
echo "ffmpeg: $(command -v ffmpeg)"
xcode-select -p >/dev/null 2>&1 || die "Xcode Command Line Tools missing: run 'xcode-select --install' and re-run."

# ---------------------------------------------------------------------------- 2. venv + deps
say "Creating venv in .venv"
[[ -d "$VENV" ]] || "$PY" -m venv "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python -m pip install --quiet --upgrade pip

# llama.cpp (inside llama-cpp-python) and whisper.cpp (inside pywhispercpp) are compiled with Metal.
export CMAKE_ARGS="-DGGML_METAL=on"
export FORCE_CMAKE=1

if [[ "$LOCK" == 1 || ! -f requirements.lock ]]; then
  say "Installing from requirements.txt and writing requirements.lock"
  pip install -r requirements.txt
  pip freeze --exclude-editable | grep -v '^-e ' > requirements.lock
else
  say "Installing pinned dependencies from requirements.lock"
  pip install -r requirements.lock
fi

python - <<'PY'
import llama_cpp, chdb, webview, fastapi
print("llama-cpp-python", llama_cpp.__version__, "| GPU offload:", llama_cpp.llama_supports_gpu_offload())
print("chdb", chdb.__version__, "| pywebview", webview.__version__ if hasattr(webview, "__version__") else "ok")
PY

# ---------------------------------------------------------------------------- 3. models
fetch() {  # fetch <url> <target file>; resumes, skips if complete
  local url="$1" out="$MODELS/$2"
  if [[ -s "$out" ]]; then echo "ok   $2"; return; fi
  echo "get  $2"
  curl -fL --retry 3 -C - -o "$out.part" "$url"
  mv "$out.part" "$out"
}

if [[ "$NO_MODELS" == 0 ]]; then
  say "Downloading models into app/models/ (one time, several GB)"
  mkdir -p "$MODELS"
  HF="https://huggingface.co"
  # Sorter "base": the unmodified distil labs student. Sorter "tuned": our fine-tuned GGUF.
  # Base and tuned must be the same quantization as in eval/ (Q4_K_M, see training/log.md).
  # Until A publishes both, the official Qwen Q8_0 is the stand-in base.
  fetch "${OFFLINIC_BASE_URL:-$HF/Qwen/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q8_0.gguf}" "sorter-base.gguf"
  if [[ -n "${OFFLINIC_TUNED_URL:-}" ]]; then
    fetch "$OFFLINIC_TUNED_URL" "sorter-tuned.gguf"
  elif [[ ! -s "$MODELS/sorter-tuned.gguf" ]]; then
    echo "note sorter-tuned.gguf not present yet - the app falls back to the base model for 'tuned'."
    echo "     Set OFFLINIC_TUNED_URL=<url of the fine-tuned GGUF> and re-run, or copy the file in."
  fi
  # Chat ("ask about this message")
  if [[ "$SMALL" == 1 ]]; then
    fetch "$HF/unsloth/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf" "chat-1.7b.gguf"
  else
    fetch "$HF/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf" "chat-4b.gguf"
  fi
  # Speech-to-text (German)
  fetch "$HF/ggerganov/whisper.cpp/resolve/main/ggml-small.bin" "ggml-small.bin"
  ls -lh "$MODELS"
fi

chmod 700 "$ROOT/app/models" 2>/dev/null || true
say "Setup complete. Start the app with: ./start.command   (works with Wi-Fi off)"
