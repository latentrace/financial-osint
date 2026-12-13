#!/usr/bin/env python3
"""guard_sync -- install the pinned guard from GitHub's main, and only from main.

    guard_sync.py --session-start             # the SessionStart hook: start one detached sync and return at once
    guard_sync.py --run                       # one sync, in this process
    guard_sync.py --bootstrap --project DIR   # first install or repair: serve DIR, then sync in this process
    guard_sync.py --status                    # the installed commit beside main's

What it writes, under <home>/.latentrace/guard/: versions/<sha>/ holds the pinned set of one main commit with MANIFEST.json (each file's SHA-256 and the
events the hooks run); launch.py is that version's tools/hooks/guard_launch.py; current names the live <sha>;
projects.json names the checkouts the guard serves. Each is written to a temporary name and renamed into place,
the version first, then launch.py, then current, so no hook ever reads a half-written copy. Last, the hook block
and the WT_* variables of that commit's tools/hooks/hook_block.json go into the user's Claude settings file,
replacing only the entries this script wrote before and the variables it names.

Proof of source: each sync makes a fresh bare repository in a temporary folder, fetches refs/heads/main from URL
(written here, never read from a config) shallow and blob-filtered, then the pinned blobs in one request, with
GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL pointed at an empty file and the credential helper passed on the command
line, so no repository, global or system git configuration a session can write changes what is fetched. In a cloud
container (--container) the setup runs before any session, and the container's own git configuration carries its
GitHub access, so the configuration is not isolated there. The test entry point sync() takes another source; the
command line does not. Stdlib only.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

URL = "https://github.com/latentrace/financial-osint.git"
REF = "refs/heads/main"
BLOCK = "tools/hooks/hook_block.json"
LAUNCH = "tools/hooks/guard_launch.py"
KEEP = 8                    # versions kept on disk; a running session may still read an older one
THROTTLE_S = 60             # a session start within this long of the last check does not check again
LOCK_STALE_S = 600
OWNER_MARK = "/.latentrace/guard/"     # every command this script writes names the guard folder
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
EVENTS_FAIL = {"pretooluse": 2}   # only a PreToolUse refuses on a missing copy; every other event exits 0


class SyncError(Exception):
    pass


# ---- places ------------------------------------------------------------------------------------------------------

def guard_home(home=None):
    return os.path.join(home or os.path.expanduser("~"), ".latentrace", "guard")


def settings_path(home=None):
    if home is None and os.environ.get("CLAUDE_CONFIG_DIR"):
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "settings.json")
    return os.path.join(home or os.path.expanduser("~"), ".claude", "settings.json")


def _fwd(path):
    return os.path.abspath(path).replace("\\", "/")


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_atomic(path, data):
    tmp = "%s.tmp-%d" % (path, os.getpid())
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


# ---- git, isolated -----------------------------------------------------------------------------------------------

def _git_env(scratch, isolate):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"          # a detached sync never opens a sign-in window
    env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(scratch)
    if isolate:
        empty = os.path.join(scratch, "empty.gitconfig")
        open(empty, "w").close()
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_CONFIG_GLOBAL"] = empty
    return env


def _cred_args(source, isolate):
    if isolate and os.name == "nt" and source.startswith("https://"):
        return ["-c", "credential.helper=", "-c", "credential.helper=manager"]
    return []


def _git(repo, args, env, cred=(), stdin=None, binary=False):
    p = subprocess.run(["git", *cred, "-C", repo, *args], input=stdin, capture_output=True, env=env, timeout=180)
    if p.returncode:
        raise SyncError("git %s: %s" % (args[0], p.stderr.decode("utf-8", "replace").strip()[:300]))
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


def remote_head(source=URL, isolate=True):
    """The commit refs/heads/main names at source, by ls-remote from a fresh bare repository, so no repository
    above the scratch folder lends its
    configuration."""
    scratch = tempfile.mkdtemp(prefix="wtguard-")
    try:
        env = _git_env(scratch, isolate)
        repo = os.path.join(scratch, "r.git")
        subprocess.run(["git", "init", "-q", "--bare", repo], env=env, check=True, capture_output=True)
        p = subprocess.run(["git", *_cred_args(source, isolate), "-C", repo, "ls-remote", source, REF],
                           capture_output=True, env=env, timeout=60, cwd=scratch)
        if p.returncode:
            raise SyncError("ls-remote: %s" % p.stderr.decode("utf-8", "replace").strip()[:300])
        for line in p.stdout.decode("ascii", "replace").splitlines():
            sha, _, ref = line.partition("\t")
            if ref.strip() == REF and SHA_RE.match(sha):
                return sha
        raise SyncError("ls-remote: no %s at the source" % REF)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def fetch_main(source, isolate=True):
    """(sha, block, {path: bytes}) for main at source: the hook block and every file it pins, nothing else."""
    scratch = tempfile.mkdtemp(prefix="wtguard-")
    try:
        env = _git_env(scratch, isolate)
        cred = _cred_args(source, isolate)
        repo = os.path.join(scratch, "r.git")
        subprocess.run(["git", "init", "-q", "--bare", repo], env=env, check=True, capture_output=True)
        for key, value in (("remote.origin.url", source), ("remote.origin.promisor", "true"),
                           ("remote.origin.partialclonefilter", "blob:none"), ("extensions.partialclone", "origin")):
            _git(repo, ["config", key, value], env)
        _git(repo, ["fetch", "-q", "--no-tags", "--depth", "1", "--filter=blob:none", "origin",
                    "+%s:refs/heads/main" % REF], env, cred)
        sha = _git(repo, ["rev-parse", "refs/heads/main"], env).strip()
        if not SHA_RE.match(sha):
            raise SyncError("fetched main is not a commit id")
        tree = {}
        for line in _git(repo, ["ls-tree", "-r", "refs/heads/main", "--", "tools/hooks"], env).splitlines():
            meta, _, path = line.partition("\t")
            parts = meta.split()
            if len(parts) == 3 and parts[1] == "blob":
                tree[path] = parts[2]
        if BLOCK not in tree:
            raise SyncError("main has no %s" % BLOCK)
        _git(repo, ["-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags", "--no-write-fetch-head",
                    "--recurse-submodules=no", "--filter=blob:none", "--stdin", "origin"], env, cred,
             stdin=(tree[BLOCK] + "\n").encode("ascii"))
        block = json.loads(_git(repo, ["cat-file", "blob", tree[BLOCK]], env, binary=True).decode("utf-8"))
        pinned = check_block(block)
        missing = [p for p in pinned if p not in tree]
        if missing:
            raise SyncError("main's hook block pins files main does not hold: %s" % ", ".join(missing))
        wants = "".join(tree[p] + "\n" for p in pinned).encode("ascii")
        _git(repo, ["-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "--no-tags", "--no-write-fetch-head",
                    "--recurse-submodules=no", "--filter=blob:none", "--stdin", "origin"], env, cred, stdin=wants)
        files = {p: _git(repo, ["cat-file", "blob", tree[p]], env, binary=True) for p in pinned}
        return sha, block, files
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# ---- the hook block ----------------------------------------------------------------------------------------------

def check_block(block):
    """The pinned paths, after the checks every install depends on. Raises SyncError on a block that could pin a
    file outside tools/hooks/, run an event no file serves, or set a variable outside WT_*."""
    if not isinstance(block, dict) or block.get("format") != 1:
        raise SyncError("hook block: unknown format")
    pinned = block.get("pinned")
    if not isinstance(pinned, list) or not all(isinstance(p, str) for p in pinned):
        raise SyncError("hook block: pinned is not a list of paths")
    for p in pinned:
        if not p.startswith("tools/hooks/") or ".." in p.split("/") or "\\" in p:
            raise SyncError("hook block: %s is outside tools/hooks/" % p)
    for must in (BLOCK, LAUNCH, "tools/hooks/guard_sync.py"):
        if must not in pinned:
            raise SyncError("hook block: %s is not pinned" % must)
    events = block.get("events") or {}
    for name, ev in events.items():
        if not re.match(r"^[a-z][a-z0-9_-]*$", name) or ev.get("target") not in pinned:
            raise SyncError("hook block: event %s runs a file the block does not pin" % name)
        if not all(isinstance(a, str) for a in ev.get("args", [])):
            raise SyncError("hook block: event %s has a non-text argument" % name)
        if ev.get("direct") and (EVENTS_FAIL.get(name, 0) or ev.get("target") != "tools/hooks/guard_sync.py"):
            raise SyncError("hook block: only the sync event may skip launch.py")
    for hook_event, entries in (block.get("hooks") or {}).items():
        for entry in entries:
            if entry.get("event") not in events:
                raise SyncError("hook block: %s names an unknown event" % hook_event)
    for key, value in (block.get("env") or {}).items():
        if not re.match(r"^WT_[A-Z0-9_]+$", key) or not isinstance(value, str):
            raise SyncError("hook block: env %s is not a WT_ variable with a text value" % key)
    return sorted(set(pinned))


def render_command(python, launch, event):
    """The hook command. Both files are tested first, and the launcher runs without exec, since a failed exec
    under bash exits 127 and a crashed launcher exits 1, both of which the harness reads as an allow.
    Exit 0 and exit 2 pass through; anything else, or a missing file, refuses a tool call only
    in a Latent Trace checkout (one holding tools/hooks/hook_block.json): the user settings reach every project,
    and a lost folder must not lock every project on the machine."""
    fail = EVENTS_FAIL.get(event, 0)
    return ('if [ -f "%s" ] && [ -f "%s" ]; then "%s" -I -S "%s" %s; rc=$?; '
            '{ [ $rc -eq 0 ] || [ $rc -eq 2 ]; } && exit $rc; fi; '
            'if [ -f "${CLAUDE_PROJECT_DIR:-.}/tools/hooks/hook_block.json" ]; then echo "Latent Trace pinned guard: '
            '%s or %s is missing or failed; run the bootstrap (the job brief, '
            '4a)" >&2; exit %d; fi; exit 0' % (launch, python, python, launch, event, launch, python, fail))


def render_direct(python, target, args):
    """The sync's own command: it runs the installed version's guard_sync.py without launch.py, so the sync that
    repairs launch.py does not depend on it. It never refuses."""
    return ('if [ -f "%s" ] && [ -f "%s" ]; then exec "%s" -I -S "%s" %s; fi; exit 0'
            % (target, python, python, target, " ".join(args)))


def render_hooks(block, python, launch, version_dir=None):
    out = {}
    events = block.get("events", {})
    for hook_event, entries in block.get("hooks", {}).items():
        for entry in entries:
            ev = events.get(entry["event"], {})
            if ev.get("direct") and version_dir:
                command = render_direct(python, _fwd(os.path.join(version_dir, *ev["target"].split("/"))),
                                        ev.get("args", []))
            else:
                command = render_command(python, launch, entry["event"])
            item = {"hooks": [{"type": "command", "command": command}]}
            if entry.get("matcher"):
                item = {"matcher": entry["matcher"], **item}
            out.setdefault(hook_event, []).append(item)
    return out


def _owned(item):
    return any(OWNER_MARK in str(h.get("command", "")) for h in item.get("hooks", []) if isinstance(h, dict))


def merge_settings(current, block, python, launch, version_dir=None):
    """The user settings with this guard's hook entries and WT_* variables replaced and nothing else touched."""
    data = dict(current) if isinstance(current, dict) else {}
    hooks = {k: [i for i in v if not _owned(i)] for k, v in (data.get("hooks") or {}).items()}
    for event, items in render_hooks(block, python, launch, version_dir).items():
        hooks.setdefault(event, []).extend(items)
    hooks = {k: v for k, v in hooks.items() if v}
    if hooks:
        data["hooks"] = hooks
    else:
        data.pop("hooks", None)
    env = dict(data.get("env") or {})
    env.update(block.get("env") or {})
    if env:
        data["env"] = env
    return data


