#!/usr/bin/env python3
"""
orient.py - one-command Latent Trace session orientation.

Runs the two existing checkers (ops_check.py, state.py) so their logic stays
single-sourced, then prints session pointers (newest handoff + same-day flag,
the priority desk with its open items and last logged message, ordered reads)
and the hot-cache (stable conventions + spine IDs, navigation only).

Does NOT replace the orientation READS - PROJECT_INSTRUCTIONS, the context brief,
and the newest handoff are still read with the file tool. It replaces the
mechanical scatter of Step 0-5 with one call.

Usage:  python3 orient.py            (from repo root)
        python3 orient.py --full     (every block whole)

The default is compact. The whole print had grown to
193,136 characters, six times what a local harness shows inline, so most of it was
cut or read back from disk on every session. The default keeps everything that asks for
action (FAIL and WARN lines, unfinished jobs, one line per open loop, rising lesson
classes) and names where the rest lives.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
TODAY = date.today()
BAR = "#" * 60

# Windows consoles default to cp1252, which cannot encode characters the repo's own
# docs use freely -- Open_Loops.md's "->" arrows (U+2192) crashed every orient run on
# this box until PYTHONIOENCODING was set by hand. Reconfigure once, here, so no
# individual print has to care: UTF-8 where the stream accepts it, and errors="replace"
# so a stubborn console degrades a glyph to "?" instead of killing the run. Orientation
# must never fail on a character.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

class ss:
    """Runs a checker captured, so orient can shorten what it prints."""

    @staticmethod
    def read_text(relpath, root):
        return None

    @staticmethod
    def run_checker(relpath, root):
        try:
            r = subprocess.run([sys.executable, str(Path(root) / relpath)],
                               cwd=str(root), capture_output=True, text=True)
        except OSError as exc:
            return {"rc": 1, "stdout": "", "stderr": str(exc), "truncated": False}
        return {"rc": r.returncode, "stdout": r.stdout or "", "stderr": r.stderr or "", "truncated": False}


def _read(relpath):
    """Read a repo file as text; None when it is absent."""
    if ss is not None:
        t = ss.read_text(relpath, ROOT)
        if t is not None:
            return t
    p = ROOT / relpath
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else None


def _section(text, header_regex, max_lines):
    """First markdown section whose header matches, truncated and indented for the digest."""
    if not text:
        return None
    m = re.search(rf"(^{header_regex}.*?)(?=^##\s)", text, re.DOTALL | re.MULTILINE)
    if not m:
        return None
    lines = m.group(1).strip().splitlines()
    if len(lines) > max_lines:
        lines = lines[:max_lines] + ["... (truncated -- read the full file with the file tool)"]
    return "\n".join("  " + ln for ln in lines)


def handoff_action_items(relpath):
    return _section(_read(relpath), r"##\s*0\.", 18)


FULL_HINT = "orient.py --full"
WARNS_SHOWN = 2
LINE_WIDTH = 160


def _clip(line, width=LINE_WIDTH):
    return line if len(line) <= width else line[:width - 3] + "..."


def compact_checker(text, per_section=WARNS_SHOWN):
    """ops_check's report with the sections that passed folded into one count: every FAIL line
    whole, up to ``per_section`` WARN lines a section (clipped), and the closing summary. Pure."""
    out, sections, ok_sections, tail = [], [], 0, None
    header, warns, fails = None, [], []

    def close():
        nonlocal ok_sections
        if header is None:
            return
        if not warns and not fails:
            ok_sections += 1
            return
        sections.append(header)
        sections.extend(fails)
        sections.extend(_clip(w) for w in warns[:per_section])
        if len(warns) > per_section:
            sections.append("    (+%d more WARN in this section; %s)"
                            % (len(warns) - per_section, FULL_HINT))

    for line in text.splitlines():
        if tail is not None:
            tail.append(line)
        elif line.startswith("====="):
            close()
            header = None
            tail = [line]
        elif line.startswith("-- "):
            close()
            header, warns, fails = line, [], []
        elif header is None:
            out.append(line)
        elif "FAIL" in line:
            fails.append(line)
        elif "WARN" in line:
            warns.append(line)
    close()
    out += sections
    out.append("  %d section(s) OK, not shown (%s)" % (ok_sections, FULL_HINT))
    return "\n".join(out + (tail or []))


_STATUS = re.compile(r"^\|\s*status\s*\|\s*([^|\n]*)", re.MULTILINE | re.IGNORECASE)


def compact_running(text):
    """The job registry without the records whose status is DONE, and a count of them. A block
    with no status row, or any other status, prints whole. Pure."""
    kept, done = [], 0
    for block in re.split(r"\n-{3,}\r?\n", text):
        status = _STATUS.search(block)
        if status and status.group(1).strip().upper().startswith("DONE"):
            done += 1
        elif block.strip():
            kept.append(block.strip())
    note = "  %d finished job record(s) not shown (status DONE; %s)" % (done, FULL_HINT)
    return "\n\n---\n\n".join(kept + [note])


def compact_loops(text):
    """One line per row of Open_Loops' Open table (the loop's name, its stage word, its owner),
    so every open loop is still surfaced at orient. The Ruled out and Closed sections are left to
    the file. Pure."""
    m = re.search(r"^## Open\s*\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    if not m:
        return "  (no '## Open' section found; read docs/Open_Loops.md)"
    rows, stages = [], {}
    for line in m.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 3 or cells[0] in ("Loop", "") \
                or set(cells[0]) <= set("-: "):
            continue
        name = cells[0].split(":", 1)[0].strip()
        stage = (re.search(r"[A-Za-z]+", cells[1]) or [""])[0].lower() or "?"
        stages[stage] = stages.get(stage, 0) + 1
        rows.append("  - %s | %s | %s" % (_clip(name, 50), stage, _clip(cells[2], 24)))
    count = ", ".join("%s %d" % kv for kv in sorted(stages.items()))
    head = ("  %d open loop(s) (%s); each row's next step is in docs/Open_Loops.md, and the "
            "Ruled out and Closed sections are not shown (%s)" % (len(rows), count, FULL_HINT))
    return "\n".join([head] + rows)


def compact_loopmine(text):
    """loop_mine's report cut to its rising lesson classes (clipped) and a count of the rest;
    the whole report stays in work/loop_mine/proposals.md, the path its last line names. Pure."""
    lines = text.splitlines()
    rising = [_clip(ln) for ln in lines if ln.startswith("- **Lesson") and ": rising**" in ln]
    other = sum(1 for ln in lines if ln.startswith("- **")) - len(rising)
    pointer = [ln for ln in lines if ln.startswith("-> ")]
    head = "  %d rising lesson class(es) below; %d other proposal line(s) not shown" % (
        len(rising), other)
    return "\n".join([head] + rising + pointer)


class _Deferred:
    """The serial schedule: the call runs when orient asks for its result, at the place it always
    ran. WT_ORIENT_SERIAL=1 selects it, and a private test compares against it."""

    def __init__(self, fn, args, kwargs):
        self._call = (fn, args, kwargs)

    def result(self):
        fn, args, kwargs = self._call
        return fn(*args, **kwargs)


def start_checkers(pool):
    """Start the checkers that read nothing another one writes, and return them by name.

    orient ran ops_check.py, state.py, loop_mine, the micro-skills and
    the token meter one after another, and their times added up. None of them reads what another
    writes (ops_check and state.py write no shared file; loop_mine writes
    only work/loop_mine/; the other two read transcripts), so they start together and orient waits
    on each where it used to run it, which keeps every line in its place. A checker that can stop
    for a passphrase prompt is left out and runs at its own place in main(). With pool None each
    call runs when its result is asked for (_Deferred)."""
    def start(fn, *args, **kwargs):
        return pool.submit(fn, *args, **kwargs) if pool is not None else _Deferred(fn, args, kwargs)

    py, cwd = sys.executable, str(ROOT)
    started = {}
    if ss is not None:
        started["ops_check.py"] = start(ss.run_checker, "ops_check.py", ROOT)
        started["state.py"] = start(ss.run_checker, "state.py", ROOT)
    started["loop_mine"] = start(subprocess.run, [py, str(ROOT / "tools" / "loops" / "loop_mine.py")],
                                 cwd=cwd, capture_output=True, text=True)
    started["meter"] = start(subprocess.run, [py, str(ROOT / "tools" / "context_cost.py"),
                                              "--recent", "10", "--orient"],
                             cwd=cwd, capture_output=True, text=True, timeout=45)
    return started


def run(script, compact=None, pending=None):
    print(f"\n{BAR}\n# {script}\n{BAR}")
    if ss is None:
        return subprocess.run([sys.executable, str(ROOT / script)], cwd=str(ROOT)).returncode
    res = pending.result() if pending is not None else ss.run_checker(script, ROOT)
    if res["stdout"] and compact is not None:
        res["stdout"] = compact(res["stdout"])
    if res["stdout"]:
        print(res["stdout"], end="" if res["stdout"].endswith("\n") else "\n")
    if res["truncated"]:
        print(f"  [DEGRADED] the sandbox mount served {script} truncated; its output is "
              f"UNVERIFIED here. Run `py -3.13 {script}` terminal-side for a clean result.")
    elif res["stderr"]:
        print(res["stderr"], end="")
    return res["rc"]


def remote_view_check(root, runner=subprocess.run):
    """Compare the fetched origin/<default> ref against a live `git ls-remote`.

    Stale-remote-view tripwire: a cloud-container
    `git fetch` can serve origin/main BEHIND the true head, and a branch restart onto
    the stale head would silently rewind the tree mid-task. ls-remote asks the remote directly and is the authority; a
    divergence gets ONE self-heal refetch, and a persisting mismatch is reported STALE.

    Returns (status, branch, local_sha, live_sha); status in
    {"fresh", "refreshed", "stale", "skipped"} ("skipped" = offline or no ref, never
    an error). Pure verdict logic over an injectable runner (tests fake the git shell).
    """
    def git(args, timeout):
        r = runner(["git"] + args, cwd=str(root), capture_output=True, text=True,
                   timeout=timeout)
        return r.returncode, (r.stdout or "").strip()

    rc, head = git(["symbolic-ref", "-q", "refs/remotes/origin/HEAD"], 10)
    branch = head.rsplit("/", 1)[-1] if rc == 0 and head else "main"
    rc, local = git(["rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}"], 10)
    if rc != 0 or not local:
        return ("skipped", branch, "", "")
    rc, out = git(["ls-remote", "origin", f"refs/heads/{branch}"], 30)
    if rc != 0 or not out:
        return ("skipped", branch, local, "")
    live = out.split()[0]
    if live == local:
        return ("fresh", branch, local, live)
    git(["fetch", "origin", branch], 60)
    rc, local2 = git(["rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}"], 10)
    local = local2 if rc == 0 and local2 else local
    return ("refreshed" if local == live else "stale", branch, local, live)


def _remote_view_report(status, branch, local, live):
    """Pure. The orient line for a remote_view_check verdict; None when silent."""
    if status == "refreshed":
        return (f"  origin/{branch} was stale (fetched view != live remote) - "
                f"refetched to {live[:9]}")
    if status == "stale":
        return (f"  WARN  STALE REMOTE VIEW: origin/{branch} fetched={local[:9]} "
                f"live={live[:9]} (ls-remote is the authority). Do NOT reset or restart "
                f"any branch onto origin/{branch} until `git fetch origin {branch}` "
                f"agrees with `git ls-remote origin {branch}`.")
    return None


SUITE_DEPS = ("pytest", "pandas", "numpy", "requests", "urllib3", "certifi")


PIN_MANIFESTS = ("requirements-test.txt", "requirements-render.txt")


def pin_drift(root):
    """The names of the pinned packages this environment does not hold at their pins, across the two
    manifests setup_env.sh installs. In-process: loads
    tools/remote_setup/pins.py by path and reads importlib.metadata, so the no-op path pays no
    subprocess. A manifest that is absent is skipped; any other error propagates to the caller."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "wt_remote_pins", Path(root) / "tools" / "remote_setup" / "pins.py")
    pins = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pins)
    names = []
    for manifest in PIN_MANIFESTS:
        p = Path(root) / manifest
        if not p.is_file():
            continue
        wanted = pins.pins(p.read_text(encoding="utf-8"))
        held = set(line.split(" ", 1)[0] for line in pins.drift(wanted))
        names += [name for name, _v in wanted if name in held and name not in names]
    return tuple(names)


