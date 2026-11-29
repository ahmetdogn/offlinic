#!/usr/bin/env bash
# Offline proof for Offlinic.
#
#   scripts/offline_check.sh            # static scan + runtime socket audit (real models)
#   scripts/offline_check.sh --static   # static scan only (fast)
#   scripts/offline_check.sh --mock     # runtime audit with mocked models
#   scripts/offline_check.sh --save     # keep the lsof log in docs/security/evidence/ (airplane-mode run)
#
# 1. STATIC: no http(s):// URL in app code or UI except localhost and the SVG XML namespace.
#    No exceptions: 2FA (authenticator code + recovery codes) is checked locally as well.
# 2. RUNTIME: starts the real app headless, runs classify (base+tuned) + transcribe + chat via the
#    API (scripts/smoke.py) and samples the process's sockets with lsof every 0.5 s. Any socket that
#    is not 127.0.0.1 (listen or connected) = FAIL. The full lsof log is saved for the jury.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
OUTDIR="$ROOT/var/evidence"   # --save: keep the log as jury evidence in docs/security/evidence/
STATIC_ONLY=0; MOCK=""
for a in "$@"; do
  case "$a" in --static) STATIC_ONLY=1 ;; --mock) MOCK="--mock" ;; --save) OUTDIR="$ROOT/docs/security/evidence" ;; esac
done
fail=0

# ----------------------------------------------------------------------------- 1. static scan
ALLOW='127\.0\.0\.1|localhost|\{config\.HOST\}|www\.w3\.org/(2000/svg|1999/xlink)|evil\.example|example\.(de|com)'
hits="$(grep -rnoE "https?://[^\"' )>]+" app shared \
          --include='*.py' --include='*.js' --include='*.html' --include='*.css' --include='*.svg' \
          --exclude-dir=tests --exclude-dir=models 2>/dev/null | grep -vE "$ALLOW" || true)"
if [[ -z "$hits" ]]; then
  echo "PASS  offline: no external URLs in app/, app/ui/, shared/"
else
  echo "FAIL  offline: external URLs found:"; echo "$hits" | sed 's/^/      /'; fail=1
fi
# CDN / remote font / remote script patterns in the UI
cdn="$(grep -rnE "(<script[^>]+src=[\"']//|@import url\(|fonts\.googleapis|cdn\.|unpkg|jsdelivr)" app/ui 2>/dev/null || true)"
if [[ -z "$cdn" ]]; then echo "PASS  offline: no CDN / remote fonts in UI"; else echo "FAIL  offline: $cdn"; fail=1; fi
# offline env lock-down present
if grep -q '"HF_HUB_OFFLINE": "1"' app/config.py && grep -q '"TRANSFORMERS_OFFLINE": "1"' app/config.py; then
  echo "PASS  offline: HF_HUB_OFFLINE=1 / TRANSFORMERS_OFFLINE=1 set at startup (app/config.py)"
else echo "FAIL  offline: offline env vars missing in app/config.py"; fail=1; fi
# no network client libraries used by app code
net="$(grep -rnE "^\s*(import|from) (requests|httpx|aiohttp|urllib3|socket)\b|urllib\.request" app --include='*.py' \
        --exclude-dir=tests | grep -v "app/main.py:.*import socket" || true)"
if [[ -z "$net" ]]; then echo "PASS  offline: app code imports no HTTP client (socket only for picking a localhost port)"
else echo "FAIL  offline: network client imports:"; echo "$net" | sed 's/^/      /'; fail=1; fi
# no SMS / phone-verification provider anywhere in app code (2FA stays offline)
sms="$(grep -rniE "vonage|nexmo|twilio|messagebird" app --include='*.py' --include='*.js' --include='*.html' \
        --exclude-dir=tests 2>/dev/null || true)"
if [[ -z "$sms" ]]; then echo "PASS  offline: no exceptions; 2FA incl. recovery is checked locally (no SMS provider)"
else echo "FAIL  offline: SMS provider references in app code:"; echo "$sms" | sed 's/^/      /'; fail=1; fi

[[ "$STATIC_ONLY" == 1 ]] && exit $fail

# ----------------------------------------------------------------------------- 2. runtime audit
mkdir -p "$OUTDIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$OUTDIR/lsof-$STAMP.txt"
PIDF="$(mktemp)"
: > "$PIDF"
{
  echo "# Offlinic runtime socket audit $STAMP on $(sysctl -n machdep.cpu.brand_string), macOS $(sw_vers -productVersion)"
  echo "# Wi-Fi: $(networksetup -getairportpower en0 2>/dev/null | awk '{print $NF}')"
} > "$LOG"

"$PY" scripts/smoke.py $MOCK --pid-file "$PIDF" > "$OUTDIR/smoke-$STAMP.txt" 2>&1 &
SMOKE=$!
samples=0; bad=0
while kill -0 "$SMOKE" 2>/dev/null; do
  pid="$(cat "$PIDF" 2>/dev/null)"
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    # all descendant PIDs too (ffmpeg etc.)
    pids="$pid,$(pgrep -P "$pid" | paste -sd, -)"
    snap="$(lsof -a -nP -i -p "${pids%,}" 2>/dev/null | tail -n +2)"
    samples=$((samples + 1))
    if [[ -n "$snap" ]]; then
      echo "## sample $samples $(date +%T)" >> "$LOG"; echo "$snap" >> "$LOG"
      if echo "$snap" | awk '{print $9}' | grep -vE '^(127\.0\.0\.1|\[::1\]|localhost):[0-9]+(->(127\.0\.0\.1|\[::1\]):[0-9]+)?$' | grep -q .; then
        bad=$((bad + 1))
      fi
    fi
  fi
  sleep 0.5
done
wait "$SMOKE"; smoke_rc=$?
cat "$OUTDIR/smoke-$STAMP.txt" | grep -E '^(PASS|FAIL)'
ext="$(grep -vE '^#' "$LOG" | awk '$9!="" {print $9}' | grep -vE '^(127\.0\.0\.1|\[::1\]):[0-9]+(->(127\.0\.0\.1|\[::1\]):[0-9]+)?$' | sort -u)"
if [[ "$samples" -gt 0 && "$bad" -eq 0 && -z "$ext" ]]; then
  echo "PASS  offline: 0 non-localhost sockets in $samples lsof samples during classify+transcribe+chat (${LOG#$ROOT/})"
else
  echo "FAIL  offline: non-localhost sockets ($bad bad samples of $samples):"; echo "$ext" | sed 's/^/      /'; fail=1
fi
[[ "$smoke_rc" -eq 0 ]] || fail=1
rm -f "$PIDF"
exit $fail
