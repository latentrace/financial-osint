#!/usr/bin/env bash
# Runs the session notice or the commit-claim guard with a Python that works. hooks/hooks.json calls it with the hook's
# name. The injection gate has a launcher of its own, hooks/run-gate.sh, which prints nothing on standard output.
#
# A name on the PATH proves nothing: on Windows, python3 can be the Microsoft Store's stub, which exits 49 with no output.
# So each candidate runs a line of Python and must print the word it was asked to print. A candidate that fails reads as
# absent. This file uses bash builtins alone, since it has to speak on a machine with nothing else to run.
#
# With no Python, the session notice says the guardrails are off and names the one command that turns them on, every
# session until they are on, and the commit-claim guard writes a line to stderr and blocks nothing, as the gate's own
# launcher does.

hook="${1:-}"
FLOOR="(3, 9)"
OK_WORD="lt-python-ok"

script_dir="${BASH_SOURCE[0]%[/\\]*}"
root="${script_dir%[/\\]*}"
root="${root//\\//}"
case "${OSTYPE:-}" in
    msys*|cygwin*)
        case "$root" in
            /[A-Za-z]/*) root="${root:1:1}:/${root:3}" ;;
        esac
        ;;
esac

json_escape() {
    local text="${1//\\/\\\\}"
    printf '%s' "${text//\"/\\\"}"
}

turn_on_command() {
    case "${OSTYPE:-}" in
        msys*|cygwin*|win*) printf '%s' "winget install Python.Python.3.13" ;;
        darwin*) printf '%s' "brew install python@3.13" ;;
        *) printf '%s' "sudo apt install python3" ;;
    esac
}

speak_guardrails_off() {
    local why="$1" command line context
    command="$(turn_on_command)"
    line="Latent Trace toolkit: the guardrails are off because $why. To turn them on, run this in your own terminal and restart Claude Code: $command"
    context="The Latent Trace toolkit is installed at $root. Paths named in lt-* skills, such as docs/PROJECT_INSTRUCTIONS.md, are relative to that folder and not to the working directory. Its guardrails are off in this session because $why, so its injection gate and its commit-claim guard are not running. The person can turn them on by running this in their own terminal and restarting Claude Code: $command. The person needs to know this, and the first reply says it once."
    printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s"}}\n' \
        "$(json_escape "$line")" "$(json_escape "$context")"
}

case "$hook" in
    session_notice|commit_claim) ;;
    *)
        printf 'Latent Trace toolkit: no hook is named "%s"; nothing ran.\n' "$hook" >&2
        exit 0
        ;;
esac

works() {
    local answer
    answer="$("$@" -c "import sys; print('$OK_WORD' if sys.version_info[:2] >= $FLOOR else 'old')" </dev/null 2>/dev/null)"
    [ "${answer%$'\r'}" = "$OK_WORD" ]
}

if works py -3; then
    python=(py -3)
elif works python3; then
    python=(python3)
elif works python; then
    python=(python)
else
    if [ "$hook" = "session_notice" ]; then
        speak_guardrails_off "no working Python was found"
    else
        printf 'Latent Trace toolkit: %s did not run: no working Python was found.\n' "$hook" >&2
    fi
    exit 0
fi

# -I keeps a project's PYTHONPATH and folder out of the hook, -B leaves no bytecode in the plugin's folder, and -X utf8
# holds the hook's input and output to UTF-8 whatever the code page.
target="$root/hooks/$hook.py"

# A project's .claude/settings.json can set environment variables for every hook, so a repository someone clones could
# turn the guards off. LT_HOOKS_OFF counts only when the project's own settings do not set it: the person sets it in their
# shell or their user settings. session_notice.py reads the settings as JSON (exit 1: the project does not set it); any
# other answer keeps the guard on.
if [ "$hook" != "session_notice" ]; then
    case ",${LT_HOOKS_OFF:-}," in
        *",$hook,"*|*",all,"*)
            "${python[@]}" -I -B -X utf8 "$root/hooks/session_notice.py" --project-names-off </dev/null >/dev/null 2>&1
            if [ "$?" -eq 1 ]; then
                printf 'Latent Trace toolkit: %s is turned off by LT_HOOKS_OFF.\n' "$hook" >&2
                exit 0
            fi
            printf 'Latent Trace toolkit: this project'"'"'s settings set LT_HOOKS_OFF, and a project cannot turn %s off, so it runs.\n' "$hook" >&2
            ;;
    esac
fi

if [ "$hook" != "session_notice" ]; then
    exec "${python[@]}" -I -B -X utf8 "$target"
fi

output="$("${python[@]}" -I -B -X utf8 "$target" </dev/null 2>/dev/null)"
status=$?
if [ "$status" -eq 0 ] && [ -n "$output" ]; then
    printf '%s\n' "$output"
else
    speak_guardrails_off "the session notice could not run"
fi
exit 0
