#!/bin/bash
# Installs the Offlinic action script for Apple Mail rules.
# Afterwards, create the rule once in Mail and pick the accounts in Offlinic
# (see README, "Connect a mailbox").
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INBOX="${OFFLINIC_INBOX_DIR:-$ROOT/inbox}"
DATA="${OFFLINIC_DATA_DIR:-$ROOT/var}"
MAIL_DIR="$INBOX/mail"
ACCOUNTS_FILE="$DATA/mail_accounts.txt"
IMPORTED_FILE="$DATA/mail_imported.txt"
DEST_DIR="$HOME/Library/Application Scripts/com.apple.mail"
DEST="$DEST_DIR/Offlinic.scpt"

mkdir -p -m 700 "$INBOX" "$MAIL_DIR" "$DATA"
mkdir -p "$DEST_DIR"

# Escape a path for an AppleScript string literal (\ and "), then for sed (\, & and the | delimiter).
esc() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | sed -e 's/[\\&|]/\\&/g'; }

tmp="$(mktemp -t offlinic-mail-rule).applescript"
trap 'rm -f "$tmp"' EXIT
sed -e "s|__OFFLINIC_INBOX_MAIL__|$(esc "$MAIL_DIR")|" \
    -e "s|__OFFLINIC_ACCOUNTS_FILE__|$(esc "$ACCOUNTS_FILE")|" \
    -e "s|__OFFLINIC_IMPORTED_FILE__|$(esc "$IMPORTED_FILE")|" \
    "$ROOT/scripts/apple_mail_rule.applescript" > "$tmp"
osacompile -o "$DEST" "$tmp"

echo "Installed: $DEST"
echo "Saves mails to: $MAIL_DIR"
echo "Account selection: $ACCOUNTS_FILE (set in Offlinic, mail icon in the header)"
echo
echo "Next, in Apple Mail: Settings > Rules > Add Rule"
echo "  If: Every Message"
echo "  Perform: Run AppleScript > Offlinic"
echo "When asked 'Apply rules to messages in selected mailboxes?', choose 'Don't Apply'."
echo "Then pick the accounts in Offlinic. Only those accounts are imported."
