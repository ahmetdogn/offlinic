#!/usr/bin/env bash
# Store the Vonage API key + secret in the macOS login Keychain for 2FA SMS codes (Vonage Verify v2).
# Optional: without it, two-factor login still works with an authenticator app (offline), just
# without SMS recovery. The secret is read without echo and never written to a file in the repo.
set -euo pipefail
command -v security >/dev/null || { echo "macOS 'security' tool not found" >&2; exit 1; }
read -r -p "Vonage API key: " key
read -r -s -p "Vonage API secret: " secret; echo
[[ -n "$key" && -n "$secret" && "$key" != *:* ]] || { echo "key/secret missing or invalid" >&2; exit 1; }
security add-generic-password -U -s "Offlinic Vonage" -a vonage -w "$key:$secret" \
  -j "Vonage Verify credentials for Offlinic 2FA SMS codes."
echo "Stored in the Keychain (service 'Offlinic Vonage'). Restart Offlinic, then open 🛡 in the top bar."
