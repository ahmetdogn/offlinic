#!/usr/bin/env bash
# Set up the SMS login code (Vonage Verify v2) for Offlinic's two-factor login.
#
# Stores the Vonage API key + secret and the practice owner's mobile number in the macOS login
# Keychain (service "Offlinic Vonage"). Nothing is written to a file, nothing goes into git.
# Optional: without it, two-factor login works offline with the authenticator app (+ recovery codes).
# The SMS button appears on the code step only when this is set up AND 2FA is on (shield icon in the app).
#
#   scripts/vonage_setup.sh            # asks for key, secret (hidden) and number
#   scripts/vonage_setup.sh --remove   # deletes the three Keychain entries
set -euo pipefail
command -v security >/dev/null || { echo "macOS 'security' tool not found" >&2; exit 1; }
S="Offlinic Vonage"
if [[ "${1:-}" == "--remove" ]]; then
  security delete-generic-password -s "$S" -a vonage >/dev/null 2>&1 || true
  security delete-generic-password -s "$S" -a phone  >/dev/null 2>&1 || true
  echo "Removed. Restart Offlinic: SMS login is off, the authenticator login still works."; exit 0
fi
read -r -p "Vonage API key: " key
read -r -s -p "Vonage API secret (hidden): " secret; echo
read -r -p "Mobile number for login codes (international, e.g. +49 151 2345678): " phone
phone="${phone// /}"
[[ -n "$key" && -n "$secret" && "$key" != *:* ]] || { echo "key/secret missing or invalid" >&2; exit 1; }
[[ "$phone" =~ ^\+?[1-9][0-9]{7,14}$ ]] || { echo "number must be international, e.g. +491512345678" >&2; exit 1; }
security add-generic-password -U -s "$S" -a vonage -w "$key:$secret" -j "Vonage Verify credentials for Offlinic SMS login codes."
security add-generic-password -U -s "$S" -a phone -w "$phone" -j "Mobile number that receives Offlinic SMS login codes."
echo "Stored in the Keychain (service '$S'). Restart Offlinic. With 2FA on, the code step now offers 'Send code by SMS'."
