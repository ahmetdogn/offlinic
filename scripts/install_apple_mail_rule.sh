#!/bin/bash
# Installs the Offlinic action script for Apple Mail rules.
# Afterwards, create the rule once in Mail (see README, "Connect a mailbox").
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INBOX="${OFFLINIC_INBOX_DIR:-$ROOT/inbox}"
MAIL_DIR="$INBOX/mail"
DEST_DIR="$HOME/Library/Application Scripts/com.apple.mail"
DEST="$DEST_DIR/Offlinic.scpt"

mkdir -p -m 700 "$INBOX" "$MAIL_DIR"
mkdir -p "$DEST_DIR"

# Escape the path for an AppleScript string literal (\ and "), then for sed (\, & and the | delimiter).
as_path="$(printf '%s' "$MAIL_DIR" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
sed_path="$(printf '%s' "$as_path" | sed -e 's/[\\&|]/\\&/g')"

tmp="$(mktemp -t offlinic-mail-rule).applescript"
trap 'rm -f "$tmp"' EXIT
sed "s|__OFFLINIC_INBOX_MAIL__|$sed_path|" "$ROOT/scripts/apple_mail_rule.applescript" > "$tmp"
osacompile -o "$DEST" "$tmp"

echo "Installed: $DEST"
echo "Saves mails to: $MAIL_DIR"
echo
echo "Next, in Apple Mail: Settings > Rules > Add Rule"
echo "  If: Account is <practice mailbox>"
echo "  Perform: Run AppleScript > Offlinic"
echo "When asked 'Apply rules to messages in selected mailboxes?', choose 'Don't Apply'"
echo "(or 'Apply' to import the existing mails once)."