def suite_deps_check(root, finder=None, runner=subprocess.run, posix=None, drift=pin_drift):
    """Ensure the pinned test manifest imports at its pins; install it via setup_env.sh when it does not.

    importing is not enough. A cloud image can ship a newer version of a
    pinned package, which imports, so an import-only check would read "ok" and the pins would
    never install. When every package imports, ``drift``
    (default pin_drift) names the packages off their pins in either manifest, and any drift runs the
    same setup script, with status "repinned". A drift read that raises reads as no drift.

    Remote-lane suite-deps parity: cloud containers
    arrive without the pinned manifest, so the frozen-fixture rule's before-side gate cannot run at all.
    Orient is the one call every lane makes first, so the deps are ensured HERE rather
    than in the maintainer-side environment config -- the decision
    is that no wiring step and no root-of-trust touch should stand
    between a fresh container and a runnable suite. POSIX only: the keyboard baseline
    manages its own environment.

    Returns (status, missing, rc); status in {"ok", "installed", "failed", "skipped"}
    ("skipped" = win32 or an unreadable import system, never an error). Best-effort by
    contract -- every caller ignores the verdict and orientation continues regardless.
    Injectable finder/runner/posix so tests fake the import system and the shell.
    """
    if posix is None:
        posix = sys.platform != "win32"
    if not posix:
        return ("skipped", (), 0)
    try:
        if finder is None:
            import importlib.util as _ilu
            finder = _ilu.find_spec
        missing = tuple(m for m in SUITE_DEPS if finder(m) is None)
    except Exception:
        return ("skipped", (), 0)
    done = "installed"
    if not missing:
        try:
            missing = tuple(drift(root) or ())
        except Exception:
            missing = ()
        if not missing:
            return ("ok", (), 0)
        done = "repinned"
    if os.environ.get("LT_SELF_INSTALL") != "1" or not (Path(root) / "tools" / "remote_setup" / "setup_env.sh").exists():
        return ("skipped", missing, 0)
    try:
        r = runner(["sh", str(Path(root) / "tools" / "remote_setup" / "setup_env.sh")],
                   cwd=str(root), timeout=600)
        rc = r.returncode
    except Exception:
        return ("failed", missing, -1)
    return (done if rc == 0 else "failed", missing, rc)


