#!/usr/bin/env bash
# Offlinic preflight: ONE command, one PASS/FAIL line per check. Run at every gate.
#
#   scripts/preflight.sh          # everything, real models (the demo configuration)
#   scripts/preflight.sh --mock   # runtime checks with mocked models (fast, no model files needed)
#   scripts/preflight.sh --quick  # skip the runtime smoke/offline audit
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
MOCK=""; QUICK=0
for a in "$@"; do case "$a" in --mock) MOCK="--mock" ;; --quick) QUICK=1 ;; esac; done
FAILS=0
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }

echo "== Offlinic preflight $(date '+%a %H:%M') @ $(git rev-parse --short HEAD) on $(sysctl -n machdep.cpu.brand_string)"

# ------------------------------------------------------------------ secrets (full git history)
if command -v gitleaks >/dev/null; then
  if gitleaks git --no-banner --redact -l error . >/dev/null 2>&1 || gitleaks detect --no-banner --redact >/dev/null 2>&1; then
    pass "secrets: gitleaks clean over full git history"
  else fail "secrets: gitleaks found leaks (run: gitleaks git -v .)"; fi
else
  # regex scan of every added line in every commit on every branch
  PAT='(AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|gh[pousr]_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{40,}|sk-[A-Za-z0-9_-]{20,}|sk_live_[0-9a-zA-Z]{20,}|hf_[A-Za-z0-9]{30,}|xox[baprs]-[0-9A-Za-z-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|(api[_-]?key|secret|passwor[dt]|token)["'"'"']?\s*[:=]\s*["'"'"'][A-Za-z0-9_/+=-]{16,}["'"'"'])'
  leaks="$(git log -p --all --no-color | grep -E '^\+' | grep -v '^+++' | grep -noE "$PAT" | grep -v 'X-Offlinic-Token' | head -5 | sed -E 's/^([0-9]+):.*/\1:[REDACTED]/')"
  # The matched text is redacted before it is stored, so a credential found in history is never printed or logged.
  if [[ -z "$leaks" ]]; then pass "secrets: regex scan clean over full git history ($(git rev-list --all --count) commits; gitleaks not installed)"
  else fail "secrets: possible secret in history (match text withheld; install gitleaks and run: gitleaks git -v --redact .):"; echo "$leaks" | sed 's/^/      /'; fi
fi
if git log --all --format=%H -- .env '.env.*' ':!.env.example' | grep -q .; then fail "secrets: a .env file was committed at some point"
else pass "secrets: no .env ever committed"; fi
if git check-ignore -q .env; then pass "secrets: .env is git-ignored"; else fail "secrets: .env not in .gitignore"; fi

# ------------------------------------------------------------------ tracked files
# Pathnames are read as NUL-delimited data into a shell variable and only ever expanded as quoted
# arguments; they are never interpolated into code that a shell parses (no `sh -c` / `xargs -I{}`).
big=""
while IFS= read -r -d '' f; do
  [[ -f "$f" ]] || continue
  s="$(stat -f%z -- "$f" 2>/dev/null)" || continue
  if [[ "$s" =~ ^[0-9]+$ ]] && (( s > 10485760 )); then
    big+="${big:+$'\n'}$f ($s bytes)"
  fi
done < <(git ls-files -z)
[[ -z "$big" ]] && pass "repo: no tracked file > 10 MB" || fail "repo: large tracked files: $big"
models="$(git ls-files | grep -E '\.(gguf|safetensors|bin)$' || true)"
[[ -z "$models" ]] && pass "repo: no model weights tracked" || fail "repo: model files tracked: $models"
audio="$(git ls-files | grep -iE '\.(wav|mp3|m4a|ogg|webm|flac|aac)$' | grep -v '^app/demo/voicemails/' || true)"
[[ -z "$audio" ]] && pass "repo: no raw audio tracked outside app/demo/voicemails/" || fail "repo: raw audio tracked: $audio"