# ---- install -----------------------------------------------------------------------------------------------------

def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def install(gh, sha, block, files, source, python=None, settings=None):
    """Write versions/<sha>/, launch.py and current, in that order, then the user settings. Returns a line."""
    versions = os.path.join(gh, "versions")
    os.makedirs(versions, exist_ok=True)
    final = os.path.join(versions, sha)
    if not _version_ok(final):
        staging = tempfile.mkdtemp(prefix="incoming-", dir=gh)
        for path, data in files.items():
            dest = os.path.join(staging, *path.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(data)
        manifest = {"format": 1, "commit": sha, "source": source, "fetched": _now(),
                    "files": {p: _sha256(d) for p, d in sorted(files.items())}, "events": block.get("events", {})}
        with open(os.path.join(staging, "MANIFEST.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=1, sort_keys=True)
        shutil.rmtree(final, ignore_errors=True)
        os.replace(staging, final)
    _write_atomic(os.path.join(gh, "launch.py"), files[LAUNCH])
    _write_atomic(os.path.join(gh, "current"), (sha + "\n").encode("ascii"))
    line = "installed %s" % sha[:12]
    if settings:
        python = _fwd(python or _hook_python(gh))
        launch = _fwd(os.path.join(gh, "launch.py"))
        try:
            with open(settings, "rb") as fh:
                raw = fh.read()
        except OSError:
            raw = None
        before = _read_json(settings, None)
        if before is None and raw is not None:
            return line + "; user settings unreadable, hook block not written"
        merged = merge_settings(before or {}, block, python, launch, final)
        if merged != before:
            os.makedirs(os.path.dirname(settings), exist_ok=True)
            data = (json.dumps(merged, indent=2) + "\n").encode("utf-8")
            _write_atomic(settings, data)
            _keep_sidecar(settings, raw, data)
            line += "; hook block written"
    _prune(versions, sha)
    return line


USER_SETTINGS_SIDECAR = ".wt_user_settings.sha256"     # tools/remote_setup/user_settings.py::SIDECAR


def _keep_sidecar(settings, before, after):
    """user_settings.py (WT_USER_SETTINGS=1 surfaces) replaces the settings file only while its sidecar names the
    file's hash. When the sidecar named the file before this merge, it names the merged file after, so the next
    container start renders the repo's rules again and this sync merges its block back in."""
    side = os.path.join(os.path.dirname(settings), USER_SETTINGS_SIDECAR)
    try:
        with open(side, encoding="utf-8") as fh:
            recorded = fh.read().strip()
    except OSError:
        return
    if before is not None and recorded == _sha256(before):
        _write_atomic(side, (_sha256(after) + "\n").encode("ascii"))


def _hook_python(gh):
    """The interpreter the bootstrap recorded; a later --run never chooses another."""
    return _read_json(os.path.join(gh, "state.json"), {}).get("python") or sys.executable


def check_python(python, gh):
    """Refuse an interpreter inside a served checkout, the temp folder or the guard's own folder: the hook
    command execs it on every tool call, and a session can write those places."""
    real = os.path.normcase(os.path.realpath(python))
    roots = _read_json(os.path.join(gh, "projects.json"), {}).get("roots", [])
    for place in [*roots, tempfile.gettempdir(), gh]:
        base = os.path.normcase(os.path.realpath(place))
        if real == base or real.startswith(base.rstrip("\\/") + os.sep):
            raise SyncError("the interpreter %s sits under %s, which a session can write" % (python, place))
    return python


def _walk_fault(folder, listed_files):
    """The first entry in the version folder its manifest does not account for: a file it does not list (a
    planted __pycache__/*.pyc would run in place of its source), a folder no listed file sits in, or a link or
    junction anywhere. None when the folder is exactly its manifest. Mirrored in guard_launch.py."""
    files = {os.path.normcase(os.path.join(folder, *p.split("/"))) for p in listed_files}
    files.add(os.path.normcase(os.path.join(folder, "MANIFEST.json")))
    dirs = {os.path.normcase(folder)}
    for f in files:
        d = os.path.dirname(f)
        while d.startswith(os.path.normcase(folder)) and d not in dirs:
            dirs.add(d)
            d = os.path.dirname(d)
    isjunction = getattr(os.path, "isjunction", lambda _p: False)
    for base, subdirs, names in os.walk(folder):
        for n in subdirs:
            p = os.path.join(base, n)
            if os.path.normcase(p) not in dirs or os.path.islink(p) or isjunction(p):
                return p
        for n in names:
            p = os.path.join(base, n)
            if os.path.normcase(p) not in files or os.path.islink(p):
                return p
    return None


def _version_ok(folder):
    manifest = _read_json(os.path.join(folder, "MANIFEST.json"), None)
    if not manifest:
        return False
    if _walk_fault(folder, manifest.get("files", {})):
        return False
    for path, digest in manifest.get("files", {}).items():
        try:
            with open(os.path.join(folder, *path.split("/")), "rb") as fh:
                if _sha256(fh.read()) != digest:
                    return False
        except OSError:
            return False
    return True


def _prune(versions, keep_sha):
    try:
        names = [n for n in os.listdir(versions) if SHA_RE.match(n) and n != keep_sha]
        names.sort(key=lambda n: os.path.getmtime(os.path.join(versions, n)), reverse=True)
        for name in names[KEEP - 1:]:
            shutil.rmtree(os.path.join(versions, name), ignore_errors=True)
    except OSError:
        pass


def installed(gh):
    try:
        with open(os.path.join(gh, "current"), encoding="ascii") as fh:
            sha = fh.read().strip()
        return sha if SHA_RE.match(sha) else None
    except OSError:
        return None


class _Lock:
    def __init__(self, gh):
        self.path = os.path.join(gh, "sync.lock")
        self.held = False

    def __enter__(self):
        try:
            # A first bootstrap takes the lock before anything has made the folder.
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            if time.time() - os.path.getmtime(self.path) > LOCK_STALE_S:
                os.remove(self.path)
        except OSError:
            pass
        try:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            self.held = True
        except OSError:
            self.held = False
        return self

    def __exit__(self, *exc):
        if self.held:
            try:
                os.remove(self.path)
            except OSError:
                pass


def sync(home=None, source=URL, isolate=True, settings=None, python=None, force=False):
    """One sync. Returns a one-line result. Never installs anything but main at source."""
    gh = guard_home(home)
    os.makedirs(gh, exist_ok=True)
    settings = settings_path(home) if settings is None else settings
    with _Lock(gh) as lock:
        if not lock.held:
            return "another sync is running"
        state = _read_json(os.path.join(gh, "state.json"), {})
        state["checked"] = _now()            # written on a failure too, so the throttle holds and no retry storms
        try:
            head = remote_head(source, isolate)
            if not force and head == installed(gh) and _version_ok(os.path.join(gh, "versions", head)):
                line = "up to date at %s" % head[:12]
                if not _launch_ok(gh, head):
                    _write_atomic(os.path.join(gh, "launch.py"), _files_of(gh, head)[LAUNCH])
                    line += "; launch.py rewritten from the installed version"
                if settings and state.get("settings_written") != [head, os.path.abspath(settings)]:
                    block = _read_json(os.path.join(gh, "versions", head, *BLOCK.split("/")), None)
                    if block:
                        line = install(gh, head, block, _files_of(gh, head), source, python, settings)
            else:
                sha, block, files = fetch_main(source, isolate)
                line = install(gh, sha, block, files, source, python, settings)
                head = sha
            written = [head, os.path.abspath(settings)] if settings and "unreadable" not in line else None
            state.update({"installed": head, "settings_written": written, "error": None})
            return line
        except (SyncError, OSError, ValueError, subprocess.SubprocessError) as exc:
            state["error"] = str(exc)[:300]
            raise
        finally:
            # Re-read before writing, so a bootstrap's register() between this sync's read and its write keeps
            # what it recorded; this sync owns only these keys.
            fresh = _read_json(os.path.join(gh, "state.json"), {})
            fresh.update({k: state[k] for k in ("checked", "installed", "settings_written", "error") if k in state})
            _write_atomic(os.path.join(gh, "state.json"), json.dumps(fresh, indent=1).encode("utf-8"))


def remerge(gh, settings):
    """Write the installed version's hook block into settings again, fetching nothing."""
    sha = installed(gh)
    folder = os.path.join(gh, "versions", sha or "none")
    if not sha or not _version_ok(folder):
        raise SyncError("no sound installed copy to merge")
    block = _read_json(os.path.join(folder, *BLOCK.split("/")), None)
    return install(gh, sha, block, _files_of(gh, sha), "installed copy", None, settings)


def _launch_ok(gh, sha):
    """launch.py is checked by nothing when it runs, so each sync compares it with the installed version's copy."""
    try:
        with open(os.path.join(gh, "launch.py"), "rb") as a, \
                open(os.path.join(gh, "versions", sha, *LAUNCH.split("/")), "rb") as b:
            return a.read() == b.read()
    except OSError:
        return False


def _files_of(gh, sha):
    folder = os.path.join(gh, "versions", sha)
    manifest = _read_json(os.path.join(folder, "MANIFEST.json"), {})
    out = {}
    for path in manifest.get("files", {}):
        with open(os.path.join(folder, *path.split("/")), "rb") as fh:
            out[path] = fh.read()
    return out


def register(gh, project, container=False, python=None):
    """Serve project; record the lane and, when given, the interpreter the hook command execs."""
    os.makedirs(gh, exist_ok=True)
    path = os.path.join(gh, "projects.json")
    data = _read_json(path, {"roots": []})
    root = os.path.abspath(project)
    if root not in data.get("roots", []):
        data.setdefault("roots", []).append(root)
    _write_atomic(path, (json.dumps(data, indent=1) + "\n").encode("utf-8"))
    state = _read_json(os.path.join(gh, "state.json"), {})
    state["lane"] = "container" if container else "keyboard"
    if python:
        chosen = _fwd(check_python(python, gh))
        recorded = state.get("python")
        if recorded and recorded != chosen:
            # The hook execs this interpreter on every tool call, and a session may run the bootstrap, so the first
            # one recorded stands; the maintainer removes "python" from state.json by hand after a Python upgrade.
            raise SyncError("the hook's interpreter is fixed at %s; %s was not recorded" % (recorded, chosen))
        state["python"] = chosen
    _write_atomic(os.path.join(gh, "state.json"), json.dumps(state, indent=1).encode("utf-8"))


def session_start(home=None):
    """Start one detached sync and return at once: a session start never waits on the network. A container's
    setup syncs before any session, so a container session starts none; on Windows there are no containers,
    and the lane mark is ignored there."""
    gh = guard_home(home)
    state = _read_json(os.path.join(gh, "state.json"), {})
    if state.get("lane") == "container" and os.name != "nt":
        return 0
    try:
        last = datetime.datetime.strptime(state.get("checked", ""), "%Y-%m-%dT%H:%M:%SZ")
        age = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - last).total_seconds()
        if 0 <= age < THROTTLE_S:
            return 0
    except ValueError:
        pass
    log = open(os.path.join(gh, "sync.log"), "ab")
    kwargs = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([sys.executable, "-I", "-S", os.path.abspath(__file__), "--run"], **kwargs)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--session-start", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--bootstrap", action="store_true")
    mode.add_argument("--status", action="store_true")
    ap.add_argument("--project", help="with --bootstrap: the checkout the guard serves")
    ap.add_argument("--container", action="store_true", help="with --bootstrap: a cloud container's setup")
    args = ap.parse_args(argv)
    gh = guard_home()
    try:
        if args.session_start:
            return session_start()
        if args.status:
            print("installed %s; main %s" % (installed(gh), remote_head(URL)))
            return 0
        if args.bootstrap:
            if not args.project:
                ap.error("--bootstrap needs --project")
            if args.container and os.name == "nt":
                raise SyncError("--container serves a cloud container's first setup only")
            if args.container and installed(gh):
                # --container drops the git isolation, so over an installed copy it fetches nothing: only
                # an isolated fetch replaces an installed copy. It merges the installed version's block back
                # into the settings a WT_USER_SETTINGS render replaced. It serves --project too, so a container
                # home reused at another checkout path covers that checkout; the merge runs first, so an
                # unsound copy writes nothing.
                with _Lock(gh) as lock:
                    if not lock.held:
                        raise SyncError("another sync is running; run the bootstrap again in a minute")
                    line = remerge(gh, settings_path())
                    register(gh, args.project, True)
                print("guard_sync: " + line)
                return 0
            with _Lock(gh) as lock:
                if not lock.held:
                    raise SyncError("another sync is running; run the bootstrap again in a minute")
                register(gh, args.project, args.container, python=sys.executable)
            line = sync(source=URL, isolate=not args.container, force=True)
            if line == "another sync is running":
                raise SyncError("another sync started first; run the bootstrap again in a minute")
            print("guard_sync: " + line)
            return 0
        print("%s guard_sync: %s" % (_now(), sync(source=URL)))
        return 0
    except (SyncError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print("%s guard_sync: kept the installed copy: %s" % (_now(), exc), file=sys.stderr)
        return 0 if args.session_start or args.run else 1


if __name__ == "__main__":
    sys.exit(main())
