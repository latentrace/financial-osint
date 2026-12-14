#!/bin/sh
# Portable, fail-open launcher for the context meter.
#
# Mirrors tools/hooks/posttoolusefailure_loopguard.sh: picks the first available interpreter and
# execs tools/context_meter.py in hook mode, passing stdin (the PostToolUse JSON) straight through.
# The meter only adds context. Once per request, when the session's context has crossed into a new
# tenth of its window, and on every request from 80%, it tells the model how much of the window the
# session holds. It never blocks a call, and any error ends with exit 0. If NO interpreter is found,
# exits 0 silently.
#
# Wired into .claude/settings.json.
S="${CLAUDE_PROJECT_DIR:-.}/tools/context_meter.py"
if command -v py >/dev/null 2>&1; then exec py -3.13 "$S" --hook
elif command -v python3 >/dev/null 2>&1; then exec python3 "$S" --hook
elif command -v python >/dev/null 2>&1; then exec python "$S" --hook
else exit 0
fi
