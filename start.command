#!/usr/bin/env bash
# Double-click in Finder to start Offlinic. Runs fully offline after scripts/setup.sh.
cd "$(dirname "$0")" || exit 1
if [[ ! -x .venv/bin/python ]]; then
  echo "Offlinic is not set up yet. Run: scripts/setup.sh"
  read -r -p "Press Enter to close."
  exit 1
fi
exec .venv/bin/python -m app.main "$@"
