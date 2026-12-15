#!/usr/bin/env bash
# Starts the injection gate, hooks/injection_gate.py, with a Python that works. hooks/hooks.json runs it before each
# Bash or PowerShell command.
#
# The gate answers by its exit code alone: 2 refuses the command, and its reason goes to standard error, where Claude
# Code shows it to the model and the person. It never answers on standard output. Every line here sends its output to
# standard error or discards it, and hooks.json sends this script's own output to standard error as well, so nothing
# the hook writes can reach Claude Code as a decision. The one variable read here is CLAUDE_PLUGIN_ROOT, which Claude
# Code sets to this plugin's folder.
#
# A name on the PATH proves nothing: on Windows, python3 can be the Microsoft Store's stub, which exits 49 with no
# output. So a candidate must pass two probes before it runs the gate: a line of Python that exits 0 on version 3.9 or
# later, and an option no Python takes, which a real one refuses. A placeholder that answers 0 to anything fails the
# second. With no working Python, or with no gate file where the root says, the hook says so on standard error and
# refuses nothing. The search, the version floor and the flags are those of hooks/run-hook.sh: -I keeps a project's
# path settings and folder out of the gate, -B leaves no bytecode in the plugin's folder, and -X utf8 holds its input
# and output to UTF-8.

if test ! -f "${CLAUDE_PLUGIN_ROOT}/hooks/injection_gate.py"; then
    echo "Latent Trace toolkit: the injection gate did not run: the plugin folder Claude Code named has no gate file." >&2
    exit 0
fi
if py -3 -I -c "import sys; sys.exit(sys.version_info < (3, 9))" </dev/null >/dev/null 2>/dev/null && ! py -3 -I --lt-no-such-option </dev/null >/dev/null 2>/dev/null; then
    py -3 -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/hooks/injection_gate.py" >&2
elif python3 -I -c "import sys; sys.exit(sys.version_info < (3, 9))" </dev/null >/dev/null 2>/dev/null && ! python3 -I --lt-no-such-option </dev/null >/dev/null 2>/dev/null; then
    python3 -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/hooks/injection_gate.py" >&2
elif python -I -c "import sys; sys.exit(sys.version_info < (3, 9))" </dev/null >/dev/null 2>/dev/null && ! python -I --lt-no-such-option </dev/null >/dev/null 2>/dev/null; then
    python -I -B -X utf8 "${CLAUDE_PLUGIN_ROOT}/hooks/injection_gate.py" >&2
else
    echo "Latent Trace toolkit: injection_gate did not run: no working Python was found." >&2
fi
