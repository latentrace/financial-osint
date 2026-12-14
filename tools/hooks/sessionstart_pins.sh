#!/bin/sh
# Portable, fail-open launcher for the session pins.
#
# Picks the first available interpreter
# and execs tools/session_pins.py in hook mode, passing stdin (the SessionStart JSON) straight
# through. It adds the pins block to the model's context. Wired with matcher "compact", so it runs only
# after a compaction; the module also prints nothing for any other source.
# It never blocks a call or stops a turn; an error prints one line of context naming it, and
# every path exits 0. If NO interpreter is found, exits 0 silently.
#
# Wired into .claude/settings.json.
S="${CLAUDE_PROJECT_DIR:-.}/tools/session_pins.py"
if command -v py >/dev/null 2>&1; then exec py -3.13 "$S" compact --hook
elif command -v python3 >/dev/null 2>&1; then exec python3 "$S" compact --hook
elif command -v python >/dev/null 2>&1; then exec python "$S" compact --hook
else exit 0
fi
