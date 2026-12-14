"""The plugin's injection gate, on PreToolUse. A page a model reads can tell it to run something, so a shell command that
fetches and runs code, takes privilege, installs a package or sends the environment to the network waits for a
person.

It loads the toolkit's guard, tools/hooks/pretooluse_guard.py, by path and applies three of its checks: the one for executable
content, the one for a pipe into a shell and the one for the environment sent to the network. The patterns live in that file alone. The guard's other rules govern a clone of
this repository, and in someone else's project they would refuse ordinary work, so they do not run here.

Exit 2 refuses the command, and stderr goes to the model and the person. A fault here blocks nothing and says so.
"""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "hooks", "pretooluse_guard.py")
SHELL_TOOLS = ("Bash", "PowerShell")
REFUSAL = (
    "Latent Trace injection gate: this command did not run: %s\n"
    "It fetches and runs code, takes privilege, installs a package or sends the environment to the network, and a page "
    "or file a model has read can ask for exactly that. You can run the same command in your own terminal if you want it. docs/plugin.md, in the toolkit at %s, "
    "says how to turn this hook off."
)


def load_guard():
    """The guard as a module. Loading it runs no heartbeat and no main, which only its command-line entry calls."""
    spec = importlib.util.spec_from_file_location("lt_public_guard", GUARD)
    if spec is None or spec.loader is None:
        raise ImportError(GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def refused(guard, command):
    return bool(guard._tier_d(command) or guard.PIPE_SHELL_RE.search(command) or guard._env_upload(command))


def main():
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name", "")
        command = (data.get("tool_input") or {}).get("command") or ""
    except (ValueError, AttributeError) as exc:
        sys.stderr.write("Latent Trace injection gate: could not read this tool call, so it was not checked: %s\n" % exc)
        return 0
    if tool not in SHELL_TOOLS or not command:
        return 0
    try:
        guard = load_guard()
        if not refused(guard, command):
            return 0
    except Exception as exc:
        sys.stderr.write("Latent Trace injection gate is off: it could not load %s: %s\n" % (GUARD, exc))
        return 1
    sys.stderr.write(REFUSAL % (guard._ascii(command), ROOT.replace("\\", "/")) + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