def _suite_deps_report(status, missing, rc):
    """Pure. The orient line for a suite_deps_check verdict; None when silent."""
    if status == "installed":
        return (f"  suite deps were missing ({', '.join(missing)}) - "
                f"pinned manifest installed")
    if status == "repinned":
        return (f"  suite deps were off their pins ({', '.join(missing)}) - "
                f"pinned manifests installed")
    if status == "failed":
        return (f"  WARN  suite deps missing or off their pins ({', '.join(missing)}) and "
                f"setup_env.sh rc={rc}: the suite CANNOT run, so the frozen-fixture rule's before-side "
                f"gate is unavailable. Fix before claiming any test result: "
                f"sh tools/remote_setup/setup_env.sh")
    return None


SHARD_NAMES_SHOWN = 6


def shard_merge_line(merged, where, shown=SHARD_NAMES_SHOWN):
    """The line orient prints after folding stanza shards. A fresh clone folds every shard ever
    committed, and naming each one put 565 names (18,793 characters) at the top of every remote
    session. Past `shown` names the line gives the count and the newest,
    which `merge_handoff_stanzas` returns last; the folder named in `where` holds the rest."""
    names = ["%s/%s" % m for m in merged]
    if len(names) <= shown:
        return "  stanza shards merged into %s: %s" % (where, ", ".join(names))
    return "  %d stanza shards merged into %s; newest: %s (+%d earlier)" % (
        len(names), where, ", ".join(names[-shown:]), len(names) - shown)


