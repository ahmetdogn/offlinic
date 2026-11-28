#!/usr/bin/env bash
# Install A's fine-tuned sorter (and the matching base) with pinned sha256 hashes.
#
#   scripts/install_models.sh <tuned url> <tuned sha256> [<base url> <base sha256>]
#
# Downloads each file, verifies its sha256 BEFORE using it, then pins URL + hash in
# scripts/models.sha256 so every later setup.sh run (fresh clone, other Macs) gets exactly these
# files. Base and tuned must be the same quantization as the eval (Q4_K_M, see training/log.md).
# Network is used only here, like setup.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODELS="$ROOT/app/models"
MANIFEST="$ROOT/scripts/models.sha256"
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }
[[ $# -eq 2 || $# -eq 4 ]] || die "usage: $0 <tuned url> <tuned sha256> [<base url> <base sha256>]"

install_one() {  # install_one <file> <url> <sha256>
  local name="$1" url="$2" sha
  sha="$(echo "$3" | tr 'A-F' 'a-f')"
  [[ "$sha" =~ ^[0-9a-f]{64}$ ]] || die "$name: sha256 must be 64 hex characters"
  [[ "$url" =~ ^https:// ]] || die "$name: URL must be https://"
  mkdir -p "$MODELS"
  local tmp="$MODELS/$name.part"
  echo "get  $name  <-  $url"
  curl -fL --retry 3 -C - -o "$tmp" "$url"
  local got; got="$(shasum -a 256 "$tmp" | awk '{print $1}')"
  if [[ "$got" != "$sha" ]]; then
    mv "$tmp" "$MODELS/$name.rejected"
    die "$name: sha256 mismatch (expected $sha, got $got) - refused, kept as $name.rejected"
  fi
  [[ -f "$MODELS/$name" ]] && mv "$MODELS/$name" "$MODELS/$name.previous"
  mv "$tmp" "$MODELS/$name"
  # pin in the manifest (replace an existing line for this file)
  grep -v "^$name " "$MANIFEST" > "$MANIFEST.new" || true
  printf '%-17s %s  %s\n' "$name" "$sha" "$url" >> "$MANIFEST.new"
  mv "$MANIFEST.new" "$MANIFEST"
  echo "ok   $name (sha256 verified, pinned in scripts/models.sha256)"
}

install_one sorter-tuned.gguf "$1" "$2"
if [[ $# -eq 4 ]]; then install_one sorter-base.gguf "$3" "$4"; fi
chmod 700 "$MODELS"
echo
echo "Next: scripts/preflight.sh   then   .venv/bin/python bench/run_bench.py --n 30"
echo "Commit scripts/models.sha256 so a fresh clone installs the same files."