# ------------------------------------------------------------------ code
if "$PY" -m compileall -q app shared scripts bench eval >/dev/null 2>&1; then pass "code: python -m compileall"
else fail "code: compileall errors ($PY -m compileall app shared)"; fi
out="$(OFFLINIC_MOCK=1 "$PY" -m pytest -q -p no:cacheprovider shared app/tests 2>&1 | tail -1)"
if echo "$out" | grep -qE "passed" && ! echo "$out" | grep -qE "failed|error"; then pass "tests: pytest shared/ app/ -> $out"
else fail "tests: pytest -> $out"; fi

# ------------------------------------------------------------------ dependency pins
if [[ -f requirements.lock ]]; then
  drift="$(diff <("$PY" -m pip freeze --exclude-editable 2>/dev/null | grep -v '^-e ' | tr 'A-Z' 'a-z' | tr '_' '-' | sort) \
                <(grep -vE '^\s*(#|$)' requirements.lock | tr 'A-Z' 'a-z' | tr '_' '-' | sort) || true)"
  [[ -z "$drift" ]] && pass "deps: installed packages match requirements.lock ($(grep -c '==' requirements.lock) pins)" \
                    || { fail "deps: venv differs from requirements.lock:"; echo "$drift" | head -8 | sed 's/^/      /'; }
  unpinned="$(grep -vE '^\s*(#|$)' requirements.lock | grep -v '==' || true)"
  [[ -z "$unpinned" ]] && pass "deps: every lock entry is pinned with ==" || fail "deps: unpinned: $unpinned"
else fail "deps: requirements.lock missing"; fi

# ------------------------------------------------------------------ model files (pinned sha256)
if [[ -f scripts/models.sha256 ]]; then
  bad=""; n=0
  while read -r name sha url; do
    [[ -z "$name" || "$name" == \#* ]] && continue
    f="app/models/$name"; [[ -f "$f" ]] || continue   # optional files (e.g. chat-1.7b) may be absent
    n=$((n + 1)); [[ "$(shasum -a 256 "$f" | awk '{print $1}')" == "$sha" ]] || bad="$bad $name"
  done < scripts/models.sha256
  if [[ -z "$bad" ]]; then pass "models: $n installed model files match scripts/models.sha256"
  else fail "models: sha256 mismatch for:$bad"; fi
  [[ -f app/models/sorter-tuned.gguf ]] && pass "models: fine-tuned sorter installed" \
    || echo "WARN  models: sorter-tuned.gguf missing - 'tuned' runs on base weights (demo toggle shows no delta)"
else fail "models: scripts/models.sha256 missing"; fi

# ------------------------------------------------------------------ offline + runtime smoke
if [[ "$QUICK" == 1 ]]; then
  scripts/offline_check.sh --static | while read -r l; do echo "$l"; done
  scripts/offline_check.sh --static >/dev/null || FAILS=$((FAILS + 1))
else
  out="$(scripts/offline_check.sh $MOCK)"; rc=$?
  echo "$out"
  [[ $rc -eq 0 ]] || FAILS=$((FAILS + 1))
fi

# ------------------------------------------------------------------ eval sanity (A's script, if present)
if [[ -f eval/check_eval.py ]]; then
  # mktemp creates the log with O_EXCL and mode 0600 under an unpredictable name, so a symlink
  # pre-planted in a shared temp dir cannot redirect the write (Aikido finding).
  if EVAL_LOG="$(mktemp "${TMPDIR:-/tmp}/offlinic_check_eval.XXXXXXXX")"; then
    if "$PY" eval/check_eval.py >"$EVAL_LOG" 2>&1; then pass "eval: eval/check_eval.py"; rm -f -- "$EVAL_LOG"
    else fail "eval: eval/check_eval.py (see $EVAL_LOG)"; fi
  else fail "eval: could not create a secure temp file"; fi
else echo "SKIP  eval: eval/check_eval.py not there yet (owner A)"; fi

echo "== $( [[ $FAILS -eq 0 ]] && echo 'ALL PASS' || echo "$FAILS FAIL(S)" )"
exit $(( FAILS > 0 ))