def handoff_view_dir(root=ROOT, environ=None):
    """Where orient writes the merged day handoffs: the gitignored work/handoff_view/, in
    every lane. The in-tree merge left each session on a dirty tree of other jobs' stanzas,
    neither the session's to commit (the two-lane division scoped commits) nor to discard. The cloud lane
    moved first; the local checkout followed once day files stopped being committed and the Cowork lane that
    read the folded tree was retired: its untracked day files failed the next job's
    clean-tree pre-flight. `environ` is kept for callers that pass it; it no longer matters."""
    return Path(root) / "work" / "handoff_view"


def newest_handoff(folders=None):
    """(date, path) of the newest Session_Handoff across ``folders``; on a tie the later
    folder wins, so a merged view listed after the tracked folder is the one read."""
    best = (None, None)
    for folder in folders or [ROOT / "docs" / "session-handoffs"]:
        if not folder.is_dir():
            continue
        for f in folder.glob("Session_Handoff_*.md"):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", f.name)
            if m:
                d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
                if best[0] is None or d >= best[0]:
                    best = (d, f)
    return best


def _rel(p):
    try:
        return Path(p).relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def hotcache():
    p = ROOT / "docs" / "context" / "hotcache.md"
    if not p.exists():
        return
    print(f"\n{BAR}\n# hot-cache (stable conventions + spine IDs - navigation only)\n{BAR}")
    text = p.read_text(encoding="utf-8", errors="replace").rstrip()
    print(text)
    _print_scan("hotcache", text, path="docs/context/hotcache.md")


