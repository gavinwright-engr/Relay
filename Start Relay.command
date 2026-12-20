#!/bin/bash
cd "$(dirname "$0")" || exit 1
printf '\n  WRIGHTEC    /    Relay    •    Personal edition\n\n'
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3)" /usr/bin/python3; do
    if [[ -x "$py" ]] && "$py" -I -B -c 'import sys, sqlite3, ctypes; sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
        "$py" -I -B relay.py "$@"
        status=$?
        if [[ "$status" -ne 0 && -t 0 ]]; then read -rp 'Relay stopped. Press Return to close this window.'; fi
        exit "$status"
    fi
done
printf '%s\n' 'Relay requires Python 3.9 or later with SQLite.' 'Install Python 3 for macOS from https://www.python.org/downloads/macos/ and reopen this file.'
if [[ -t 0 ]]; then read -rp 'Press Return to finish.'; fi
exit 1
