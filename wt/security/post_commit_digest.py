"""wt.security.post_commit_digest - the hook-side digest emitter.

Invoked by the STAGED .git/hooks/post-commit on any data/*.csv commit:
    py -3.13 -m wt.security.post_commit_digest HEAD
It reconstructs the commit's canon footprint from `git show` (NOT from anything the executing
agent says), builds the deterministic digest (wt.security.digest), appends it to a
tamper-evident append-only log, and prints it to stdout for the phone channel (the notification
wiring is the operator's).

Because the hook authors this from the committed tree, an injected agent that authored a wrong
write cannot suppress or forge the digest. Read-only except for the append-only log under
work/adr018_partb/digest_log.txt. ASCII-only; fail-soft (a digest error must not break the
commit - the hook already succeeded by the time this runs)."""
import hashlib
import os
import pathlib
import shlex
import subprocess
import sys

from wt import paths
from wt.security import commit_guard
from wt.security import digest as digest_mod

LOG = paths.WORK / "adr018_partb" / "digest_log.txt"


def _git(args, repo=None):
    # Explicit UTF-8: the locale codec on Windows is cp1252, which cannot decode every byte
    # UTF-8 canon carries, and the digest must read every canon commit.
    cwd = str(repo) if repo else str(paths.ROOT)
    r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def log_path(repo=None):
    """The ONE digest log for this repository: <main checkout>/work/adr018_partb/digest_log.txt,
    whichever worktree runs the hook, so the log outlives any one worktree. Falls back to
    LOG when git cannot name a shared `.git` directory."""
    common = _git(["rev-parse", "--path-format=absolute", "--git-common-dir"], repo=repo).strip()
    if common and pathlib.Path(common).name == ".git":
        return pathlib.Path(common).parent / "work" / "adr018_partb" / "digest_log.txt"
    return LOG


def _names(ref="HEAD", repo=None):
    """Every path in the commit (NOT from anything the agent says), forward-slashed."""
    return [l.strip().replace("\\", "/")
            for l in _git(["diff-tree", "--no-commit-id", "--name-only", "-r", ref],
                          repo=repo).splitlines()
            if l.strip()]


def gather(ref="HEAD", repo=None):
    """Reconstruct the commit's canon footprint from git (NOT from anything the agent says).
    `repo` defaults to the live repo (paths.ROOT); a test points it at a fixture repo."""
    g = lambda args: _git(args, repo=repo)
    commit = g(["rev-parse", ref]).strip() or "?"
    ts = g(["show", "-s", "--format=%cI", ref]).strip() or "?"
    names = _names(ref, repo)
    canon = [n for n in names if n.startswith("data/") and n.endswith(".csv")]
    numstat = g(["diff-tree", "--no-commit-id", "--numstat", "-r", ref])
    added = changed = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[2].replace("\\", "/").startswith("data/"):
            try:
                added += int(parts[0])
                changed += int(parts[1])
            except ValueError:
                pass
    diff_text = g(["show", "--format=", ref])
    diff_hash = hashlib.sha256(diff_text.encode("utf-8", "replace")).hexdigest()[:16]
    return dict(commit=commit, timestamp=ts, files=canon, rows_added=added,
                rows_changed=changed, tier="(from trailer)", abc_class="(from trailer)",
                diff_hash=diff_hash)


def notify(text, env=None):
    """phone-channel pipe (STUB). Pipe the digest `text` on stdin to the
    command in WT_DIGEST_NOTIFY_CMD so the maintainer sees every canon change on his phone the moment it
    lands. Returns True iff a channel was configured AND the pipe exited 0; a no-op (False) when
    unset. Fail-soft: NEVER raises (a notify error must not break a completed commit). Nothing
    external is hardcoded - the maintainer supplies the command (injection gate)."""
    env = os.environ if env is None else env
    try:
        argv = notify_argv(env.get("WT_DIGEST_NOTIFY_CMD"))
        if not argv:
            return False
        p = subprocess.run(argv, shell=False, input=text, text=True,
                           capture_output=True, cwd=str(paths.ROOT))
        return p.returncode == 0
    except Exception:
        return False


def notify_argv(cmd, windows=None):
    """WT_DIGEST_NOTIFY_CMD as the argument list one program receives, or None when unset.
    The command does not run through a shell, so `;`, `&&`, `|`, `>`,
    `$(...)` and backquotes in it reach the program as plain arguments and start nothing else. On
    POSIX the value is split as a shell would split words (shlex). On Windows the string goes to
    CreateProcess whole, which parses its own command line and reads no shell metacharacter."""
    cmd = (cmd or "").strip()
    if not cmd:
        return None
    windows = os.name == "nt" if windows is None else windows
    return cmd if windows else (shlex.split(cmd) or None)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ref = argv[0] if argv else "HEAD"
    try:
        text = digest_mod.build_digest(gather(ref))
        # Commit-scope tripwire: a commit that carries canon CSVs alongside the cross-lane working
        # set reaches this hook like any canon commit. Banner the anomaly so the phone alert is
        # unmissable (detection, not blocking -- this runs after the commit already succeeded).
        anomaly = commit_guard.commit_scope_anomaly(_names(ref))
        if anomaly:
            text = ("!!! COMMIT SCOPE ANOMALY (possible harness git-add-all sweep) !!!\n  "
                    + anomaly + "\n  Verify HEAD scope. The atomic pathspec prepare_commit (#2)"
                    " assumes the harness does NOT git-add-all;\n  this alert means that"
                    " assumption may have broken.\n\n"
                    + text)
        log = log_path()
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
        sys.stdout.write(text)
        notify(text)  # phone-channel delivery (no-op unless WT_DIGEST_NOTIFY_CMD is set)
    except Exception as e:  # fail-soft: never break a completed commit
        sys.stderr.write("[post_commit_digest] WARN: %s\n" % e.__class__.__name__)


if __name__ == "__main__":
    main()