# Memory scan. Bad Memory (arXiv
# 2607.14611) found a payload planted in a memory file ran in 9 of 10 probes and outlived the session
# that read it, because a model rarely edits memory it inherits. These are the blocks orient prints from
# a file a session or a person wrote; each passes through the injection scanner's default mode, through
# ops_check's helpers, so orient and the knowledge-file lint read with one pair of eyes.
MEMORY_SCAN_SURFACES = ("handoff-section-0", "running", "open-loops", "loop-mine", "hotcache",
                        "authority-edits")
_MEMORY_SCAN = {}


def _ascii(s, limit=160):
    """One line, ASCII-safe (Windows stdout is cp1252, and a hidden character must print visibly)."""
    s = s.rstrip("\r\n")
    if len(s) > limit:
        s = s[:limit] + "..."
    return s.encode("ascii", "backslashreplace").decode("ascii")


def _memory_scanner():
    """(ops_check module, scan_text), loaded once; raises when either will not load."""
    if "oc" not in _MEMORY_SCAN:
        import importlib.util as _ilu
        spec = _ilu.spec_from_file_location("ops_check_memory_scan", ROOT / "ops_check.py")
        oc = _ilu.module_from_spec(spec)
        spec.loader.exec_module(oc)
        _MEMORY_SCAN["scan"] = oc._injection_scanner()[0]
        _MEMORY_SCAN["oc"] = oc
    return _MEMORY_SCAN["oc"], _MEMORY_SCAN["scan"]


def memory_scan_lines(surface, text, rows=False, path=None):
    """The lines orient prints after a block it read from a written file: one WARN per HIGH hit naming
    the surface, the line of the block and the scanner's snippet; MED hits counted on one line. `path`
    is the file the block was read from (repo-relative, POSIX), None for a block built from several or
    from a command. An ops_check.KNOWLEDGE_SCAN_ALLOW entry (a quotation read at calibration) holds only
    in its own file, matched by path and line hash together as ops_check matches it, so the same line
    printed from anywhere else still warns. `rows` names a markdown
    table row by its first cell (Open_Loops). A scanner that will not load says so once, never silence."""
    try:
        oc, scan = _memory_scanner()
    except Exception as e:  # noqa: BLE001 - orient reports, it never dies on the scan
        if _MEMORY_SCAN.get("failed"):
            return []
        _MEMORY_SCAN["failed"] = True
        return [f"  WARN  memory-scan did not run ({type(e).__name__}: {e}); "
                "nothing orient prints from a written file is scanned"]
    allowed = {(p, h) for p, h, _r in oc.KNOWLEDGE_SCAN_ALLOW}
    out, med = [], []
    for line, label, sev, snip, text_line in oc.located_hits(text or "", scan):
        if sev != "HIGH":
            med.append(label)
            continue
        if (path, oc.line_hash(text_line)) in allowed:
            continue
        where = f"line {line}"
        if rows and text_line.lstrip().startswith("|"):
            where = "row " + _ascii(text_line.strip().strip("|").split("|")[0].strip(), 60)
        out.append(f'  WARN  memory-scan {surface} {where}: {label} {sev} "{snip}"')
    if med:
        out.append(f"  memory-scan {surface}: {len(med)} MED hit(s) counted, not listed "
                   f"({', '.join(sorted(set(med)))})")
    return out


def _print_scan(surface, text, rows=False, path=None):
    for line in memory_scan_lines(surface, text, rows, path):
        print(line)


# Authority-file edits. Bad Memory's authors recommend reviewing edits
# to the instruction files; these are the files a session obeys. Row 59 says whether one carries a
# hidden character; this says what changed.
AUTHORITY_PATHS = ("CLAUDE.md", "AGENTS.md", "COWORK_INSTRUCTIONS.md", "skills", "docs/adr",
                   "docs/context/hotcache.md", ".claude/settings.json", "tools/hooks",
                   "docs/PROJECT_INSTRUCTIONS.md")
AUTHORITY_DAYS = 7
AUTHORITY_LINES_SHOWN = 20


