#!/bin/bash
cd "$(dirname "$0")" || exit 1
choice=$(/usr/bin/osascript <<'PROMPT'
activate
button returned of (display dialog "Add Relay to Applications?" & return & return & "Install puts Relay.app in /Applications. Choose Just Me for ~/Applications." & return & return & "Your saved games and recordings stay on this Mac." with title "Install Relay" buttons {"Cancel", "Just Me", "Install"} default button "Install" cancel button "Cancel")
PROMPT
) || exit 0
case "$choice" in
    "Install") dest=/Applications ;;
    "Just Me") dest="$HOME/Applications" ;;
    *) exit 0 ;;
esac
if [[ "$dest" == /Applications && ! -w /Applications ]]; then
    /usr/bin/osascript -e 'activate' -e 'display dialog "This account cannot write to /Applications. Add Relay to your personal Applications folder instead?" with title "Install Relay" buttons {"Cancel", "Just Me"} default button "Just Me" cancel button "Cancel"' || exit 0
    dest="$HOME/Applications"
fi
echo "Building Relay for this Mac…"
if ! /usr/bin/xcrun --sdk macosx --find clang >/dev/null 2>&1; then
    /usr/bin/osascript -e 'activate' -e 'display alert "Relay needs Apple’s Command Line Tools" message "Finish installing the tools, then reopen Install Relay.command."'
    /usr/bin/xcode-select --install
    exit 1
fi
for py in /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
    if [[ -x "$py" ]] && "$py" -I -B -c 'import sys, sqlite3, ctypes; sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
        exec "$py" -I -B mac/install.py "$dest"
    fi
done
/usr/bin/osascript -e 'activate' -e 'display alert "Relay needs Python 3.9 or newer" message "Install Python 3 for macOS, then reopen Install Relay.command."'
exit 1
