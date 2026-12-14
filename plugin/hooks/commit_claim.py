"""The plugin's commit-claim guard, on Stop. A reply that says what is or is not committed, in a turn where no git command
ran, goes back once for a check.

It loads the toolkit's guard, tools/hooks/stop_commit_claim_guard.py, by path and uses its decision alone. A Stop hook that
blocks wrongly holds up someone else's session, so any doubt lets the stop through: no git folder, no transcript, input it
cannot read, a guard it cannot load. A second stop in the same turn always goes through.

Exit 2 sends the reply back, and stderr goes to the model. Exit 0 lets the stop through.
"""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "hooks", "stop_commit_claim_guard.py")
SEND_BACK = (
    "Latent Trace commit-claim guard: this reply says what is or is not committed, and no git status, log or diff ran "
    "this turn. Run git status or git log, then correct or confirm the claim. This fires once per turn."
)


def load_guard():
    spec = importlib.util.spec_from_file_location("lt_public_stop_guard", GUARD)
    if spec is None or spec.loader is None:
        raise ImportError(GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inside_git_folder(start):
    """True when start or a folder above it holds .git, as a folder or as a worktree's file."""
    here = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return True
        parent = os.path.dirname(here)
        if parent == here:
            return False
        here = parent


def read_records(path):
    records = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    return records


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("stop_hook_active"):
            return 0
        path = data.get("transcript_path")
        cwd = data.get("cwd") or os.getcwd()
    except (ValueError, AttributeError) as exc:
        sys.stderr.write("Latent Trace commit-claim guard: could not read this stop, so it was not checked: %s\n" % exc)
        return 0
    if not path or not os.path.isfile(path) or not inside_git_folder(cwd):
        return 0
    try:
        guard = load_guard()
        code, _message = guard.decide(read_records(path), False)
    except Exception as exc:
        sys.stderr.write("Latent Trace commit-claim guard is off: it could not load %s: %s\n" % (GUARD, exc))
        return 1
    if code == 2:
        sys.stderr.write(SEND_BACK + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