def authority_edits(root=ROOT, ref="origin/main", days=AUTHORITY_DAYS, now=None, runner=subprocess.run):
    """The lines orient prints for the commits reachable from `ref` in the last `days` days that touched
    an AUTHORITY_PATHS file: short hash, date and subject, then each file's added lines,
    AUTHORITY_LINES_SHOWN to a commit and the rest counted. A shallow clone that cannot reach back that
    far says so and lists what it reaches. Local git only, no fetch."""
    def git(*args):
        r = runner(["git", *args], cwd=str(root), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=60)
        return r.returncode, r.stdout or ""

    since = (now or datetime.now(timezone.utc)) - timedelta(days=days)
    if git("rev-parse", "--verify", "-q", ref)[0] != 0:
        return [f"  {ref} is not in this clone; authority-file edits not listed"]
    out = []
    if git("rev-parse", "--is-shallow-repository")[1].strip() == "true":
        shallow = Path(root) / git("rev-parse", "--git-path", "shallow")[1].strip()
        dates = []
        for sha in (shallow.read_text(encoding="utf-8").split() if shallow.is_file() else []):
            rc, iso = git("show", "-s", "--format=%cI", sha)
            iso = iso.strip()
            if rc == 0 and iso:
                # git prints a UTC date with a Z suffix, which fromisoformat reads only from Python 3.11
                dates.append(datetime.fromisoformat(iso[:-1] + "+00:00" if iso.endswith("Z") else iso))
        if dates and max(dates) > since:
            out.append(f"  shallow clone: history reaches back only to {max(dates).date()}, short of "
                       f"{since.date()}; listing what it reaches")
    rc, log = git("log", ref, "--since=" + since.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S +0000"),
                  "--no-textconv", "--no-ext-diff", "--no-color", "-p", "-U0",
                  "--format=%x00%h%x09%cs%x09%s", "--", *AUTHORITY_PATHS)
    if rc != 0:
        return out + [f"  git log over {ref} failed (rc={rc}); authority-file edits not listed"]
    commits = log.split("\x00")[1:]
    for chunk in commits:
        head, _, diff = chunk.partition("\n")
        sha, day, subject = (head.split("\t", 2) + ["", ""])[:3]
        out.append(f"  {sha} {day} {_ascii(subject, 140)}")
        added, path = [], "?"
        for ln in diff.split("\n"):
            if ln.startswith("+++ "):
                path = ln[6:] if ln.startswith("+++ b/") else ln[4:]
            elif ln.startswith("+"):
                added.append((path, ln[1:]))
        shown_path = None
        for p, ln in added[:AUTHORITY_LINES_SHOWN]:
            if p != shown_path:
                out.append(f"    {_ascii(p, 140)}")
                shown_path = p
            out.append(f"      +{_ascii(ln)}")
        if len(added) > AUTHORITY_LINES_SHOWN:
            out.append(f"      ... {len(added) - AUTHORITY_LINES_SHOWN} more added line(s)")
        if not added:
            out.append("    (no added lines: a deletion, a rename or a mode change)")
    if not commits:
        out.append(f"  none in the last {days} days on {ref}")
    return out


