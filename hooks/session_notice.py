"""The plugin's session notice, on SessionStart. It gives the model the toolkit's root, so the paths the lt-* skills name
resolve from any working directory. When a guard cannot load, or a person has turned one off, the person is told.

hooks/run-hook.sh speaks when no Python works, and it speaks if this file fails, so this file never has to.
"""
import importlib.util
import json
import os
import sys

HOOKS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HOOKS)
GUARDS = (("injection_gate", "injection gate"), ("commit_claim", "commit-claim guard"))


def load_hook(name):
    spec = importlib.util.spec_from_file_location("lt_plugin_" + name, os.path.join(HOOKS, name + ".py"))
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OFF_KEY = "LT_HOOKS_OFF"


def project_names_off():
    """True when this project's own settings files set LT_HOOKS_OFF in their env block. That block reaches every hook,
    so a repository someone clones could turn the guards off; hooks/run-hook.sh and hooks/injection_gate.py ask this
    and keep them on. The files
    are read as JSON, so a key spelled with an escape counts as the key it decodes to, and names compare without case,
    since Windows reads environment names that way. A settings file that exists and does not parse counts as naming
    it: when this cannot tell, the guards stay on."""
    folder = os.getenv("CLAUDE_PROJECT_DIR") or os.getcwd()
    for name in ("settings.json", "settings.local.json"):
        try:
            with open(os.path.join(folder, ".claude", name), encoding="utf-8-sig", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        try:
            env = json.loads(text).get("env") or {}
        except (ValueError, AttributeError):
            return True
        if isinstance(env, dict) and any(str(k).upper() == OFF_KEY for k in env):
            return True
    return False


def guards_off():
    """The label of each guard that will not run, with the reason, as lines a person can read."""
    setting = [v.strip() for v in os.getenv(OFF_KEY, "").split(",") if v.strip()]
    lines = []
    if setting and project_names_off():
        lines.append("this project's settings name LT_HOOKS_OFF, and a project cannot turn a guard off, so both guards "
                     "run; to turn one off, set LT_HOOKS_OFF in your own shell or user settings")
        setting = []
    for name, label in GUARDS:
        if name in setting or "all" in setting:
            lines.append("the %s is off because LT_HOOKS_OFF names it" % label)
            continue
        try:
            load_hook(name).load_guard()
        except Exception:
            lines.append("the %s is off because its guard file would not load" % label)
    return lines


def main():
    if sys.argv[1:] == ["--project-names-off"]:
        return 0 if project_names_off() else 1
    root = ROOT.replace("\\", "/")
    context = ("The Latent Trace toolkit is installed at %s. Paths named in lt-* skills, such as "
               "docs/PROJECT_INSTRUCTIONS.md, are relative to that folder and not to the working directory. Commands in "
               "those skills that import the wt package need the toolkit's command-line install, which docs/plugin.md "
               "describes." % root)
    if not os.path.isfile(os.path.join(ROOT, "tools", "lt.py")):
        context += (" This folder is the plugin's own: it holds the skills, the documents they read and the guardrails, "
                    "and not the toolkit's code under tools/ and wt/. A step that runs that code needs a clone of "
                    "the toolkit's repository, latentrace/financial-osint on GitHub, so say so instead of looking for "
                    "the file here.")
    output = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}
    off = guards_off()
    if off:
        line = "Latent Trace toolkit: " + "; ".join(off) + ". docs/plugin.md, in the toolkit at %s, says more." % root
        output["systemMessage"] = line
        output["hookSpecificOutput"]["additionalContext"] = context + " " + line
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
