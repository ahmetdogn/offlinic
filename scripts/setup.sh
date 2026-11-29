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
#
# Model files, URLs and sha256 hashes: scripts/models.sha256 (downloads that do not match are refused).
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

# Refuse a clean install that would resolve unpinned (>=) dependencies and run their build hooks
# before any lock exists. Generating a lock is an explicit maintainer action (--lock) whose
# result must be reviewed and committed.
if [[ "$LOCK" == 0 && ! -f "$ROOT/requirements.lock" ]]; then
  die "requirements.lock is missing. Refusing to resolve unpinned dependencies from requirements.txt during setup. Obtain the reviewed requirements.lock from the repository, or (maintainers only) run 'scripts/setup.sh --lock' on a trusted machine and review the result."
fi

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
if [[ "$LOCK" == 1 ]]; then
  # Dependency-resolution (maintainer) mode only; the locked install path never self-upgrades pip.
  python -m pip install --quiet --upgrade pip
fi

# llama.cpp (inside llama-cpp-python) and whisper.cpp (inside pywhispercpp) are compiled with Metal.
export CMAKE_ARGS="-DGGML_METAL=on"
export FORCE_CMAKE=1

if [[ "$LOCK" == 1 ]]; then
  say "Installing from requirements.txt and writing requirements.lock (maintainer mode: unpinned resolution)"
  pip install -r requirements.txt
  pip freeze --exclude-editable | grep -v '^-e ' > requirements.lock
else
  say "Installing pinned dependencies from requirements.lock"
  # When the committed lock carries --hash= entries, pip must verify every downloaded artifact
  # against them (--require-hashes); a mismatch or an unhashed package aborts the installation.
  if grep -q -- '--hash=' requirements.lock; then
    pip install --require-hashes -r requirements.lock
  else
    echo "WARNING: requirements.lock has no --hash= entries; downloaded artifacts are not verified." >&2
    pip install -r requirements.lock
  fi
fi

python - <<'PY'
import llama_cpp, chdb, webview, fastapi
print("llama-cpp-python", llama_cpp.__version__, "| GPU offload:", llama_cpp.llama_supports_gpu_offload())
print("chdb", chdb.__version__, "| pywebview", webview.__version__ if hasattr(webview, "__version__") else "ok")
PY

# ---------------------------------------------------------------------------- 3. models
MANIFEST="$ROOT/scripts/models.sha256"
sha_of() { shasum -a 256 "$1" | awk '{print $1}'; }
manifest() { awk -v f="$1" '$1 == f {print $2, $3}' "$MANIFEST"; }  # -> "<sha256> <url>"

fetch() {  # fetch <file>: download once (resumable) and verify against scripts/models.sha256
  local name="$1" out="$MODELS/$1" entry sha url
  entry="$(manifest "$name")"
  [[ -n "$entry" ]] || die "$name is not in scripts/models.sha256"
  sha="${entry%% *}"; url="${entry#* }"
  if [[ -s "$out" ]]; then
    [[ "$(sha_of "$out")" == "$sha" ]] && { echo "ok   $name (sha256 verified)"; return; }
    die "$name exists but its sha256 does not match scripts/models.sha256. Move it away and re-run."
  fi
  echo "get  $name"
  curl -fL --retry 3 -C - -o "$out.part" "$url"
  if [[ "$(sha_of "$out.part")" != "$sha" ]]; then
    mv "$out.part" "$out.rejected"
    die "$name: downloaded file does NOT match the pinned sha256 - refused (kept as $name.rejected)"
  fi
  mv "$out.part" "$out"
  echo "ok   $name (sha256 verified)"
}

if [[ "$NO_MODELS" == 0 ]]; then
  say "Downloading models into app/models/ (one time, several GB; every file checked against its sha256)"
  mkdir -p "$MODELS"
  fetch sorter-base.gguf
  if [[ -n "$(manifest sorter-tuned.gguf)" ]]; then
    fetch sorter-tuned.gguf
  else
    echo "note sorter-tuned.gguf not in scripts/models.sha256 yet - 'tuned' runs on the base weights."
    echo "     Add it with: scripts/install_models.sh <tuned url> <tuned sha256> [<base url> <base sha256>]"
  fi
  # Default sorter: the 4B LoRA on chat-4b.gguf (one shared 2.5 GB copy for chat + sorter, fits 8 GB Macs).
  # --small: 1.7B chat model and the 1.7B sorter (picked automatically when the LoRA is absent).
  if [[ "$SMALL" == 1 ]]; then
    fetch chat-1.7b.gguf
  else
    fetch chat-4b.gguf
    if [[ -n "$(manifest sorter-4b-lora.gguf)" ]]; then fetch sorter-4b-lora.gguf; fi
  fi
  fetch ggml-small.bin
  ls -lh "$MODELS"
fi

chmod 700 "$ROOT/app/models" 2>/dev/null || true

say "Building Offlinic.app (double-click to start; contains this folder's path, not in git)"
"$ROOT/scripts/make_app.sh" || echo "note: Offlinic.app could not be built; ./start.command still works"
say "Setup complete. Start: double-click Offlinic.app (or ./start.command). Works with Wi-Fi off."