def main(argv=None):
    full = "--full" in (sys.argv[1:] if argv is None else argv)

    print(f"LATENTRACE ORIENT  {TODAY}")

    # Remote-lane suite-deps parity: cloud containers arrive
    # without the pinned test manifest, so the frozen-fixture rule's before-side gate cannot run at
    # all. Orient is the one call every lane makes first, so ensure the deps here:
    # POSIX only (the keyboard baseline manages its own environment), installs
    # EXACTLY requirements-test.txt via tools/remote_setup/setup_env.sh (which
    # no-ops fast when every pin is already installed, tools/remote_setup/pins.py),
    # best-effort and never blocks orientation.
    try:
        line = _suite_deps_report(*suite_deps_check(ROOT))
        if line:
            print(line)
    except Exception:
        pass

    # The lane's git identity:
    # a container's AI default identity becomes LT researcher in the repo-local config before any
    # commit, so a squash merge has no Co-authored-by line to synthesize. A person's own identity
    # is left alone. Branch commits already made under the AI default are named, never rewritten
    # the squash pre-fill's Co-authored-by line is deleted at merge. Never blocks.
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "lane_identity", ROOT / "tools" / "remote_setup" / "lane_identity.py")
        lane_identity = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(lane_identity)
        if lane_identity.ensure(ROOT) == "set":
            print("  git identity was an AI default - set to %s (repo-local)" % lane_identity.NAME)
        stale = lane_identity.ai_commits(ROOT)
        if stale:
            print("  WARN %d commit(s) on this branch carry an AI identity (%s); the squash pre-fill "
                  "will add a Co-authored-by line for it - delete that line at merge"
                  % (len(stale), ", ".join(s for s, _, _ in stale[:6])))
    except Exception:
        pass

    # Remote-lane clone repair: fresh cloud-container
    # clones lack origin/HEAD, which breaks any tool that shells `git log origin/HEAD...`.
    # Local probe first so the network call
    # only fires when the ref is actually unset; best-effort, never blocks orientation.
    try:
        probe = subprocess.run(
            ["git", "symbolic-ref", "-q", "refs/remotes/origin/HEAD"],
            cwd=str(ROOT), capture_output=True, timeout=10)
        if probe.returncode != 0:
            fix = subprocess.run(
                ["git", "remote", "set-head", "origin", "-a"],
                cwd=str(ROOT), capture_output=True, timeout=20)
            if fix.returncode == 0:
                print("  origin/HEAD was unset (fresh clone) - repaired via set-head")
    except Exception:
        pass

    # Stale-remote-view tripwire: containers fetch
    # through a proxy that can serve a stale snapshot of the remote, and any branch restart onto that view silently rewinds the tree.
    # POSIX-gated like the suite-deps block -- the keyboard fetches GitHub directly, so it
    # pays no network tax here; offline lanes skip cleanly. Never blocks orientation.
    if sys.platform != "win32":
        try:
            line = _remote_view_report(*remote_view_check(ROOT))
            if line:
                print(line)
        except Exception:
            pass

    # fold any handoff-stanza shards into the
    # dated Session_Handoff BEFORE ops_check / the pointers read it (idempotent; a re-run
    # is a no-op). Every lane folds into the gitignored view (handoff_view_dir) so the
    # tree starts clean. Wrapped so a merge defect can never block orientation.
    view_dir = handoff_view_dir()
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location(
            "shard_logs", ROOT / "tools" / "loops" / "shard_logs.py")
        shard_logs = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(shard_logs)
        merged = shard_logs.merge_handoff_stanzas(ROOT, out_dir=view_dir)
        if merged:
            where = ("the dated handoff" if view_dir is None else
                     "the view %s/ (gitignored; the tracked tree stays clean)"
                     % _rel(view_dir))
            print(shard_merge_line(merged, where))
        # a shard and its folded copy both edited since the fold: neither is overwritten, a
        # person reconciles them
        for d, name in shard_logs.fold_conflicts(ROOT):
            print("  WARN stanza shard %s/%s and its copy in Session_Handoff_%s.md were both edited "
                  "after the fold; reconcile them by hand" % (d, name, d))
    except Exception as exc:
        shard_logs = None
        print(f"  (stanza-shard merge skipped: {type(exc).__name__})")

    # the legacy cycle log and each job's inputs/cycle_log/<job>.csv,
    # merged into the gitignored work/cycle_log_view.csv for anything that wants one file. The
    # readers merge in memory (shard_logs.read_cycle_rows), so the view never gates them.
    if shard_logs is not None:
        try:
            shard_logs.write_cycle_view(ROOT)
        except Exception as exc:
            print(f"  (cycle-log view skipped: {type(exc).__name__})")

    # The checkers start together once the fold above has written the view ops_check reads, and
    # each prints at its usual place (start_checkers). WT_ORIENT_SERIAL=1 runs them one at a time.
    pool = None if os.environ.get("WT_ORIENT_SERIAL") == "1" else ThreadPoolExecutor(max_workers=5)
    started = start_checkers(pool)
    rc_ops = run("ops_check.py", compact=None if full else compact_checker,
                 pending=started.get("ops_check.py"))
    rc_state = run("state.py", pending=started.get("state.py"))

    # installed-skill sync (terminal lane; no-ops in the Cowork sandbox where the store
    # is absent). Keeps the agent's loaded skills current with repo skills/.
    try:
        subprocess.run([sys.executable, str(ROOT / "tools" / "sync_skills.py")], cwd=str(ROOT))
    except Exception as exc:
        print(f"  (skill sync skipped: {type(exc).__name__})")
    # skill provenance: the store takes only skill text on
    # origin/main, so each installed skill that differs from main gets a line; silent when all match.
    try:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location("sync_skills", ROOT / "tools" / "sync_skills.py")
        _ss = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_ss)
        for line in _ss.provenance_lines():
            print("  " + line)
    except Exception as exc:
        print(f"  (skill provenance check skipped: {type(exc).__name__})")

    print(f"\n{BAR}\n# session pointers\n{BAR}")
    d, f = newest_handoff([ROOT / "docs" / "session-handoffs"]
                          + ([view_dir] if view_dir is not None else []))
    if d is None:
        print("  newest handoff: none yet")
    else:
        age = (TODAY - d).days
        if age == 0:
            rel = "TODAY - SAME-DAY: an earlier session already ran today; verify its 'Exact next actions' against the repo, don't re-do"
        elif age == 1:
            rel = "yesterday"
        else:
            rel = f"{age}d ago - note the gap explicitly"
        print(f"  newest handoff: {_rel(f)}  ({rel})")
    digest = handoff_action_items(_rel(f)) if f else None
    if f:
        print("\n  newest handoff, section 0 -- action items (the digest; read the full handoff only on demand):")
        print(digest or "  (no handoff section-0 found)")
    _print_scan("handoff-section-0", digest, path=_rel(f) if f else None)
    print("\n  next reads (file tool): PROJECT_INSTRUCTIONS in full (the invariants); the rest only as the task needs --")
    print("    docs/PROJECT_INSTRUCTIONS.md  (read in full)")
    if (ROOT / "docs" / "context" / "Context_Brief_current.md").exists():
        print("    docs/context/Context_Brief_current.md  (latest date-block)")
    if f:
        print(f"    {_rel(f)}  (section 0 shown above)")

    print(f"\n{BAR}\n# authority-file edits (origin/main, last {AUTHORITY_DAYS} days): the files a session "
          f"obeys; read what changed\n{BAR}")
    try:
        edits = authority_edits()
    except Exception as exc:  # noqa: BLE001 - orient reports, it never dies on a pointer
        edits = [f"  authority-file edits could not be listed ({type(exc).__name__}: {exc})"]
    print("\n".join(edits))
    _print_scan("authority-edits", "\n".join(edits))

    # the legacy running file + the per-job running shards, one merged render
    # (falls back to the legacy read if the module failed above)
    running_text = ""
    if shard_logs is not None:
        try:
            running_text = shard_logs.render_running(ROOT)
        except Exception:
            running_text = ""
    if not running_text:
        run_p = ROOT / "work" / "RUNNING.md"
        if run_p.exists():
            running_text = run_p.read_text(encoding="utf-8", errors="replace").rstrip()
    if running_text:
        print()
        print(BAR)
        print("# terminal jobs (the running file and its shards under work): launched, maybe uncommitted, else sandbox-invisible")
        print(BAR)
        print(running_text if full else compact_running(running_text))
        _print_scan("running", running_text)   # the scan reads every record, folded or not

    loops = _read("docs/Open_Loops.md")
    if loops:
        print()
        print(BAR)
        print("# open loops (docs/Open_Loops.md): rec -> action -> outcome; close or carry, never drop")
        print(BAR)
        print(loops.rstrip() if full else compact_loops(loops))
        _print_scan("open-loops", loops, rows=True, path="docs/Open_Loops.md")   # every row, folded history too

    # loop-mine cadence: read-only miner over inputs/*.csv (no
    # canonical read, no network -- three sub-second csv passes), surfaced as ADVISORY
    # DISPLAY ONLY. loop_mine stays PROPOSE-only / the autonomy boundary: a surfaced line is a finding
    # for the maintainer, NEVER an instruction to self-apply a skill/contract edit. Runs from ROOT
    # (loop_mine does `from wt import paths`) and is wrapped so it can never block orient.
    try:
        lm = started["loop_mine"].result()
        print()
        print(BAR)
        print("# loop-mine proposals (>=2x recurrences) -- ADVISORY DISPLAY ONLY, surfaced for the maintainer; never self-applied")
        print(BAR)
        print((lm.stdout or "").rstrip() if full else compact_loopmine(lm.stdout or ""))
        _print_scan("loop-mine", lm.stdout or "")   # the whole report, not only the rising lines
    except Exception as exc:
        print(f"  (loop-mine skipped: {type(exc).__name__})")

    # token meter: what the newest sessions spent, from their own
    # transcripts, so the floor-versus-accumulation split and the share an output filter could
    # reach are read off a number every session instead of a one-off keyboard run. Read-only,
    # sizes only (no result text leaves context_cost.py), time-boxed so it never blocks orient.
    try:
        tm = started["meter"].result()
        print()
        print(BAR)
        print("# token meter (newest sessions' transcripts) -- measurement, not a rule")
        print(BAR)
        print((tm.stdout or "").rstrip() or "  (no transcript found for this repository)")
    except Exception as exc:
        print(f"  (token meter skipped: {type(exc).__name__}; run "
              f"`tools/context_cost.py --recent 10 --orient` by hand)")

    hotcache()

    print(f"\n  ops_check rc={rc_ops} (0=clean or warn, 1=FAIL)   state rc={rc_state}")
    if rc_ops != 0:
        print("  >> ops_check returned FAIL - resolve before work.")
    if pool is not None:
        pool.shutdown()


if __name__ == "__main__":
    main()
