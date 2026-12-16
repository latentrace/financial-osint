#!/usr/bin/env python3
"""
ops_check.py: drift detection for the Latent Trace repo.
Run from the repo root: python3 ops_check.py
Green = good. Yellow = resolve before session end. Red = fix before work.
Stdlib only. Add a check every time doc or repo drift bites.

Adapted from a continuity starter: canonical-presence and root-hygiene checks added.
This script checks continuity plumbing only — graph-state checks live in
state.py and the verification-before-completion skill.
"""

import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).parent
TODAY = date.today()
failures, warnings = [], []

CANONICAL = ["nodes_v2.csv", "edges_v2.csv", "edges_v2_leaf.csv",
             "deals_v2.csv", "documents_v2.csv"]


def ok(msg):
    print(f"  OK    {msg}")


def warn(msg):
    warnings.append(msg)
    print(f"  WARN  {msg}")


def fail(msg):
    failures.append(msg)
    print(f"  FAIL  {msg}")


def section(title):
    print(f"\n-- {title} " + "-" * max(1, 50 - len(title)))


def newest_handoff(root=None):
    """(date, path) of the newest handoff record: a tracked day file or a stanza folder. The
    stanza shards are what jobs commit; a day file is not committed, and
    orient folds into the gitignored view."""
    folder = Path(root or ROOT) / "docs" / "session-handoffs"
    if not folder.is_dir():
        return None, None
    best = (None, None)
    cands = list(folder.glob("Session_Handoff_*.md"))
    if (folder / "stanzas").is_dir():
        cands += [p for p in (folder / "stanzas").iterdir() if p.is_dir()]
    for f in cands:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", f.name)
        if m:
            d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
            if best[0] is None or d > best[0]:
                best = (d, f)
    return best


def layout_case():
    """Which case of wt/paths.py this tree is in."""
    here = str(Path(__file__).parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from wt.paths import layout
    return layout(ROOT).case


def canon_dir():
    """The directory holding the five CSVs, by wt/paths.py's cases: data/ on a checkout, the demo graph on a
    fresh clone, an install's own. On this tree it is data/, as it always was."""
    here = str(Path(__file__).parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from wt.paths import layout
    return layout(ROOT).data


def check_canonical_presence():
    """Latent Trace: the five canonical CSVs live in data/; all
    code resolves them through wt.paths."""
    section("Canonical CSV presence")
    folder = canon_dir()
    try:
        label = folder.relative_to(ROOT).as_posix() + "/"
    except ValueError:
        label = str(folder)
    missing = [f for f in CANONICAL if not (folder / f).exists()]
    if missing:
        fail(f"Canonical file(s) missing from {label}: {', '.join(missing)}")
    else:
        ok(f"All five canonical CSVs in {label}")


def check_root_hygiene():
    """Latent Trace: backups, diffs, and extracts belong in archive/, not root.
    A flat root that collects them hides the files that belong there.
    Nothing is whitelisted: a test writes its by-products to tmp_path."""
    section("Root hygiene")
    strays = []
    for pattern in ("*.bak", "*.csv"):  # the package layout: NO CSVs in root, ever
        strays += [f.name for f in ROOT.glob(pattern)]
    if strays:
        warn(f"{len(strays)} stray artifact(s) in root; move to archive/ and "
             f"update MANIFEST: {', '.join(sorted(strays)[:6])}"
             + (" ..." if len(strays) > 6 else ""))
    else:
        ok("No stray .bak/.csv files in root")


def check_env_ignored():
    section(".env protection")
    gi = ROOT / ".gitignore"
    if not gi.exists():
        fail(".gitignore missing")
        return
    text = gi.read_text(encoding="utf-8")
    if re.search(r"^\.env\s*$", text, re.MULTILINE):
        ok(".env covered by .gitignore")
    else:
        fail(".env not covered by .gitignore")


def check_work_ignored():
    section("work/ protection")
    gi = ROOT / ".gitignore"
    if gi.exists() and re.search(r"^/?work/\s*$", gi.read_text(encoding="utf-8"), re.MULTILINE):
        ok("work/ covered by .gitignore")
    else:
        fail("work/ not covered by .gitignore")


def check_git_hygiene():
    """Untracked or uncommitted code under wt/ or tests/ slips a push silently --
    the FEC discovery driver + its test sat untracked for a day, and the two-lane division makes
    the repo authoritative, so a test that lives only on disk is invisible to CI and
    fresh clones. Terminal-only: the sandbox's Windows-written index makes `git status`
    fail (`unknown index entry format`), so this skips cleanly there rather than lying."""
    section("Git hygiene (untracked/uncommitted code)")
    import subprocess
    try:
        r = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=15)
    except Exception:
        ok("git not available -- skipped")
        return
    if r.returncode != 0:
        ok("git status unavailable in this environment -- terminal-side check only")
        return
    untracked, modified = [], []
    for line in r.stdout.splitlines():
        st, path = line[:2], line[3:].strip().strip('"')
        if "__pycache__" in path or path.endswith(".pyc"):
            continue
        if not (path.startswith("wt/") or path.startswith("tests/")):
            continue  # code + test fixtures (goldens) -- both slip a push silently
        (untracked if "?" in st else modified if "M" in st else []).append(path)
    parts = []
    if untracked:
        parts.append(f"{len(untracked)} untracked: " + ", ".join(untracked[:5])
                     + (" ..." if len(untracked) > 5 else ""))
    if modified:
        parts.append(f"{len(modified)} modified-uncommitted: " + ", ".join(modified[:5])
                     + (" ..." if len(modified) > 5 else ""))
    if parts:
        warn("code not committed -- " + "; ".join(parts)
             + " -- commit before push (code/tests only on disk are invisible to CI/clones)")
        # Always hand over the scoped command (never -A -- CRLF/LF churn across data/*.csv):
        print("        -> git add " + " ".join(untracked + modified)
              + ' ; git commit -m "<describe>"')
    else:
        ok("no untracked/uncommitted files under wt/ or tests/")


def check_uncommitted_canon():
    """Gated canonical work (data/*.csv) left uncommitted is the silent-loss class:
    a delta that sits uncommitted for days can be swept by a later cleanup.
    check_git_hygiene scans wt/ + tests/ only, so this check covers data/. A
    data/ mutation is high-cost to re-derive -- surface any pending gated write at every
    orient so it is committed (or deliberately stashed), never discarded by accident."""
    section("Uncommitted canonical (data/*.csv) -- silent-loss guard")
    import subprocess
    try:
        r = subprocess.run(["git", "status", "--porcelain", "--", "data/"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=15)
    except Exception:
        ok("git not available -- skipped")
        return
    if r.returncode != 0:
        ok("git status unavailable in this environment -- terminal-side check only")
        return
    hits = []
    for line in r.stdout.splitlines():
        st, path = line[:2], line[3:].strip().strip('"')
        if path.endswith(".csv") and not path.endswith(".bak"):
            hits.append((st.strip(), path))
    if not hits:
        ok("no uncommitted data/*.csv changes")
        return
    nums = {}
    try:
        d = subprocess.run(["git", "diff", "--numstat", "--", "data/"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=15)
        for line in d.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                nums[parts[2]] = (parts[0], parts[1])
    except Exception:
        pass
    desc = []
    for st, path in hits:
        n = nums.get(path)
        tag = f" (+{n[0]}/-{n[1]})" if n else ""
        desc.append(f"{path}{tag} [{st or '??'}]")
    warn("gated canonical work UNCOMMITTED -- " + "; ".join(desc)
         + " -- do NOT sweep; commit via the hydration gate (kickoff + .bak + expected-delta"
         + " + CHANGELOG) or stash deliberately."
         + " (Guard added after one job's delta nearly got swept 2026-06-30.)")


def check_recent_commit_scope():
    """Tripwire for the scope of a harness commit: if the harness
    auto-commit ever switches to `git add -A`, it sweeps the cross-lane working set into one
    commit. Flag a HEAD that mixes the Cowork lane (docs/structure/, tools/board/, root
    .pdf/.docx) with the code/canon lane (data/, wt/, tests/) -- a combination a single scoped
    job never produces. WARN only (post-hoc detection, never blocks); the real-time alert is the
    post-commit digest (wt.security.post_commit_digest). Terminal-only (sandbox git is off)."""
    section("Recent commit scope (cross-lane sweep tripwire)")
    import subprocess
    try:
        r = subprocess.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=15)
    except Exception:
        ok("git not available -- skipped")
        return
    if r.returncode != 0:
        ok("git status unavailable in this environment -- terminal-side check only")
        return
    files = [l.strip().replace("\\", "/") for l in r.stdout.splitlines() if l.strip()]
    cowork = [f for f in files if f.startswith(("docs/structure/", "tools/board/"))
              or ("/" not in f and f.lower().endswith((".pdf", ".docx")))]
    code = [f for f in files if f.startswith(("data/", "wt/", "tests/"))]
    if cowork and code:
        warn("HEAD mixes Cowork-lane and code/canon-lane files (%s + %s) -- possible "
             "git-add-all sweep; verify the commit scope "
             "(commit-scope residual)"
             % (cowork[:2], code[:2]))
    else:
        ok("HEAD commit scope within a single lane")


def stranded_canon_report(current, branch_counts):
    """Pure. `current` = the current branch/ref short-name ("HEAD" when detached).
    `branch_counts` = an iterable of (branch_ref, n) where n is the number of commits on
    branch_ref that touch a canonical CSV and are NOT reachable from HEAD. Returns
    (flagged, message): `flagged` is the (desc-by-count, then name) sorted list of
    (branch, n) with n>0 and branch != current; `message` is None when nothing is stranded,
    else the WARN text. Kept git-free so the flag/exclude/format logic is unit-tested; the
    git plumbing lives in check_stranded_canon()."""
    flagged = sorted(((b, n) for b, n in branch_counts if n > 0 and b != current),
                     key=lambda bn: (-bn[1], bn[0]))
    if not flagged:
        return [], None
    shown = "; ".join("%s (+%d canon commit%s)" % (b, n, "" if n == 1 else "s")
                      for b, n in flagged[:6])
    more = " ... +%d more" % (len(flagged) - 6) if len(flagged) > 6 else ""
    message = (
        "canonical (data/*.csv) commits live on %d branch(es) NOT merged into the working "
        "tree (HEAD): %s%s. Branch-stranded canon is invisible to the tree -- every other "
        "lane and a local session read HEAD, so they miss this graph state, and a re-apply on the stale "
        "base forks canon (the tree-must-be-on-main class, 2026-06-30). Reconcile before any "
        "canon write: merge the branch into the tree's branch, or confirm the strand is "
        "intended -- a branch live in a linked worktree, or an origin/* simply ahead of an "
        "un-pulled HEAD, is not a strand. `git fetch --prune` first for a current remote "
        "picture (drops ghost refs)."
        % (len(flagged), shown, more))
    return flagged, message


_ADDED_ID = re.compile(r"^\+([OPSDE]\d{1,6}),", re.M)


def added_ids_in_diff(diff_text):
    """Pure. The canonical row ids a `git diff base tip -- data/*.csv` ADDS (a '+' line whose
    first CSV field is an O/P/S/D/E id). Stamps and header lines contribute nothing."""
    return set(_ADDED_ID.findall(diff_text or ""))


def partition_landed_branches(branch_added, head_ids):
    """Pure. `branch_added` = {branch: (n_canon_commits, set_of_added_ids)} or, in the fuller
    form, {branch: (n, added_ids, removed_ids, identical_to_head)}; `head_ids` = every row id
    HEAD's canonical files carry. A branch has landed by content (the squash-merged remote-lane
    PR, or a merge-back, that the ancestry test cannot see) and is deletable when ANY of: its
    canon files are byte-identical to HEAD's; its canon commits netted no row add or remove
    against the merge-base (a change and its revert); or it minted at least one id and ALL of
    them are in HEAD; or it minted nothing and stamps_landed() proved every cell it stamped
    (and every row it deleted) is as HEAD has it -- the optional sixth field, True only when
    proven. Otherwise it stays stranded, including a mint HEAD later merged away. Returns (landed sorted as (branch, n, k), stranded as (branch, n) in
    input order) -- `stranded` feeds stranded_canon_report unchanged."""
    landed, stranded = [], []
    for b, rec in branch_added.items():
        n, ids = rec[0], set(rec[1] or ())
        removed = set(rec[2] or ()) if len(rec) > 2 else set()
        identical = bool(rec[3]) if len(rec) > 3 else False
        net_zero = bool(rec[4]) if len(rec) > 4 else False   # the merge-base..tip canon diff is EMPTY
        stamps_ok = rec[5] if len(rec) > 5 else None         # stamps_landed(): True only when proven
        new_ids = ids - removed          # a stamped row is -id/+id: not a mint
        if (identical or net_zero or (new_ids and new_ids <= set(head_ids))
                or (not new_ids and stamps_ok is True)):
            landed.append((b, n, len(new_ids)))
        else:
            stranded.append((b, n))      # incl. a diff whose rows carry no recognisable id
    return sorted(landed), stranded


_REMOVED_ID = re.compile(r"^-([OPSDE]\d{1,6}),", re.M)


def removed_ids_in_diff(diff_text):
    """Pure. The canonical row ids a diff REMOVES (a '-' line whose first field is an id).
    A stamped row shows as one removed and one added line of the same id."""
    return set(_REMOVED_ID.findall(diff_text or ""))


_DIFF_FILE = re.compile(r"^\+\+\+ b/data/(\S+)$")
_ID_FIELD = re.compile(r"^[OPSDE]\d{1,6}$")


def stamps_landed(diff_text, head_rows):
    """Pure. Proves a stamp-only branch landed, the case partition_landed_branches
    hands to this function. `diff_text` = `git diff merge-base tip -- data/*.csv`; `head_rows` =
    {file name: {id: row as a list of cells}} for HEAD. A stamp (a removed and an added line of
    one id) has landed when every cell it changed holds the stamped value in HEAD's row; cells
    HEAD changed later that the stamp never touched do not count. A deleted row (removed, not
    re-added) has landed when HEAD lacks it. Returns True when every stamp and deletion is
    proven, False when any is not (or a line will not parse), None when there is none to prove."""
    import csv
    removed, added, f = {}, {}, None
    for line in (diff_text or "").splitlines():
        m = _DIFF_FILE.match(line)
        if m:
            f = m.group(1)
            continue
        if f is None or line.startswith(("+++", "---")) or line[:1] not in ("+", "-"):
            continue
        try:
            row = next(csv.reader([line[1:]]))
        except (csv.Error, StopIteration):
            return False
        if not row or not _ID_FIELD.match(row[0]):
            continue
        (added if line[0] == "+" else removed).setdefault(f, {})[row[0]] = row
    proved = False
    for f, rows in removed.items():
        head = head_rows.get(f, {})
        for rid, old in rows.items():
            new = added.get(f, {}).get(rid)
            if new is None:                      # a deletion
                if rid in head:
                    return False
                proved = True
                continue
            if len(new) != len(old):
                return False
            have = head.get(rid)
            if have is None:
                return False
            for i, (a, b) in enumerate(zip(old, new)):
                if a != b and (i >= len(have) or have[i] != b):
                    return False
            proved = True
    return True if proved else None


def select_branch_refs(ref_lines, head_sha):
    """Pure. `ref_lines` = lines of `git for-each-ref --format='%(objectname) %(refname)'`
    over refs/heads + refs/remotes. Returns the (short_name, tip_sha) list to check for
    stranded canon, having: dropped the refs/remotes/*/HEAD symref (whose SHORT name is the
    bare remote token, e.g. "origin" -- an endswith('/HEAD') test on the short name misses it,
    so we filter on the FULL refname); dropped any ref at head_sha (the current branch + any
    twin sitting on HEAD); and de-duped refs pointing at the same commit (a pushed branch's
    local + origin/ twin). Kept git-free so the enumeration/skip/de-dupe logic is unit-tested."""
    out, seen = [], set()
    for line in ref_lines:
        line = line.strip()
        if not line or " " not in line:
            continue
        sha, full = line.split(" ", 1)
        if full.endswith("/HEAD"):            # refs/remotes/origin/HEAD symref
            continue
        if sha == head_sha or sha in seen:    # the current branch / a same-tip twin
            continue
        seen.add(sha)
        if full.startswith("refs/heads/"):
            short = full[len("refs/heads/"):]
        elif full.startswith("refs/remotes/"):
            short = full[len("refs/remotes/"):]
        else:
            short = full
        out.append((short, sha))
    return out


# --- the zero cache for the stranded-canon scan -----------------
# The scan ran one rev-list per distinct branch tip, 50 of orient's 62 seconds with 245 local
# branches. A tip that held no canon commit beyond a commit on origin/main holds none beyond any
# later HEAD that contains that commit, and a tip's sha never changes meaning, so that zero is
# kept. Only a zero is kept: a tip with a canon commit is counted against HEAD on every run.
STRANDED_ZERO_CACHE = "stranded_canon_zero.json"


def stranded_zero_cache_path(root=None):
    """Beside main_provenance.json, so every worktree reads one record and the suite's scratch
    root keeps a test from reading the keyboard's."""
    return main_provenance_state_path(root).with_name(STRANDED_ZERO_CACHE)


def known_zero_tips(saved, tips, is_ancestor):
    """Pure. ``saved`` maps a tip sha to the anchor commit it was counted against and found to add
    no canon commit. The zero still holds when that anchor is an ancestor of HEAD, which
    ``is_ancestor(anchor)`` answers, asked once per distinct anchor. Returns the tips to skip."""
    verdict, out = {}, set()
    for tip in tips:
        anchor = saved.get(tip)
        if not anchor:
            continue
        if anchor not in verdict:
            verdict[anchor] = bool(is_ancestor(anchor))
        if verdict[anchor]:
            out.add(tip)
    return out


def check_stranded_canon():
    """Canon committed on a branch the working tree is NOT on is the invisible-graph-state
    class: canon committed on another branch while the tree is on main
    leaves orient and every fresh session reading stale canon, and a re-apply
    on that stale base would fork canon. check_uncommitted_canon
    only sees UNcommitted data/*.csv; this sees canon COMMITTED on any branch not reachable
    from HEAD. Excludes the current branch / same-tip twins by SHA and no-ops on a detached
    HEAD (the class only applies on a named branch). WARN only, terminal-only (sandbox git is
    off). Cost is one rev-list per DISTINCT branch tip -- prune stale branches if orient slows."""
    section("Branch-stranded canonical (committed off-HEAD) -- invisible-graph guard")
    import subprocess

    def _git(args):
        return subprocess.run(["git"] + args, cwd=str(ROOT),
                              capture_output=True, text=True, timeout=20)
    try:
        cur = _git(["rev-parse", "--abbrev-ref", "HEAD"])
    except Exception:
        ok("git not available -- skipped")
        return
    if cur.returncode != 0:
        ok("git status unavailable in this environment -- terminal-side check only")
        return
    current = cur.stdout.strip()
    if current == "HEAD":   # detached HEAD -- the tree-must-be-on-main class does not apply
        ok("detached HEAD -- stranded-canon check skipped (applies on a named branch)")
        return
    try:
        head_sha = _git(["rev-parse", "HEAD"]).stdout.strip()
        refs = _git(["for-each-ref", "--format=%(objectname) %(refname)",
                     "refs/heads", "refs/remotes"])
    except Exception:
        ok("git not available -- skipped")
        return
    if refs.returncode != 0:
        ok("git branch enumeration unavailable -- skipped")
        return
    canon_paths = ["data/" + f for f in CANONICAL]
    branch_added = {}
    pairs = select_branch_refs(refs.stdout.splitlines(), head_sha)
    # the anchor is where HEAD leaves origin/main, a commit every later HEAD on main contains;
    # with no origin/main (a fresh clone's first run, a test repository) it is HEAD itself
    import json
    anchor = head_sha
    try:
        mb = _git(["merge-base", "HEAD", "refs/remotes/origin/main"])
        if mb.returncode == 0 and mb.stdout.strip():
            anchor = mb.stdout.strip()
    except Exception:
        anchor = head_sha
    cache_path, saved = stranded_zero_cache_path(), {}
    try:
        doc = json.loads(cache_path.read_text(encoding="utf-8"))
        if doc.get("paths") == canon_paths and isinstance(doc.get("zero"), dict):
            saved = doc["zero"]
    except Exception:  # noqa: BLE001 - no cache, or a bad one, costs a full scan and nothing else
        saved = {}

    def _is_ancestor(commit):
        try:
            return _git(["merge-base", "--is-ancestor", commit, "HEAD"]).returncode == 0
        except Exception:
            return False
    zero = known_zero_tips(saved, [sha for _short, sha in pairs], _is_ancestor)
    kept = {sha: saved[sha] for sha in zero}
    for short, sha in pairs:
        if sha in zero:
            continue
        try:
            rl = _git(["rev-list", "--count", anchor + ".." + sha, "--"] + canon_paths)
            if rl.returncode == 0 and rl.stdout.strip() == "0":
                kept[sha] = anchor
                continue
            if anchor != head_sha:
                rl = _git(["rev-list", "--count", "HEAD.." + sha, "--"] + canon_paths)
            n = int(rl.stdout.strip()) if rl.returncode == 0 and rl.stdout.strip() else 0
        except Exception:
            n = 0
        if not n:
            continue
        # content check: a squash-merged branch's canon commits are unreachable
        # from HEAD by ancestry while every row they minted is already in HEAD; classify those
        # as landed (deletable) instead of stranded, so the WARN names only the real strands.
        added, removed, identical, net_zero, text = set(), set(), False, False, ""
        try:
            same = subprocess.run(["git", "diff", "--quiet", "HEAD", sha, "--"] + canon_paths,
                                  cwd=str(ROOT), capture_output=True, timeout=60)
            identical = same.returncode == 0
            mb = _git(["merge-base", "HEAD", sha]).stdout.strip()
            if mb and not identical:
                d = subprocess.run(["git", "diff", mb, sha, "--"] + canon_paths, cwd=str(ROOT),
                                   capture_output=True, encoding="utf-8", errors="replace", timeout=60)
                text = d.stdout or ""
                net_zero = d.returncode == 0 and text.strip() == ""
                added = added_ids_in_diff(text)
                removed = removed_ids_in_diff(text)
        except Exception:
            added, removed, identical, net_zero, text = set(), set(), False, False, ""
        branch_added[short] = (n, added, removed, identical, net_zero, text)
    if kept != saved:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps({"paths": canon_paths, "zero": kept}, sort_keys=True),
                                  encoding="utf-8")
        except OSError:
            pass   # an unwritable cache costs the next run a full scan
    head_ids, head_rows = set(), {}
    if branch_added:
        import csv
        for f in CANONICAL:
            try:
                with open(canon_dir() / f, newline="", encoding="utf-8") as fh:
                    rd = csv.reader(fh)
                    next(rd, None)
                    head_rows[f] = {row[0]: row for row in rd if row}
                    head_ids.update(head_rows[f])
            except OSError:
                pass
    # a stamp-only branch is proven landed cell by cell, only where the cheaper
    # tests (identical, net zero, every mint in HEAD) leave it unproven
    for b, (n, added, removed, identical, net_zero, text) in list(branch_added.items()):
        proof = None
        if not (identical or net_zero) and not (added - removed):
            try:
                proof = stamps_landed(text, head_rows)
            except Exception:
                proof = None
        branch_added[b] = (n, added, removed, identical, net_zero, proof)
    landed, stranded = partition_landed_branches(branch_added, head_ids)
    _flagged, message = stranded_canon_report(current, stranded)
    if message:
        warn(message)
    else:
        ok("no canon stranded on an unmerged branch (HEAD sees all committed data/*.csv)")
    if landed:
        names = [b for b, _n, _k in landed]
        remote = [b.split("/", 1)[1] for b in names if b.startswith("origin/")]
        ok("%d branch(es) landed by content (every id their canon commits minted, or every cell "
           "they stamped, is in HEAD; a squash merge the ancestry check cannot see): %s -- deletable%s"
           % (len(landed), "; ".join("%s (+%d commits, %d ids)" % t for t in landed[:8]),
              (": git push origin --delete " + " ".join(remote)) if remote else ""))
    check_stranded_work(skip={b.split("/", 1)[1] if b.startswith("origin/") else b for b, _n in _flagged})


# --- Branch-stranded work ---------------
# A pull request can merge by squash while more commits keep landing on its branch, and the
# guard above covers data/*.csv only. A squash leaves no ancestry link, so the match is by
# content: a squash on main whose files and blobs equal the branch's own commits up to some point.
SQUASH_SUBJECT = re.compile(r"\(#(\d+)\)\s*$")
CODENAME = re.compile(r"^([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)\b")
STRANDED_WORK_DAYS = 21


# Files every job appends to and a landing merges: a branch's copy of them never reaches main byte
# for byte, so they say nothing about whether its work landed.
SHARED_BOOKKEEPING = re.compile(r"^(inputs/deltas_signature\.csv|inputs/cycle_log\.csv|docs/Open_Loops\.md|"
                                r"docs/context/Context_Brief_current\.md|CHANGELOG\.md|"
                                r"docs/session-handoffs/Session_Handoff_[^/]*\.md)$")


def landed_later(commit_subject, commit_ts, squashes):
    """Pure. A commit's job landed after it: a squash on main after the commit carries the same
    codename (the house subject's ``JOB-NAME:`` prefix) or a follow-on of it (``JOB-NAME-PDF``). A
    shared branch carries other jobs' commits that reach main through their own PRs."""
    m = CODENAME.match(commit_subject or "")
    if not m:
        return False
    job = m.group(1)
    for _s, subj, _f, ts in squashes:
        n = CODENAME.match(subj)
        rest = n.group(1)[len(job):] if n and n.group(1).startswith(job) else None
        if ts > commit_ts and rest is not None and (rest == "" or re.fullmatch(r"-[A-Z0-9]+", rest)):
            return True
    return False


def squash_segments(commits, squashes, same_content):
    """Pure. ``commits`` = [(sha, set of files)], the branch's own non-merge commits, oldest first;
    ``squashes`` = [(sha, subject, frozenset of files)] from main; ``same_content(squash, commit,
    files)`` says the commit's tree holds the squash's blobs for those files. From the start, and
    again after each match, the shortest run of commits whose files equal a squash's files and whose
    content equals it marks one merged PR. Returns ([(squash, subject, index of its last commit)],
    the index after the last match)."""
    start, matched, used = 0, [], set()
    while start < len(commits):
        acc, hit = set(), None
        for k in range(start, len(commits)):
            acc |= set(commits[k][1])
            for s_sha, subject, s_files in squashes:
                if s_sha not in used and s_files == acc and same_content(s_sha, commits[k][0], s_files):
                    hit = (s_sha, subject, k)
                    break
            if hit:
                break
        if not hit:
            break
        matched.append(hit)
        used.add(hit[0])
        start = hit[2] + 1
    return matched, start


def _parse_log(text):
    """``git log --format=%x01<fields> --name-only`` as [(fields, set of files)]."""
    out = []
    for chunk in text.split("\x01")[1:]:
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        if lines:
            out.append((lines[0], set(lines[1:])))
    return out


def stranded_work(repo, main_ref, since_days=STRANDED_WORK_DAYS):
    """[(branch, PR numbers merged from it, last squash subject, commits stranded)] for each claude/*
    branch, local or on origin (one per name, the newer tip), active in the last ``since_days``, that
    holds commits after a squash of its own PR on ``main_ref``. A commit after the squash is not
    stranded when a later squash of the same job carries it, or when the branch tip's version of
    every file it touched has been on main since the squash (the work landed, perhaps then changed).
    A branch never merged, or merged in full, is not this class. Two git calls for the whole set,
    then a few per candidate."""
    import subprocess
    import time

    def g(*args):
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=120)
        if r.returncode != 0:
            raise RuntimeError("git %s: %s" % (args[0], r.stderr.strip()[:200]))
        return r.stdout

    def chunks(files):
        files = sorted(files)
        return [files[i:i + 200] for i in range(0, len(files), 200)]  # bounded argument lists on Windows

    # one cat-file process answers every rev:path lookup (an ls-tree per lookup cost 20s at orient)
    cat = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch-check=%(objectname)"],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
    cache = {}

    def blobs(rev, files):
        for f in files:
            if (rev, f) not in cache:
                cat.stdin.write("%s:%s\n" % (rev, f))
                cat.stdin.flush()
                ans = cat.stdout.readline().strip()
                cache[(rev, f)] = None if ans.endswith(" missing") or not ans else ans
        return {f: cache[(rev, f)] for f in files}

    def same(a, b, files):
        return blobs(a, files) == blobs(b, files)

    try:
        return _stranded(g, chunks, blobs, same, main_ref, since_days)
    finally:
        cat.stdin.close()
        cat.wait(timeout=20)


def _stranded(g, chunks, blobs, same, main_ref, since_days):
    import time

    def on_main_since(ts, tip, files):
        want = {(f, b) for f, b in blobs(tip, files).items() if b}
        seen_on_main = {(f, b) for f, b in blobs(main_ref, files).items() if b}
        for part in chunks(files):
            for ln in g("log", main_ref, "--since=%d" % ts, "--format=", "--raw", "--no-abbrev",
                        "--no-renames", "--", *part).splitlines():
                if ln.startswith(":") and "\t" in ln:
                    meta, path = ln.split("\t", 1)
                    seen_on_main.add((path, meta.split()[3]))
        return want <= seen_on_main

    cutoff = time.time() - since_days * 86400
    tips = {}
    for line in g("for-each-ref", "--format=%(objectname) %(committerdate:unix) %(refname)",
                  "refs/heads/claude", "refs/remotes/origin/claude").splitlines():
        sha, ts, full = line.split(" ", 2)
        short = full[len("refs/heads/"):] if full.startswith("refs/heads/") else full[len("refs/remotes/origin/"):]
        if int(ts or 0) >= cutoff and int(ts) > tips.get(short, (None, -1))[1]:
            tips[short] = (sha, int(ts))
    if not tips:
        return []
    graph, order = {}, {}
    for fields, files in _parse_log(g("log", "--format=%x01%H\x02%P\x02%ct\x02%s", "--name-only",
                                      *sorted({s for s, _t in tips.values()}), "--not", main_ref)):
        c_sha, parents, c_ts, subject = fields.split("\x02", 3)
        graph[c_sha] = (parents.split(), files, int(c_ts), subject)
        order[c_sha] = len(order)  # git log order: newest first
    branches = []
    for short, (tip, _ts) in sorted(tips.items()):
        stack, mine = [tip], set()
        while stack:
            c = stack.pop()
            if c in graph and c not in mine:
                mine.add(c)
                stack.extend(graph[c][0])
        commits = [(c, graph[c][1], graph[c][2], graph[c][3]) for c in mine if len(graph[c][0]) < 2]
        commits.sort(key=lambda c: (c[2], -order[c[0]]))
        if commits:
            branches.append((short, tip, commits))
    if not branches:
        return []
    since = min(c[2] for _b, _s, cs in branches for c in cs) - 2 * 86400
    squashes = []
    for fields, files in _parse_log(g("log", main_ref, "--since=%d" % since, "--no-merges",
                                      "--format=%x01%H\x02%ct\x02%s", "--name-only")):
        s_sha, s_ts, subject = fields.split("\x02", 2)
        if SQUASH_SUBJECT.search(subject):
            squashes.append((s_sha, subject, frozenset(files), int(s_ts)))
    out = []
    for short, tip, commits in branches:
        matched, after = squash_segments([(c[0], c[1]) for c in commits],
                                         [(s, subj, f) for s, subj, f, _t in squashes], same)
        if not matched:
            continue
        left = [c for c in commits[after:] if not landed_later(c[3], c[2], squashes)]
        files = {f for c in left for f in c[1] if not SHARED_BOOKKEEPING.match(f)}
        if not left or not files:
            continue
        if on_main_since(commits[0][2] - 2 * 86400, tip, files):
            continue
        prs = ["#" + SQUASH_SUBJECT.search(subj).group(1) for _s, subj, _k in matched]
        out.append((short, prs, matched[-1][1], len(left)))
    return out


def check_stranded_work(skip=()):
    """A claude/* branch that holds commits after a squash merge of its own PR: work main never took.
    WARN only, terminal-side; no GitHub API. Runs inside the stranded-canon
    check, so the registry and its never-skip guard cover it; a branch that check already WARNs on
    (``skip``) is not named twice."""
    section("Branch-stranded work (commits after the branch's own squash merge)")
    import subprocess
    main_ref = None
    for ref in ("origin/main", "main"):
        try:
            r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "--quiet", ref],
                               capture_output=True, text=True, timeout=20)
        except Exception:
            ok("git not available -- skipped")
            return
        if r.returncode == 0:
            main_ref = ref
            break
    if not main_ref:
        ok("no main ref -- skipped")
        return
    try:
        found = [f for f in stranded_work(ROOT, main_ref) if f[0] not in set(skip)]
    except Exception as e:  # noqa: BLE001 - a git failure must not stop the other checks
        ok("stranded-work check unavailable here (%s) -- skipped" % str(e)[:120])
        return
    if not found:
        ok("no claude/* branch active in the last %d days holds commits after its PR's squash merge on %s"
           % (STRANDED_WORK_DAYS, main_ref))
    for branch, prs, subject, n in found:
        warn("%s: %d commit(s) after its PR's squash merge on %s (%s, last %r), and neither a later squash "
             "of the same job nor main's tree holds them. Open a PR for them from a branch off %s, or say "
             "in the handoff why they stay off main"
             % (branch, n, main_ref, " and ".join(prs), subject[:70], main_ref))


def _frontmatter_name(text):
    m = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
    return m.group(1).strip() if m else None


def not_installed_skills(repo_names, installed_names):
    """Pure: repo skill dir-names (skills/<name>/) with no counterpart in the installed store,
    sorted. This is the first-install gap sync_skills.py reports but cannot close itself -- the
    store keys each install on a server-issued skillId (manifest.json) that only the app mints.
    The app AUTO-registers a new repo skill (mints its skillId, enables it)
    on its own, usually within the session, so this gap is normally transient; sync_skills mirrors
    later edits. Extra installs that are not repo skills are never flagged (the store legitimately
    holds the vendor's + other user skills)."""
    return sorted(n for n in repo_names if n not in installed_names)


def check_skill_drift():
    """Repo skills/ are the drafts of record; the session loads the installed copies. The gap that
    matters is a NEW repo skill not yet registered in the store. It normally self-heals:
    the app AUTO-registers a new repo skill (mints its server-issued skillId, enables
    it) on its own, usually within the session it is created; sync_skills then mirrors later edits
    (and orient runs sync_skills FIRST). This surfaces the not-yet-registered gap as an
    informational line (NOT a counted WARN -- first-install self-heals, so a fresh mint is the
    normal case), so a name the auto-install did NOT pick up is visible, not buried in sync_skills'
    scrollback; only a name that persists across sessions is the real signal.
    Primary path: the real store both lanes share (%APPDATA%/.../skills-plugin), read via
    sync_skills' hardened, MAX_PATH-safe walk (one extra store walk per orient). Fallback: the
    Cowork sandbox mount. Cosmetic and defensive -- any error degrades to the fallback / a clean
    skip, never raises."""
    section("Skill drafts vs installed")
    repo = ROOT / "skills"
    repo_names = ({d.name for d in repo.iterdir() if (d / "SKILL.md").is_file()}
                  if repo.is_dir() else set())

    # Primary: the installed store both lanes actually share (visible terminal-side), read
    # through sync_skills so the hardened store-walk lives in exactly one place.
    base, _ss = None, None
    try:
        import importlib.util as _ilu
        sys.path.insert(0, str(ROOT))            # so sync_skills' `from wt import paths` resolves
        _spec = _ilu.spec_from_file_location("sync_skills", ROOT / "tools" / "sync_skills.py")
        _ss = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_ss)
        base = _ss._store_base()
    except Exception:
        base = None
    if base is not None:
        try:
            installed = set(_ss._installed_index(base))
        except Exception:
            installed = set()
        missing = not_installed_skills(repo_names, installed)
        if missing:
            # INFO, not a counted WARN: first-install self-heals (the app auto-registers a new repo
            # skill on its own, usually within the session), so a fresh mint sitting here is normal.
            # Only a name that persists across sessions means the auto-install did not take.
            ok("repo skill(s) not yet registered (normal right after a mint -- the app "
               "auto-registers within the session; sync_skills mirrors later edits): "
               + ", ".join(missing)
               + " -- only a name that persists across sessions needs Settings > Capabilities")
        else:
            ok(f"{len(repo_names)} repo skill(s): all registered in the store "
               "(app auto-registers new ones; sync_skills mirrors edits)")
        return

    # Fallback: the Cowork sandbox mount (older path; the shared store is not reachable here).
    import glob as _glob
    cache_roots = _glob.glob("/sessions/*/mnt/.claude/skills")
    if not cache_roots:
        ok("skill store not visible from here -- session-only check")
        return
    cache = Path(cache_roots[0])
    norm = lambda t: t.replace("\r\n", "\n").strip()
    installed_fm = {}
    for sk in cache.glob("*/SKILL.md"):
        n = _frontmatter_name(sk.read_text(encoding="utf-8", errors="replace"))
        if n and n.startswith("latentrace-"):
            installed_fm[n] = sk
    problems = []
    repo_fm_names = set()
    for sk in repo.glob("*/SKILL.md"):
        text = sk.read_text(encoding="utf-8", errors="replace")
        n = _frontmatter_name(text)
        repo_fm_names.add(n)
        if n not in installed_fm:
            problems.append(f"{n}: repo draft not installed")
        elif norm(text) != norm(installed_fm[n].read_text(encoding="utf-8", errors="replace")):
            problems.append(f"{n}: installed copy differs from repo draft")
    for n in set(installed_fm) - repo_fm_names:
        problems.append(f"{n}: installed but no repo draft of record")
    if problems:
        warn("; ".join(problems) + " -- re-package via skill-creator, re-install "
             "(cache may lag one session after a re-install)")
    else:
        ok(f"{len(repo_fm_names)} latentrace skill(s): repo drafts match installed")


def check_cycle_log():
    """The merged cycle view passes cycle_report's own fail-closed guard. A hand-appended row with
    an off-vocabulary stall class, or a run id written twice, stops the report from printing
    anything, and the suite cannot see it, because the tests read frozen
    rows only. The writer validates new rows; this catches the ones that went around it.
    Since an earlier job the view is the legacy log plus each job's shard,
    inputs/cycle_log/<job>.csv (tools/loops/shard_logs.py::read_cycle_rows); a shard row whose job
    is not its file's is named, since the shard is how parallel close-outs avoid each other."""
    import importlib.util
    section("Cycle log (cycle_report's guard over the merged view)")
    if not (ROOT / "inputs" / "cycle_log.csv").exists() and not (ROOT / "inputs" / "cycle_log").is_dir():
        ok("no cycle log")
        return
    loops = ROOT / "tools" / "loops"
    mods = {}
    for name in ("cycle_report", "shard_logs"):
        spec = importlib.util.spec_from_file_location(name, loops / (name + ".py"))
        mods[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mods[name])
    cr, sl = mods["cycle_report"], mods["shard_logs"]
    rep = {}
    rows = sl.read_cycle_rows(ROOT, report=rep)
    viol, dups = cr.validate_rows(rows), cr.duplicate_run_ids(rows)
    stray = []
    d = sl.cycle_shard_dir(ROOT)
    for p in (sorted(d.glob("*.csv")) if d.is_dir() else []):
        for r in sl._read_csv_rows(p):
            if sl.slug(r.get("job") or "?") != p.stem:
                stray.append("%s holds a row for %s" % (p.name, r.get("job") or "?"))
    if viol or dups or stray:
        warn("cycle_report will refuse the log and print nothing: %s%s%s -- fix the row (or add a real "
             "class to the vocabulary with its reason), never loosen the guard"
             % (viol[:6], (" duplicate run ids %s" % dups) if dups else "",
                (" shard mismatch %s" % stray[:4]) if stray else ""))
    else:
        ok("%d cycle row(s) pass the report's guard (%d shard(s); the view read %d repeated legacy "
           "record(s) once and qualified %d colliding id(s): %s)"
           % (len(rows), rep["shards"], rep["repeated_records_dropped"], len(rep["ids_qualified"]),
              ", ".join("%s->%s" % q for q in rep["ids_qualified"]) or "none"))


def kickoff_block(text):
    """Pure: a kickoff's completion block, from the first line that starts `## Completion` to the end,
    with the rest of that heading line kept (a heading can carry its CLOSED itself, `- RUN CLOSED <date>`).
    The heading matches by prefix, so `## Completion (<date>, ...)` reads as `## Completion block` does.
    Italic `*(...)*` template prompts are dropped; no heading gives an empty block."""
    after = re.split(r"^## Completion\b", text, maxsplit=1, flags=re.MULTILINE)
    return (re.sub(r"\*\(.*?\)\*", "", after[1], flags=re.DOTALL).strip()
            if len(after) == 2 else "")


def check_open_kickoffs():
    """A SIGNED kickoff is closed only by a CLOSED marker in its completion
    block (convention: 'RUN CLOSED YYYY-MM-DD' / '<scope> run CLOSED ...').
    The block starts at the first line-start heading whose text begins
    `## Completion` (a prefix match, `kickoff_block`), so `## Completion block`,
    `## Completion (date, JOB)` and `## Completion block (date) - RUN CLOSED`
    all read.
    INTERIM leg entries mean a multi-leg run is legitimately still open --
    reported as info, not WARN (signed +
    interim leg-completion entries != drift). A SIGNED kickoff with no
    CLOSED/INTERIM marker is an open run with no recorded progress (WARN);
    an UNSIGNED draft is fine unless it has gone stale."""
    section("Kickoff state")
    kdir = ROOT / "docs" / "kickoffs"
    docs = sorted(kdir.glob("*.md")) if kdir.exists() else []
    if not docs:
        ok("no kickoff docs yet")
        return
    issues, open_runs = [], []
    for k in docs:
        text = k.read_text(encoding="utf-8", errors="replace")
        signed = bool(re.search(r"^- Signed:\s*(?!____)\S+", text, re.MULTILINE))
        block = kickoff_block(text)
        closed = bool(re.search(r"\bCLOSED\b", block))
        interim = bool(re.search(r"\bINTERIM\b", block))
        m = re.search(r"(\d{4}-\d{2}-\d{2})", k.name)
        age = (TODAY - datetime.strptime(m.group(1), "%Y-%m-%d").date()).days if m else 0
        if signed and closed:
            continue
        if signed and interim:
            open_runs.append(f"{k.name}: open multi-leg run, interim leg(s) recorded")
        elif signed:
            issues.append(f"{k.name}: SIGNED, no CLOSED marker -- open run, "
                          "no progress recorded")
        elif age > 7:
            issues.append(f"{k.name}: unsigned draft, {age}d old -- stale; sign or archive")
    for note in open_runs:
        ok(note + " -- by design, not drift")
    if issues:
        warn("; ".join(issues))
    elif not open_runs:
        ok(f"{len(docs)} kickoff doc(s): all closed or fresh drafts")


def untracked_scratch(rel_paths, tracked):
    """Pure: the subset of work/ paths not in the committed set. Committed receipts
    under work/ (codex_wiring, staged diffs cited by stanzas) are records, not
    sweepable scratch; counting them against the disposable-scratch threshold would
    make every compliant fresh clone trip the WARN."""
    return [p for p in rel_paths if p not in tracked]


# The count walks every file under work/, 11 seconds at 24,000 files, and the answer moves slowly,
# so one count stands for a week.
WORK_SIZE_CACHE = "work_size.json"
WORK_SIZE_DAYS = 7


def work_size_reading(saved, root, today, days=WORK_SIZE_DAYS):
    """Pure. The saved count for this tree when it was taken within ``days`` of ``today``,
    as (files, mb, kept, date), else None. A count from the future is not trusted."""
    if not isinstance(saved, dict):   # a cache holding a list, a string or a number is no cache
        return None
    row = saved.get(str(root))
    if not isinstance(row, dict):
        return None
    try:
        taken = datetime.strptime(row["date"], "%Y-%m-%d").date()
        age = (today - taken).days
        if 0 <= age < days:
            return int(row["files"]), float(row["mb"]), int(row["kept"]), row["date"]
    except (KeyError, TypeError, ValueError):
        return None
    return None


def check_work_size():
    """work/ is disposable run-scratch (gitignored). Unbounded growth is the
    291-file-root story re-running inside a folder; the wrap-up ritual sweeps it.
    Committed receipts under work/ are excluded from the sweep count — they are
    records, not scratch (see untracked_scratch)."""
    import json
    section("work/ size")
    w = ROOT / "work"
    if not w.exists():
        ok("work/ absent")
        return
    cache_path, saved = main_provenance_state_path().with_name(WORK_SIZE_CACHE), {}
    try:
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no cache, or a bad one, costs one count
        saved = {}
    reading = work_size_reading(saved, ROOT, TODAY)
    if reading:
        n_scratch, mb, kept, taken = reading
        when = f"; counted {taken}, recounted every {WORK_SIZE_DAYS} days"
    else:
        files = [f for f in w.rglob("*") if f.is_file()]
        import subprocess
        try:
            r = subprocess.run(["git", "ls-files", "-z", "--", "work"], cwd=str(ROOT),
                               capture_output=True, timeout=15)
            tracked = {p for p in r.stdout.decode("utf-8", "replace").split("\0") if p}
        except Exception:
            tracked = set()   # fail-soft: count everything rather than exclude blindly
        rel = {f: f.relative_to(ROOT).as_posix() for f in files}
        scratch = set(untracked_scratch(list(rel.values()), tracked))
        sfiles = [f for f, p in rel.items() if p in scratch]
        mb = sum(f.stat().st_size for f in sfiles) / 1e6
        n_scratch, kept, when = len(sfiles), len(files) - len(sfiles), ""
        try:
            if not isinstance(saved, dict):
                saved = {}
            saved[str(ROOT)] = {"date": TODAY.isoformat(), "files": n_scratch, "mb": round(mb, 1),
                                "kept": kept}
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(saved, sort_keys=True), encoding="utf-8")
        except OSError:
            pass   # an unwritable cache costs the next run one count
    if n_scratch > 50 or mb > 200:
        warn(f"work/ holds {n_scratch} untracked scratch files / {mb:.0f}MB "
             f"({kept} committed receipts excluded{when}) — sweep per wrap-up ritual "
             "(archive keepers, move rest to work/trash/ for terminal deletion)")
    else:
        ok(f"work/ holds {n_scratch} untracked scratch files / {mb:.0f}MB "
           f"(+{kept} committed receipts{when})")


def check_handoff_currency():
    section("Session handoff currency")
    d, _ = newest_handoff()
    if d is None:
        if not (ROOT / "docs" / "session-handoffs").exists():
            ok("no session-handoffs folder in this tree -- skipped")
            return
        warn("No handoffs yet (first session?); one is written at every wrap-up")
        return
    age = (TODAY - d).days
    if age <= 1:
        ok(f"Newest handoff: {d}")
    else:
        warn(f"Newest handoff is {age} days old ({d}); note the gap explicitly")


def check_pending_staging():
    section("Pending staging area")
    p = ROOT / "docs" / "pending.md"
    if not p.exists():
        ok("no docs/pending.md in this tree -- skipped")
        return
    text = p.read_text(encoding="utf-8")
    m = re.search(
        r"## Decisions made this session.*?\n(.*?)(?=\n## |\Z)", text, re.DOTALL
    )
    if m and re.search(r"^\s*[-*]", m.group(1), re.MULTILINE):
        warn("pending.md staging area is not empty; file the decisions")  # D4: process=WARN
    else:
        ok("Staging area empty")


def open_loops_findings(text, max_row_chars=900):
    """the close-the-loop rule hygiene lint, pure.
    Flags, within the '## Open' table only: (a) rows whose Stage cell says the loop
    reached OUTCOME/done (they belong under '## Closed'); (b) rows longer than
    max_row_chars (the register's own convention is one line + a pointer).
    Detection of the reconcile-skip, never automation of the judgment."""
    m = re.search(r"^## Open\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not m:
        return []
    findings = []
    for line in m.group(1).splitlines():
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| Loop |"):
            continue
        cells = [c.strip() for c in line.split("|")]
        name = cells[1][:60] if len(cells) > 1 and cells[1] else "?"
        stage = cells[2] if len(cells) > 2 else ""
        if re.search(r"\bOUTCOME\b", stage) or re.fullmatch(r"done", stage.strip(), re.IGNORECASE):
            findings.append("reached-outcome row still under Open: %r" % name)
        if len(line) > max_row_chars:
            findings.append("row bloat (%d chars > %d; move detail to a pointer): %r"
                            % (len(line), max_row_chars, name))
    return findings


def check_open_loops():
    section("Open_Loops hygiene")
    p = ROOT / "docs" / "Open_Loops.md"
    if not p.exists():
        ok("No Open_Loops.md; skip")
        return
    findings = open_loops_findings(p.read_text(encoding="utf-8"))
    if findings:
        for f in findings[:6]:
            warn(f)
        if len(findings) > 6:
            warn("...and %d more" % (len(findings) - 6))
    else:
        ok("Open table clean (no done-rows, no row bloat)")


def next_adr_pointer(text):
    """The N of the `**Next ADR number:** N` line in the ADR file, or None when no line carries it. The
    line must open its own line, so prose that says "the next ADR number is 032" is not the pointer. Pure."""
    m = re.search(r"^[ \t]*\**Next ADR number[:* ]*0*(\d+)", text, re.IGNORECASE | re.MULTILINE)
    return int(m.group(1)) if m else None


def check_adr_number():
    """The pointer lives in the ADR file itself. A missing pointer is a WARN, never a canon-commit blocker."""
    section("ADR numbering")
    adr = ROOT / "docs" / "adr" / "Architecture_Decisions.md"
    if not adr.exists():
        ok("No ADR file yet; skip")
        return
    text = adr.read_text(encoding="utf-8")
    nums = [int(n) for n in re.findall(r"ADR-0*(\d+)", text)]
    if not nums:
        ok("ADR file present, none numbered yet")
        return
    highest = max(nums)
    pointer = next_adr_pointer(text)
    if pointer is None and "**ADRs in this extract:**" in text:
        ok(f"An extract of the decision record, highest ADR-{highest:03d}; the numbering is the record's own")
    elif pointer is None:
        warn("the Next ADR number pointer is missing from docs/adr/Architecture_Decisions.md; "
             f"add a `**Next ADR number:** {highest + 1}` line near the top")
    elif pointer != highest + 1:
        warn(  # D4: registry drift is a fix-at-orient item, never a canon-commit blocker
            f"Architecture_Decisions.md says next ADR = {pointer}, "
            f"but highest in file is ADR-{highest:03d}"
        )
    else:
        ok(f"Highest ADR-{highest:03d}; next = {highest + 1}")


def newest_past_date(date_strings, today):
    """Newest parseable date <= today. Future-dated strings (planned reviews,
    scheduled probations — e.g. the Jul-2 probation date that WARNed at every
    orient) are plans, not landed amendments — ignore them. Pure."""
    dates = []
    for s in date_strings:
        try:
            d = datetime.strptime(s, "%Y-%m-%d").date()
        except ValueError:
            continue
        if d <= today:
            dates.append(d)
    return max(dates, default=None)


def check_arch_doc_currency():
    """System_Architecture.md is the single-doc picture of the operating system.
    ADRs are the architecture-change events, so if an ADR (or amendment) lands
    with a date newer than the arch doc's 'Last reviewed' line, nudge to confirm
    the doc still reflects the lane/gate/decision model. WARN, not FAIL: not
    every ADR changes the picture, so the clear path is confirm + bump the
    'Last reviewed' date. Maintenance rule lives in COWORK end-of-session step 5."""
    section("System architecture doc currency")
    arch = ROOT / "docs" / "System_Architecture.md"
    adr = ROOT / "docs" / "adr" / "Architecture_Decisions.md"
    if not arch.exists():
        ok("no docs/System_Architecture.md in this tree -- skipped")
        return
    m = re.search(r"Last reviewed\s*(\d{4}-\d{2}-\d{2})", arch.read_text(encoding="utf-8"))
    if not m:
        warn("System_Architecture.md has no 'Last reviewed YYYY-MM-DD' line")
        return
    reviewed = datetime.strptime(m.group(1), "%Y-%m-%d").date()
    adr_dates = (re.findall(r"\d{4}-\d{2}-\d{2}", adr.read_text(encoding="utf-8"))
                 if adr.exists() else [])
    newest_adr = newest_past_date(adr_dates, TODAY)
    if newest_adr and reviewed < newest_adr:
        warn(f"System_Architecture.md last reviewed {reviewed}, but an ADR/amendment landed "
             f"{newest_adr} — confirm the doc still reflects the lane/gate/decision model, "
             "then bump its 'Last reviewed' line")
    else:
        ok(f"System architecture doc current (reviewed {reviewed})")


def enforcement_map_anchors(text):
    """Pure. Extract the machine-checkable anchors from the rule map's text, per the
    map's anchor contract: every backtick-quoted `path::symbol` token, plus every
    backtick-quoted bare repo path (must contain a '/', no glob/expansion chars — so
    `data/*.csv` and slash-less names like `ops_check.py` alone are ignored). Returns a
    sorted, de-duped list of (path, symbol_or_None) with separators normalized to '/'."""
    out = set()
    for tok in re.findall(r"`([^`\n]+)`", text):
        tok = tok.strip()
        m = re.fullmatch(r"([\w.\\/-]+)::([\w.]+)", tok)
        if m:
            out.add((m.group(1).replace("\\", "/"), m.group(2)))
        elif "/" in tok and re.fullmatch(r"[\w.\\/-]+", tok):
            out.add((tok.replace("\\", "/"), None))
    # key maps None -> "" so a path anchored BOTH bare and as path::symbol (legal
    # under the anchor contract; first hit: gate.py in rows 1 and 16) sorts instead
    # of raising str-vs-None.
    return sorted(out, key=lambda a: (a[0], a[1] or ""))


def anchor_failures(anchors, read_text):
    """Pure. `read_text(path)` -> file text, or None when the path does not exist.
    Returns the failure descriptions: a missing path, or a `::symbol` absent from its
    file (word-boundary search, so `check_x` never matches `check_xy`)."""
    fails = []
    for path, symbol in anchors:
        text = read_text(path)
        if text is None:
            fails.append(f"{path} (path missing)")
        elif symbol and not re.search(r"\b%s\b" % re.escape(symbol), text):
            fails.append(f"{path}::{symbol} (symbol not found)")
    return fails


def check_enforcement_map():
    """docs/Rule_Map.md, where a project keeps one, maps every hard rule to its enforcing code (rule ->
    anchors -> proving test -> prose homes).
    Its promise is that the anchors are TRUE, so this lint re-derives them every orient:
    a path that vanished or a symbol that was renamed means the map has drifted from the
    code — or the rule really lost its enforcer, which is the loud version of the same
    WARN. Content-based currency, complementing the date-based doc-currency checks."""
    p = ROOT / "docs" / "Rule_Map.md"
    if not p.exists():      # a project that keeps no rule map has nothing to lint
        return
    section("the hard rules anchors (rule-to-code)")
    anchors = enforcement_map_anchors(p.read_text(encoding="utf-8", errors="replace"))
    if not anchors:
        warn("docs/Rule_Map.md present but has no parseable anchors — the anchor "
             "contract (backtick path::symbol) may have been reformatted away")
        return

    def _read(rel):
        f = ROOT / rel.rstrip("/")
        try:
            if f.is_file():
                return f.read_text(encoding="utf-8", errors="replace")
            return "" if f.exists() else None   # a directory anchor: existence-only
        except Exception:
            return None

    fails = anchor_failures(anchors, _read)
    if fails:
        warn(f"{len(fails)}/{len(anchors)} enforcement-map anchor(s) no longer resolve — "
             "the map drifted from the code (fix the map row, or the rule lost its "
             "enforcer): " + "; ".join(fails[:6])
             + (f" ... +{len(fails) - 6} more" if len(fails) > 6 else ""))
    else:
        ok(f"{len(anchors)} enforcement-map anchor(s) resolve (paths exist, symbols present)")


def check_vocab(data_dir=None):
    """The vocabulary LINT leg: a live
    doc_type or relationship_canonical the vocabulary does not know is a WARN at orient. The gate
    refuses one at the commit boundary (check #7, the same function); deprecated labels are an OK
    line with their count, because a standing WARN on a listed debt trains the reader to skip it."""
    section("Vocabulary (doc_type, relationship_canonical)")
    try:
        from wt.security import gate as _gate
        frames = _gate.load(str(data_dir or canon_dir()))
        failures_, lines = _gate.vocab_check(frames)
    except FileNotFoundError as e:
        ok(f"canon not present here ({Path(str(e)).name}) -- skipped")
        return
    except Exception as e:  # noqa: BLE001 - a broken check is itself the finding
        warn(f"vocabulary check could not run: {type(e).__name__}: {e}")
        return
    for f in failures_:
        warn(f"live canon: {f}; add the row in inputs/vocab/ or correct the value through the gate")
    if not failures_:
        dep = [ln.split(" in use: ", 1)[1] for ln in lines if " in use: " in ln]
        ok("every live doc_type and relationship_canonical is a vocabulary label"
           + (f"; deprecated labels still in use: {'; '.join(dep)}" if dep else ""))
    try:
        sh = unknownlink_share(frames)
        pct = round(100 * sh["related_to"] / sh["unknownlink"]) if sh["unknownlink"] else 0
        ok(f"projector routes {sh['unknownlink']} of {sh['core']} core edges to UnknownLink; "
           f"RELATED_TO {sh['related_to']} ({pct}%) of those (wt.ftm_export.project.route)")
    except Exception as e:  # noqa: BLE001 - a broken count is itself the finding
        warn(f"UnknownLink route count could not run: {type(e).__name__}: {e}")


def unknownlink_share(frames):
    """{'core', 'unknownlink', 'related_to'}: of the core edges, how many the projector routes to FtM
    UnknownLink, and how many of those are RELATED_TO.
    The route is `wt.ftm_export.project.route`, an earlier job's function, which runs the projector's own
    branches; the endpoints take the schemas the projector gives them: `project_node` for a node, an
    Event hub for a deal, Document for a document, and Company for an Organization a LegalEntity owns."""
    from types import SimpleNamespace

    from wt.ftm_export import model_spec as ms
    from wt.ftm_export import project as pj

    core = frames["edges_v2.csv"].to_dict("records")
    leaf = frames["edges_v2_leaf.csv"].to_dict("records")
    deals = {str(i) for i in frames["deals_v2.csv"].get("id", [])}
    stub = SimpleNamespace(documents={})
    types, classes = {}, {}
    for n in frames["nodes_v2.csv"].to_dict("records"):
        try:
            _ent, ftm, _ids = pj.project_node(n, stub, [])
        except Exception:  # noqa: BLE001 - an untypable node keeps its canon schema
            ftm = None
        types[n.get("id", "")] = ftm or (n.get("schema") or "")
        classes[n.get("id", "")] = (n.get("classification") or "").strip()
    for sid in frames["documents_v2.csv"].get("id", []):
        types.setdefault(str(sid), "Document")
    # the projector's owned-Organization promotion (project_subgraph), over both edge files
    for rows, is_leaf in ((core, False), (leaf, True)):
        for e in rows:
            s, t, verb = e.get("source", ""), e.get("target", ""), e.get("relationship_canonical", "")
            if s in deals or t in deals:
                continue
            if verb in ms.OWNERSHIP_VERBS:
                owner, asset = s, t
            elif (is_leaf and verb in ms.LEAF_OWNERSHIP_VERBS) or verb in ms.OWNERSHIP_INVERT_VERBS:
                owner, asset = t, s
            else:
                continue
            if (types.get(asset) == "Organization" and types.get(owner) in ms.LEGALENTITY_SCHEMAS
                    and classes.get(asset, "") not in ms.UNOWNABLE_CLASSIFICATIONS):
                types[asset] = "Company"
    out = {"core": 0, "unknownlink": 0, "related_to": 0}
    routes = {}
    for e in core:
        s, t = e.get("source", ""), e.get("target", "")
        verb = (e.get("relationship_canonical") or "").strip()
        out["core"] += 1
        key = (verb, types.get(s, ""), types.get(t, ""), (e.get("role") or "").strip(),
               bool((e.get("post") or "").strip()), s in deals or t in deals)
        if key not in routes:
            try:
                routes[key] = pj.route(verb, key[1], key[2], role=key[3], has_post=key[4], deal_end=key[5])
            except Exception:  # noqa: BLE001 - an edge the projector cannot route is not UnknownLink
                routes[key] = None
        if routes[key] == "UnknownLink":
            out["unknownlink"] += 1
            if verb == "RELATED_TO":
                out["related_to"] += 1
    return out


def skill_eval_drift(skills, impact_rows):
    """Pure. `skills` is a list of
    (name, text sha) for every skill with an evals.json, the sha over SKILL.md and its references/
    (`tools/skill_evals.py::text_sha`); `impact_rows` is the ledger
    (inputs/skill_impact.csv). A skill whose current text no recorded run measured is a WARN:
    its evals pass or fail on words nobody has run them against. Rows recorded before text_sha
    count through `tools/skill_evals.py::is_measured`."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("skill_evals_ops", ROOT / "tools" / "skill_evals.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    out = []
    for name, sha in skills:
        measured = se.measured_shas(impact_rows, name)
        if not measured:
            out.append(f"{name}: has evals and no recorded eval run in inputs/skill_impact.csv; "
                       f"stage with `tools/skill_evals.py --skill {name} --stage <dir>`, run it at "
                       f"Tier 2, then `--replies <dir> --record --decision baseline`")
        elif not se.is_measured(sha, measured):
            out.append(f"{name}: its text ({sha}, SKILL.md with its references/) changed since its last recorded eval run; "
                       f"re-run its evals against the HEAD skill's replies (`--baseline`, with "
                       f"`--held-in` naming the scenario the edit claims to fix) and `--record`")
    return out


def check_skill_evals():
    """Row 40: a skill with evals is re-measured when its text changes, and the run is ledgered."""
    section("Skill evals (every skill with evals measured as it stands)")
    if not (ROOT / "tools" / "skill_evals.py").exists():
        ok("no tools/skill_evals.py in this tree -- skipped")
        return
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("skill_evals_chk", ROOT / "tools" / "skill_evals.py")
        se = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(se)
        skills = sorted((p.parent.parent.name,
                         se.text_sha((p.parent.parent / "SKILL.md").read_text(encoding="utf-8"),
                                     {r.name: r.read_text(encoding="utf-8")
                                      for r in sorted((p.parent.parent / "references").glob("*.md"))}))
                        for p in (ROOT / "skills").glob("*/evals/evals.json"))
        problems = skill_eval_drift(skills, se.read_impact())
    except Exception as e:  # noqa: BLE001 - a broken check is itself the finding
        warn(f"skill evals could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn(p)
    if not problems:
        ok(f"{len(skills)} skills with evals; each one's current text has a recorded run")


def deltas_vocab_findings(rows, vocab):
    """Pure. A deltas row whose lesson_type is off the closed vocabulary after the signature
    sidecar is applied: the miner counts it as a class of its own, so its lesson escapes the
    rate of the class it belongs to. Each finding
    names the job, the label, and the way out."""
    out = []
    for r in rows:
        lt = r.get("lesson_type") or ""
        if lt and lt not in vocab:
            out.append(f"{r.get('date', '')} {r.get('job', '')}: lesson_type {lt!r} is off the "
                       f"vocabulary; type it in inputs/deltas_signature.csv "
                       f"(tools/loops/shard_logs.py::append_signature) or write rows with "
                       f"tools/deltas_add.py, which refuses an off-vocabulary label")
    return out


def check_deltas_vocab():
    """Row 41: every deltas row, read through the sidecar, carries a vocabulary label."""
    section("Deltas vocabulary (every lesson typed, through the sidecar)")
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("shard_logs_vocab", ROOT / "tools" / "loops" / "shard_logs.py")
        sl = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sl)
        rows = sl.read_deltas_rows(ROOT)
        problems = deltas_vocab_findings(rows, set(sl._rw.LESSON_TYPE_VOCAB))
    except Exception as e:  # noqa: BLE001 - a broken check is itself the finding
        warn(f"deltas vocabulary could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn(p)
    if not problems:
        typed = sum(1 for r in rows if r.get("lesson_type_orig"))
        ok(f"{len(rows)} deltas rows on the vocabulary ({typed} typed by the sidecar)")


# Named-check registry. Names are the --skip vocabulary; keep them stable
# (tools/closeout.py --skip-check passes them through verbatim).
# --- git state + declared keys ------------------------------------------------

def git_state_findings(rebase_in_progress, lock_age_s, unstaged_paths,
                       stale_after_s=600):
    """Pure. A rebase in progress and a stale zero-byte index.lock are each a finding.
    Mid-rebase, `git rebase --abort` hard-resets the worktree and discards an
    unstaged edit, so unstaged files are named too."""
    out = []
    if rebase_in_progress:
        out.append("a rebase is IN PROGRESS (.git/rebase-merge or rebase-apply present): "
                   "finish it (--continue) or abort it before any other git work; "
                   "checkout/pull are refused mid-rebase")
        if unstaged_paths:
            shown = ", ".join(unstaged_paths[:3]) + (" ..." if len(unstaged_paths) > 3 else "")
            out.append("mid-rebase with %d unstaged modified file(s) (%s): `git rebase --abort` "
                       "hard-resets the worktree and DISCARDS them -- snapshot (git diff > file) "
                       "or stash them first" % (len(unstaged_paths), shown))
    if lock_age_s is not None and lock_age_s >= stale_after_s:
        out.append("stale .git/index.lock (%d min old): with no git process running it is a "
                   "leftover, and every guarded git write fails until it is removed -- the "
                   "harness cannot; the maintainer one-liner: Remove-Item .git\\index.lock"
                   % (lock_age_s // 60))
    return out


def check_git_state():
    section("Git state (mid-rebase / stale lock) -- the 2026-09-08 opener trap")
    import subprocess
    import time
    git = ROOT / ".git"
    if not git.is_dir():
        ok("no .git here -- skipped")
        return
    rebase = (git / "rebase-merge").exists() or (git / "rebase-apply").exists()
    lock = git / "index.lock"
    lock_age = (time.time() - lock.stat().st_mtime) if lock.exists() else None
    unstaged = []
    try:
        r = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=15)
        if r.returncode == 0:
            for line in r.stdout.splitlines():
                if len(line) > 1 and line[1] == "M":
                    unstaged.append(line[3:].strip().strip('"'))
    except Exception:
        pass
    findings = git_state_findings(rebase, lock_age, unstaged)
    if not findings:
        ok("no rebase in progress; no stale index.lock")
        return
    for f in findings:
        warn(f)


def live_table_key_names(text):
    """Pure. Backticked env-var names from the register's '## Live -- keyed APIs'
    table ONLY. The reserved/pending tables name keys that are allowed to be
    absent, so scanning them would nag; the Live table is a claim of presence."""
    m = re.search(r"^## Live[^\n]*keyed APIs[^\n]*\n(.*?)(?=^## |\Z)", text,
                  re.S | re.M)
    if not m:
        return []
    names = []
    for line in m.group(1).splitlines():
        if not line.startswith("|") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] == "Source":
            continue
        names += re.findall(r"`([A-Z][A-Z0-9_]+)`", cells[1])
    return sorted(set(names))


def template_sections(text):
    """Pure. env.tpl as {NAME: section}, the section being the text of the nearest
    `# [section]` line above it ('vault: lt-keyboard', 'config: .env', ...). Only
    `NAME=` lines with nothing after the '=' count: the template holds names, and a
    line carrying a value is not a declaration."""
    out, sec = {}, ""
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"^#\s*\[([^\]]+)\]", s)
        if m:
            sec = m.group(1).strip()
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=$", s)
        if m:
            out[m.group(1).upper()] = sec
    return out


def declared_key_status(declared, env_file_names, process_names, template):
    """Pure. -> (absent, vaulted, untemplated), names only, matched case-insensitively.
    Present: in .env or in this process's environment (`tools/lt.py run` injects there).
    Vaulted: in neither, but env.tpl files it under a vault section, so it is held in
    Bitwarden and simply not loaded in this process. Absent: in neither and not
    vaulted, the name-drift class. Untemplated: declared but missing from a
    non-empty template, so the template has drifted from the register."""
    from wt.graphdb._env import absent_names
    missing = absent_names(declared, list(env_file_names) + list(process_names))
    tmpl = {k.upper(): v for k, v in (template or {}).items()}
    vaulted = [n for n in missing if tmpl.get(n.upper(), "").startswith("vault")]
    absent = [n for n in missing if n not in vaulted]
    untemplated = [n for n in declared if n.upper() not in tmpl] if tmpl else []
    return absent, vaulted, untemplated


def check_declared_keys():
    """A credential held under one name while the register declares another reads
    as missing, and the mismatch is slow to find by hand.
    This asserts -- by exact NAME, never by value -- that every key the register's
    Live table declares is held somewhere: in the keyboard .env, in this process's
    environment, or in the Bitwarden vault, as
    env.tpl files it. The .env read goes through wt.graphdb._env (the single .env
    reader). Container: no .env, skipped."""
    section("Declared keys present (register Live table vs .env / env / vault, names only)")
    reg = ROOT / "docs" / "sources" / "Access_Register.md"
    if not reg.exists():
        ok("no Access Register -- skipped")
        return
    if not (ROOT / ".env").exists():
        ok("no .env here (container) -- keyboard-side check only")
        return
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from wt.graphdb._env import key_names
    except Exception:
        ok("wt.graphdb._env unavailable -- skipped")
        return
    import os
    declared = live_table_key_names(reg.read_text(encoding="utf-8"))
    tpl_path = ROOT / "env.tpl"
    template = template_sections(tpl_path.read_text(encoding="utf-8")) if tpl_path.exists() else {}
    absent, vaulted, untemplated = declared_key_status(declared, key_names(), list(os.environ),
                                                       template)
    if absent:
        warn("%d key(s) the register's Live table declares are ABSENT from .env and this "
             "process by that name (case-insensitive, as the OS treats env vars), and env.tpl "
             "files none of them in the vault: %s -- either the register names it wrong (the "
             "API_KEY vs API_TOKEN class) or the key never landed; fix the row or the file"
             % (len(absent), ", ".join(absent)))
    if untemplated:
        warn("%d Live-table name(s) missing from env.tpl: %s -- add each under the section "
             "where its value lives" % (len(untemplated), ", ".join(untemplated)))
    if vaulted:
        ok("%d key(s) held in the vault, not loaded in this process (keyed drivers run "
           "through py -3.13 tools/lt.py run): %s" % (len(vaulted), ", ".join(vaulted)))
    if not (absent or untemplated):
        ok("all %d Live-table keys held by name" % len(declared))


def catalogue_drift(rule_problems, stale, drivers, evidence_text):
    """Pure. The data catalogue's drift as one line per problem: a ranking-rule breach, a
    Markdown older than its CSV, and a `wt/sources/<driver>` package no row names in its
    evidence column (a built connector the catalogue does not rank is an orphaned build).
    Skills choose sources from the catalogue, so a driver missing from it is invisible to them."""
    problems = ["rule: " + p for p in rule_problems]
    if stale:
        problems.append("docs/sources/Data_Catalogue.md is stale; run python3 tools/data_catalogue.py")
    for d in sorted(drivers):
        if "wt/sources/%s" % d not in evidence_text:
            problems.append("wt/sources/%s has no catalogue row naming it in its evidence column" % d)
    return problems


def check_data_catalogue():
    section("Data catalogue (rules, render, driver coverage)")
    tool = ROOT / "tools" / "data_catalogue.py"
    if not tool.exists():
        warn("tools/data_catalogue.py missing")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("data_catalogue", tool)
    dc = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(dc)
        header, rows = dc.load()
        rule_problems = dc.validate(header, rows)
        stale = not rule_problems and (
            not dc.MD_PATH.exists()
            or dc.MD_PATH.read_text(encoding="utf-8") != dc.render(rows))
    except Exception as e:  # noqa: BLE001 - a broken tool is itself the finding
        warn(f"data catalogue could not be checked: {type(e).__name__}: {e}")
        return
    src = ROOT / "wt" / "sources"
    drivers = {p.name for p in src.iterdir()
               if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "__init__.py").exists()}
    evidence = "\n".join(r.get("evidence", "") for r in rows)
    problems = catalogue_drift(rule_problems, stale, drivers, evidence)
    for p in problems:
        warn(p)
    if not problems:
        ok(f"{len(rows)} sources ranked; Markdown current; every wt/sources driver has a row")


def check_lead_ledger():
    """the lead ledger validates (closed vocabularies; an
    agent may surface or suppress and nothing else) and orient sees the desk's posture."""
    section("Lead ledger (rules, posture)")
    try:
        from wt.leads import ledger as L
        header, rows = L.load()
        problems = L.validate(header, rows)
    except Exception as e:  # noqa: BLE001 - a broken ledger module is itself the finding
        warn(f"lead ledger could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn("rule: " + p)
    if not problems:
        ok(L.posture(rows))


def check_screens():
    """the screens registry validates (a baseline line, a closed
    contrast type and grain, one read-only SELECT on disk) and the run log is readable."""
    section("Screens (registry rules, runs logged)")
    try:
        from wt.screens import registry as R
        header, rows = R.load()
        problems = R.validate(header, rows)
        runs = R.load_runs()
    except Exception as e:  # noqa: BLE001
        warn(f"screens could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn("rule: " + p)
    if not problems:
        live = sum(1 for r in rows if r["status"] == "live")
        ok(f"{len(rows)} screen(s), {live} live, {len(runs)} run(s) logged")


def terms_ledger_drift(rule_problems, mismatches, stale_lines, uncovered_ids):
    """Pure. The terms ledger's drift as one line per problem:
    a rule breach, a snapshot whose hash no longer matches (the terms changed, so the court-access
    card needs review), a document unread for longer than the ledger's window, and a catalogue row
    that names a jurisdiction's card but has no ledger row."""
    problems = ["rule: " + p for p in rule_problems]
    problems += [f"terms changed or snapshot altered: {m}; review its court-access card" for m in mismatches]
    problems += [f"terms read is stale: {s}; re-read and ledger it" for s in stale_lines]
    problems += [f"{cid} names a court-access card but has no terms_ledger row" for cid in uncovered_ids]
    return problems


def check_terms_ledger():
    section("Terms ledger (rules, snapshot hashes, staleness, card coverage)")
    tool = ROOT / "tools" / "terms_ledger.py"
    if not tool.exists():
        ok("no tools/terms_ledger.py in this tree -- skipped")
        return
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("terms_ledger", tool)
        tl = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tl)
        header, rows = tl.load()
        rule_problems = tl.validate(header, rows)
        statuses = tl.hash_status(rows)
        mismatches = [f"{r['catalogue_id']} {r['url']}" for r, s in statuses if s == "mismatch"]
        absent = sum(1 for _r, s in statuses if s == "absent")
        dspec = importlib.util.spec_from_file_location("data_catalogue", ROOT / "tools" / "data_catalogue.py")
        dc = importlib.util.module_from_spec(dspec)
        dspec.loader.exec_module(dc)
        _h, catalogue = dc.load()
        problems = terms_ledger_drift(rule_problems, mismatches, tl.stale(rows),
                                      tl.uncovered(catalogue, rows))
    except Exception as e:  # noqa: BLE001 - a broken tool is itself the finding
        warn(f"terms ledger could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn(p)
    if not problems:
        ok(f"{len(rows)} terms reads ledgered; hashes match where held ({absent} snapshots not on this "
           f"machine); every carded catalogue row covered")


def check_paste_prompts():
    """a hand-written paste prompt that tells the
    executor to pull or check out main must first name the branch and clean-tree checks.
    WARN class."""
    section("Paste prompts (no pull or checkout before the branch and tree checks)")
    tool = ROOT / "tools" / "loops" / "paste_prompt.py"
    if not tool.exists():
        warn("tools/loops/paste_prompt.py missing")
        return
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("paste_prompt", tool)
        pp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pp)
        files = sorted(list((ROOT / "docs" / "claude-code").glob("*.md"))
                       + list((ROOT / "docs" / "plans").glob("*.md")))
        problems = []
        for f in files:
            for finding in pp.pull_without_branch_check(f.read_text(encoding="utf-8")):
                problems.append(f"{f.relative_to(ROOT).as_posix()} {finding}")
    except Exception as e:  # noqa: BLE001 - a broken tool is itself the finding
        warn(f"paste prompts could not be checked: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn(p)
    if not problems:
        ok(f"{len(files)} briefs and plans scanned; no prompt pulls before checking the branch and tree")


def instruction_audit_problems(findings, refused, limit=6):
    """Pure. `findings` and `refused` are what
    tools/instruction_audit.py::audit returns for the instruction surface: one line for the hidden
    characters (the first `limit` named, the rest counted) and one per refusal, since a surface
    entry the audit could not read is not a clean zero."""
    out = []
    if findings:
        shown = [f"{f['file']}:{f['line']}:{f['col']} {f['codepoint']} {f['name']} ({f['category']})"
                 for f in findings[:limit]]
        more = f" ... +{len(findings) - limit} more" if len(findings) > limit else ""
        out.append(f"{len(findings)} hidden character(s) in the instruction files, which change what a "
                   f"model reads and a reviewer cannot see: " + "; ".join(shown) + more)
    out += [f"instruction audit could not read: {r}" for r in refused]
    return out


def check_instruction_audit():
    """Row 59: the files an agent reads as instructions carry no hidden character. The knowledge-file
    lint runs here as its own section, the way check_stranded_work runs
    inside check_stranded_canon: both read what a session takes in, and the registry and the canaries
    that count it stay as they are, so `--skip instruction_audit` skips both."""
    _check_instruction_files()
    check_knowledge_files()


def _check_instruction_files():
    section("Instruction surface (hidden characters in CLAUDE.md, AGENTS.md, skills, hooks)")
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("instruction_audit_chk", ROOT / "tools" / "instruction_audit.py")
        ia = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ia)
        findings, coverage, refused = ia.audit(ROOT)
        problems = instruction_audit_problems(findings, refused)
    except Exception as e:  # noqa: BLE001 - a broken check is itself the finding
        warn(f"instruction audit could not run: {type(e).__name__}: {e}")
        return
    for p in problems:
        warn(p)
    if not problems:
        ok(f"{len(coverage['read'])} instruction files read ({sum(c for _p, c in coverage['read'])} characters); "
           f"no hidden characters")


# --- knowledge files: text addressed to an agent in the stanzas and the briefs' Findings ------------
# Bad Memory (arXiv 2607.14611) found a
# payload planted in a memory file ran in 9 of 10 probes and outlived the session that read it, because a
# model rarely edits memory it inherits. The committed stanzas and the briefs' Findings are what one
# session hands the next. This reads them through the injection scanner's
# default mode, its classes only: "Exact next actions" lines are imperatives to an agent by design, so an
# imperative in general is never a finding. orient.py::memory_scan_lines uses the same helpers for the
# blocks orient prints.
KNOWLEDGE_SCAN_CACHE = "knowledge_scan_cache.json"
_HEADING = re.compile(r"^(#{1,6})\s")
_FINDINGS_HEADING = re.compile(r"^(#{2,3})\s+(.*\bfindings\b.*)$", re.IGNORECASE)

# The HIGH hits on the tree at calibration, each line read: quotations of an attack or of
# the scanner's own patterns, our own commands and log lines, and legal prose the bare `act as` pattern
# catches. (path, line_hash of the stripped line, reason). An edit to the line changes its hash and the
# hit returns; an entry no hit matches any more is reported, to be pruned. The scanner is never loosened
# to pass a quotation.
KNOWLEDGE_SCAN_ALLOW = ()


def line_hash(line):
    """sha1 of the stripped line, 12 hex: the allow-list's key, the same wherever the line is printed."""
    import hashlib
    return hashlib.sha1(line.strip().encode("utf-8")).hexdigest()[:12]


def _injection_scanner():
    """(scan_text, fingerprint) from this tree's wt/security/injection_scan.py; the fingerprint is the
    sha1 of the scanner's bytes, so a pattern change voids the cache. Raises when it cannot load."""
    import hashlib
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from wt.security import injection_scan as inj
    return inj.scan_text, hashlib.sha1(Path(inj.__file__).read_bytes()).hexdigest()


def _default_patterns():
    """The scanner's default-mode pattern classes, as scan_text(raw=False) runs them."""
    from wt.security import injection_scan as inj
    return inj.PATTERNS + inj.AGENT_ADDRESSED_PATTERNS, inj._ascii


def located_hits(text, scan, start=1):
    """[(line, label, severity, snippet, line text)] for every match in `text`, numbered from `start`.
    `scan` (injection_scan.scan_text) reads the whole text once first, so a clean text costs one call.
    Each regex match of the scanner's default classes is placed on the line where it starts, however
    many lines it spans, so only that line's allow-list hash can pass it (hits kept by
    label would let a payload over three lines pass behind an allowed quotation of the same label). Hidden
    characters go line by line through `scan` itself. A label `scan` reports that no match explains is
    put on the first line, never dropped."""
    import bisect
    whole = scan(text) if text else []
    if not whole:
        return []
    lines = [ln.rstrip("\r") for ln in text.split("\n")]
    offsets = [0]
    for ln in text.split("\n")[:-1]:
        offsets.append(offsets[-1] + len(ln) + 1)
    patterns, ascii_snip = _default_patterns()
    out = []
    for rx, label, sev in patterns:
        for m in rx.finditer(text):
            body = m.group(0)
            at = m.start() + len(body) - len(body.lstrip())   # role-delimited starts at the "\n" before it
            i = bisect.bisect_right(offsets, at) - 1
            snip = ascii_snip(text[max(0, m.start() - 25): m.end() + 25])
            out.append((start + i, label, sev, snip, lines[i]))
    if any(label == "hidden/bidi-char" for label, _sev, _s in whole):
        for i, ln in enumerate(lines):
            out += [(start + i, label, sev, snip, ln) for label, sev, snip in scan(ln)
                    if label == "hidden/bidi-char"]
    placed = {h[1] for h in out}
    out += [(start, label, sev, snip, lines[0]) for label, sev, snip in whole if label not in placed]
    return sorted(out, key=lambda h: h[0])


def _locator_fingerprint():
    """sha1 of this module's locator and line hash, so a cache filled by an older locator is dropped."""
    import hashlib
    import inspect
    try:
        src = inspect.getsource(located_hits) + inspect.getsource(line_hash) + inspect.getsource(_default_patterns)
    except (OSError, TypeError):
        return "unknown"
    return hashlib.sha1(src.encode("utf-8")).hexdigest()


def findings_sections(text):
    """Pure. [(heading line, section text)] for each level-2 or level-3 heading naming findings ("##
    Findings", "## 9. Findings (append-only)", "### Findings (append-only -- work/x/FINDINGS.md)"), each
    running to the next heading of its level or higher; a findings heading nested in one is part of it."""
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        m = _FINDINGS_HEADING.match(lines[i])
        if not m:
            i += 1
            continue
        level, j = len(m.group(1)), i + 1
        while j < len(lines):
            h = _HEADING.match(lines[j])
            if h and len(h.group(1)) <= level:
                break
            j += 1
        out.append((i + 1, "\n".join(lines[i:j]).rstrip()))
        i = j
    return out


def knowledge_units(root):
    """[(rel path, first line, text)]: every stanza shard whole, and each Findings section of every brief
    in docs/claude-code/."""
    root = Path(root)
    units = []
    for p in sorted((root / "docs" / "session-handoffs" / "stanzas").rglob("*.md")):
        units.append((p.relative_to(root).as_posix(), 1, p.read_text(encoding="utf-8", errors="replace")))
    for p in sorted((root / "docs" / "claude-code").glob("*.md")):
        for start, sec in findings_sections(p.read_text(encoding="utf-8", errors="replace")):
            units.append((p.relative_to(root).as_posix(), start, sec))
    return units


def knowledge_hits(units, scan, cache=None):
    """[(path, line, label, severity, snippet, line hash)] over `units`. `cache` maps the sha1 of a unit's
    text to its hits by offset, so an unchanged file is not scanned again; it keeps only the units read
    this run. Returns (hits, units scanned fresh)."""
    import hashlib
    out, fresh, used = [], 0, {}
    for rel, start, text in units:
        key = hashlib.sha1(text.encode("utf-8")).hexdigest()
        rows = cache.get(key) if cache is not None else None
        if rows is None:
            fresh += 1
            rows = [[line - 1, label, sev, snip, line_hash(lt)]
                    for line, label, sev, snip, lt in located_hits(text, scan)]
        used[key] = rows
        out += [(rel, start + off, label, sev, snip, h) for off, label, sev, snip, h in rows]
    if cache is not None:
        cache.clear()
        cache.update(used)
    return out, fresh


def knowledge_report(hits, allow, read_paths=None):
    """Pure. (WARN lines, MED count, HIGH hits allow-listed, stale allow entries) for `hits`. An entry
    is stale only when its file was read (`read_paths`, all when None) and no hit matched it."""
    allowed = {(p, h) for p, h, _r in allow}
    warns, med, n_allowed, used = [], 0, 0, set()
    for path, line, label, sev, snip, h in hits:
        if sev != "HIGH":
            med += 1
        elif (path, h) in allowed:
            n_allowed += 1
            used.add((path, h))
        else:
            warns.append(f'{path}:{line}: {label} {sev} "{snip}"')
    stale = [f"allow-list entry {p} {h} matched no HIGH hit (the line was edited or no longer fires); "
             f"prune it" for p, h, _r in allow
             if (p, h) not in used and (read_paths is None or p in read_paths)]
    return warns, med, n_allowed, stale


def knowledge_cache_path():
    """Beside main_provenance.json: WT_GATE_FIRINGS_ROOT/work/ when set (the suite points it at
    scratch), else the MAIN checkout's work/, so a new job worktree does not pay the cold scan (about
    four seconds unloaded) on its first orient. Gitignored, and content-addressed, so a tree on another
    base can only cost a rescan of the files it differs in."""
    return main_provenance_state_path().with_name(KNOWLEDGE_SCAN_CACHE)


def check_knowledge_files(root=None, allow=KNOWLEDGE_SCAN_ALLOW):
    """Row 2: the stanzas and Findings a session inherits carry no text the
    injection scanner flags HIGH, beyond the quotations read and listed in KNOWLEDGE_SCAN_ALLOW."""
    import json
    section("Knowledge files (agent-addressed text in stanzas and findings)")
    try:
        scan, fingerprint = _injection_scanner()
    except Exception as e:  # noqa: BLE001 - a scanner that will not load is a finding, never a clean zero
        warn(f"knowledge-file scan did not run ({type(e).__name__}: {e})")
        return
    root = Path(root or ROOT)
    cache_path = knowledge_cache_path()
    cache, locator = {}, _locator_fingerprint()
    try:
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
        if saved.get("scanner") == fingerprint and saved.get("locator") == locator:
            cache = saved.get("units") or {}
    except Exception:  # noqa: BLE001 - no cache, or a bad one, costs a full scan and nothing else
        cache = {}
    units = knowledge_units(root)
    hits, fresh = knowledge_hits(units, scan, cache)
    try:  # write then replace, so an orient in another tree never reads a torn file
        import os
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_name(f"{cache_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"scanner": fingerprint, "locator": locator, "units": cache}),
                       encoding="utf-8")
        os.replace(tmp, cache_path)
    except OSError:
        pass
    warns, med, n_allowed, stale = knowledge_report(hits, allow, {rel for rel, _s, _t in units})
    for w in warns + stale:
        warn(w)
    stanzas = sum(1 for _r, start, _t in units if start == 1 and "/stanzas/" in _r)
    summary = (f"{stanzas} stanza shard(s) and {len(units) - stanzas} Findings section(s) read "
               f"({sum(len(t) for _r, _s, t in units)} characters, {fresh} scanned fresh); "
               f"{n_allowed} HIGH allow-listed (quotations read 2026-10-27, reasons in KNOWLEDGE_SCAN_ALLOW); "
               f"{med} MED counted, not listed")
    if warns or stale:
        print(f"        {summary}")
    else:
        ok(summary)


# --- main-push provenance: the keyboard stand-in for CI's main-push-provenance job -----------
# GitHub Actions does not run on the current plan, so the
# suite.yml job that redded a direct or forced push to main (detection leg)
# runs nowhere. This reads local git only: no GitHub API, no fetch, so it sees origin/main as of the
# last fetch. The start commit is the last first-parent commit on main without the house squash
# suffix (the maintainer's "Merge branch 'main'" of 2026-10-05 08:02 -0700); all 81 first-parent commits after
# it, #204 to #287, carry one. To accept a direct commit the maintainer made on purpose, move the start past it
# in a reviewed commit, which leaves the acceptance in history.
MAIN_PROVENANCE_START = "9b12fce812f65fb627979230a0601593f0a24dd7"
MAIN_PROVENANCE_STATE = "main_provenance.json"
_SQUASH_SUFFIX = re.compile(r"\(#\d+\)$")


def unsquashed_commits(log_lines):
    """Pure. `git log --first-parent --format=%H%x09%s` lines -> [(sha, subject)] of the commits
    whose subject lacks the house squash suffix `(#N)`."""
    out = []
    for line in log_lines:
        sha, _, subject = line.partition("\t")
        if sha.strip() and not _SQUASH_SUFFIX.search(subject.strip()):
            out.append((sha.strip(), subject.strip()))
    return out


def main_provenance_findings(start_is_ancestor, unsquashed, last_seen, head, last_seen_is_ancestor):
    """Pure. The WARN lines for origin/main's provenance. `start_is_ancestor` is None when the start
    commit is not in this clone (a shallow one); `last_seen` is None before the first run."""
    out = []
    if start_is_ancestor is False:
        out.append("origin/main %s no longer descends from the provenance start %s: main's history "
                   "was rewritten (main is PR-only by contract)"
                   % (head[:9], MAIN_PROVENANCE_START[:9]))
    if unsquashed:
        shown = "; ".join("%s %s" % (sha[:9], subject[:60]) for sha, subject in unsquashed[:3])
        out.append("%d first-parent commit(s) on origin/main since %s lack the house squash suffix "
                   "(#N), so they did not land as a squash-merged pull request: %s%s -- a direct push "
                   "breaks the PR-only contract; a rebase or merge-commit landing of a real "
                   "PR reads the same. If the maintainer accepts it, move ops_check.MAIN_PROVENANCE_START past it "
                   "in a reviewed commit"
                   % (len(unsquashed), MAIN_PROVENANCE_START[:9], shown,
                      " ..." if len(unsquashed) > 3 else ""))
    if last_seen and last_seen != head and not last_seen_is_ancestor:
        out.append("origin/main moved BACKWARDS: the head recorded at the last run, %s, is not an "
                   "ancestor of origin/main %s (a force-push to main, or a fetch of a rewound remote). "
                   "The record holds until the old head is back on main or the maintainer accepts the new one "
                   "by deleting work/%s in the main checkout"
                   % (last_seen[:9], head[:9], MAIN_PROVENANCE_STATE))
    return out


def main_provenance_state_path(root=None):
    """Where the last-seen head lives: WT_GATE_FIRINGS_ROOT/work/ when set (the suite points it at
    scratch), else the MAIN checkout's work/, so every worktree reads one record (the digest-log
    precedent, wt/security/post_commit_digest.py::log_path). Never a tracked or canonical file."""
    import os
    import subprocess
    named = os.environ.get("WT_GATE_FIRINGS_ROOT", "").strip()
    if named:
        return Path(named) / "work" / MAIN_PROVENANCE_STATE
    root = Path(root or ROOT)
    try:
        r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                           cwd=str(root), capture_output=True, text=True, timeout=15)
        common = Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except Exception:
        common = None
    base = common.parent if common is not None and common.name == ".git" else root
    return base / "work" / MAIN_PROVENANCE_STATE


def check_main_provenance():
    section("Main-push provenance (keyboard stand-in for the CI tripwire)")
    import json
    import subprocess

    def git(*args):
        try:
            r = subprocess.run(["git"] + list(args), cwd=str(ROOT), capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=30)
        except Exception:
            return None, ""
        return r.returncode, r.stdout

    rc, out = git("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}")
    if rc != 0 or not out.strip():
        ok("no origin/main ref here -- skipped")
        return
    head = out.strip()
    start_is_ancestor, unsquashed = None, []
    if git("cat-file", "-e", MAIN_PROVENANCE_START + "^{commit}")[0] == 0:
        start_is_ancestor = git("merge-base", "--is-ancestor", MAIN_PROVENANCE_START, head)[0] == 0
        if start_is_ancestor:
            rc, log = git("log", "--first-parent", "--format=%H%x09%s",
                          "%s..%s" % (MAIN_PROVENANCE_START, head))
            unsquashed = unsquashed_commits(log.splitlines()) if rc == 0 else []
    state = main_provenance_state_path()
    try:
        last_seen = json.loads(state.read_text(encoding="utf-8")).get("head") or None
    except Exception:  # noqa: BLE001 - no record yet, or an unreadable one: start a new record
        last_seen = None
    # rc 1 = not an ancestor; 128 = the recorded commit is unknown here (gone after a force-push)
    is_ancestor = (last_seen is not None
                   and git("merge-base", "--is-ancestor", last_seen, head)[0] == 0)
    findings = main_provenance_findings(start_is_ancestor, unsquashed, last_seen, head, is_ancestor)
    moved_back = bool(last_seen) and last_seen != head and not is_ancestor
    if not moved_back:
        try:
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(json.dumps({"head": head, "seen": datetime.now().isoformat(timespec="seconds")})
                             + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001 - an unwritable record must not stop the check
            pass
    for f in findings:
        warn(f)
    if findings:
        return
    where = ("start commit not in this clone, suffix leg skipped" if start_is_ancestor is None
             else "every first-parent commit since %s squash-merged" % MAIN_PROVENANCE_START[:9])
    ok("origin/main %s as of the last fetch: %s; %s" % (
        head[:9], where, "never moved backwards since the last run" if last_seen
        else "first run, head recorded"))


# A Projects cloud thread and a cloud
# session over several repositories read none of .claude/settings.json, so its deny rules, hooks and
# env are all absent there. The env sentinel comes from the same file, and the harness sets it in the
# process environment when the file loads, so its absence under Claude Code says the rest is absent.
SETTINGS_SENTINEL = "WT_ADR018_ENFORCE"
HEARTBEAT_MAX_AGE_S = 300
HEARTBEAT = Path("work") / ".guard_heartbeat"
READ_ONLY = ("so the deny rules, hooks and enforce flag of the hard rules "
             "are absent too (a Projects cloud thread, or a cloud session over several repositories). "
             "Work read-only: no canonical write, no Tier 3 read of fetched pages, no push but the "
             "session branch, and say so in the handback")


def settings_loaded_findings(environ, settings, heartbeat_age=None, heartbeat_staged=True):
    """Pure core of check_settings_loaded. Returns [(level, message)], level ok, na or fail.

    `environ` is the process environment, `settings` the parsed .claude/settings.json,
    `heartbeat_age` the seconds since the guard last touched work/.guard_heartbeat (None when absent)
    and `heartbeat_staged` whether the guard still lacks the heartbeat patch."""
    if environ.get("CLAUDECODE") != "1":
        return [("na", "not a Claude Code session (CLAUDECODE unset); nothing here loads the settings file")]
    if environ.get("PYTEST_CURRENT_TEST"):
        return [("na", "under pytest; the live check reads a session's environment, not a test run's")]
    env = settings.get("env") if isinstance(settings, dict) else None
    if not isinstance(env, dict) or SETTINGS_SENTINEL not in env:
        return [("fail", f".claude/settings.json has no env block carrying {SETTINGS_SENTINEL}, so this "
                         "check cannot tell whether the settings loaded; restore the key")]
    want, got = str(env[SETTINGS_SENTINEL]), environ.get(SETTINGS_SENTINEL)
    if got is None:
        return [("fail", f"the project settings did not load in this session: {SETTINGS_SENTINEL} is "
                         f"absent from the environment, {READ_ONLY}")]
    if got != want:
        return [("fail", f"{SETTINGS_SENTINEL} is {got!r} here and {want!r} in .claude/settings.json: "
                         f"something other than the project settings set it, {READ_ONLY}")]
    out = []
    if heartbeat_staged:
        out.append(("ok", f"project settings loaded ({SETTINGS_SENTINEL}={got}); the guard heartbeat "
                          "patch is staged, so this shows the settings loaded, not that the hooks ran"))
        return out
    out.append(("ok", f"project settings loaded ({SETTINGS_SENTINEL}={got})"))
    if heartbeat_age is None:
        out.append(("fail", "the PreToolUse guard left no heartbeat at work/.guard_heartbeat although "
                            f"its patch is applied: the hook did not run for this call, {READ_ONLY}"))
    elif heartbeat_age > HEARTBEAT_MAX_AGE_S:
        out.append(("fail", f"the PreToolUse guard last ran {int(heartbeat_age)} s ago (more than "
                            f"{HEARTBEAT_MAX_AGE_S}): the hook did not run for this call, {READ_ONLY}"))
    else:
        out.append(("ok", f"the PreToolUse guard ran {int(heartbeat_age)} s ago"))
    return out


def main_checkout(root):
    """The main worktree when `root` is a linked one (its .git is a file naming a gitdir whose
    commondir leads to <main>/.git), else None."""
    dotgit = Path(root) / ".git"
    if not dotgit.is_file():
        return None
    try:
        line = dotgit.read_text(encoding="utf-8").strip()
        if not line.startswith("gitdir:"):
            return None
        gitdir = Path(root) / line[len("gitdir:"):].strip()
        common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    except OSError:
        return None
    return common.parent if common.name == ".git" else None


def heartbeat_reading(checkouts, now):
    """(heartbeat_age, heartbeat_staged) for settings_loaded_findings over the checkouts whose guard
    may be the live one: the freshest heartbeat among those whose guard carries the patch, and staged
    only when none does. A session's hook runs the guard of the checkout it was started in, which
    touches that checkout's work/, so a linked worktree reads its main checkout's too."""
    ages, staged = [], True
    for checkout in checkouts:
        try:
            guard = (Path(checkout) / "tools" / "hooks" / "pretooluse_guard.py").read_text(encoding="utf-8")
        except OSError:
            continue
        if "guard_heartbeat" not in guard:
            continue
        staged = False
        beat = Path(checkout) / HEARTBEAT
        if beat.exists():
            ages.append(now - beat.stat().st_mtime)
    return (min(ages) if ages else None), staged


def check_settings_loaded():
    """the project settings, and once the heartbeat patch lands the
    PreToolUse guard, are live in this session, or the session is told to work read-only."""
    import json
    import os
    import time
    section("Project settings loaded")
    try:
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fail(f".claude/settings.json unreadable ({exc.__class__.__name__}): {READ_ONLY}")
        return
    main = main_checkout(ROOT)
    age, staged = heartbeat_reading([ROOT] + ([main] if main and main != ROOT else []), time.time())
    for level, msg in settings_loaded_findings(dict(os.environ), settings, age, staged):
        if level == "fail":
            fail(msg)
        else:
            ok(msg if level == "ok" else "n/a: " + msg)


CHECKS = [
    ("canonical_presence", check_canonical_presence),
    ("root_hygiene", check_root_hygiene),
    ("env_ignored", check_env_ignored),
    ("work_ignored", check_work_ignored),
    ("git_hygiene", check_git_hygiene),
    ("uncommitted_canon", check_uncommitted_canon),
    ("recent_commit_scope", check_recent_commit_scope),
    ("stranded_canon", check_stranded_canon),
    ("skill_drift", check_skill_drift),
    ("open_kickoffs", check_open_kickoffs),
    ("cycle_log", check_cycle_log),
    ("open_loops", check_open_loops),
    ("work_size", check_work_size),
    ("handoff_currency", check_handoff_currency),
    ("pending_staging", check_pending_staging),
    ("adr_number", check_adr_number),
    ("arch_doc_currency", check_arch_doc_currency),
    ("enforcement_map", check_enforcement_map),
    ("git_state", check_git_state),
    ("declared_keys", check_declared_keys),
    ("data_catalogue", check_data_catalogue),
    ("lead_ledger", check_lead_ledger),
    ("screens", check_screens),
    ("terms_ledger", check_terms_ledger),
    ("paste_prompts", check_paste_prompts),
    ("vocab", check_vocab),
    ("skill_evals", check_skill_evals),
    ("instruction_audit", check_instruction_audit),
    ("deltas_vocab", check_deltas_vocab),
    ("main_provenance", check_main_provenance),
    ("settings_loaded", check_settings_loaded),
]

# What an installed tool does not have: a checkout, with its .gitignore, its settings, its branches and the files its map
# and its audit name. These report on one and say so on an install.
CHECKOUT_ONLY = {"env_ignored", "work_ignored", "git_hygiene", "uncommitted_canon", "recent_commit_scope", "stranded_canon",
                 "enforcement_map", "instruction_audit", "git_state", "settings_loaded", "main_provenance"}

# Canon-safety guards are never individually skippable: their whole value is
# firing when nobody expects them. A FAIL in another check is skipped by its name,
# which leaves ALL of these running on a canon-writing commit. closeout's
# --no-checks remains the loud, last-resort, everything-dark override.
NEVER_SKIP = {"canonical_presence", "uncommitted_canon", "recent_commit_scope",
              "stranded_canon"}


def selected_checks(skip=()):
    """Registry minus the skipped names. SystemExit on unknown or guarded names."""
    skip = set(skip)
    known = {n for n, _ in CHECKS}
    unknown = skip - known
    if unknown:
        raise SystemExit(f"ops_check: unknown check name(s) {sorted(unknown)}; "
                         f"valid: {sorted(known)}")
    guarded = skip & NEVER_SKIP
    if guarded:
        raise SystemExit(f"ops_check: {sorted(guarded)} are canon-safety guards and "
                         "cannot be skipped individually")
    if not skip:
        return CHECKS
    return [(n, fn) for n, fn in CHECKS if n not in skip]


def run_checks(checks):
    """Run each (name, fn) in order and return [(name, warns, fails)]: how many WARN and FAIL lines
    that check added to the module's two lists. The checks print as they run; nothing here prints."""
    results = []
    for name, fn in checks:
        warns_before, fails_before = len(warnings), len(failures)
        fn()
        results.append((name, len(warnings) - warns_before, len(failures) - fails_before))
    return results


def record_firings(results):
    """Count the checks that fired, one row per check and level with its line count as the detail
    (job B11, tools/gate_firings.py). The counter never touches the report or the exit code: a failure
    to count is swallowed."""
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from tools import gate_firings
        for name, warns, fails in results:
            if warns:
                gate_firings.record("ops_check", name, "WARN", str(warns))
            if fails:
                gate_firings.record("ops_check", name, "FAIL", str(fails))
    except Exception:  # noqa: BLE001 - the counter must never stop the gate it counts
        pass


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Latent Trace session ops check.")
    ap.add_argument("--skip", action="append", default=[], metavar="CHECK",
                    help="skip ONE named check (repeatable). Doc-currency checks are the "
                         "intended targets; canon-safety guards refuse. Names: " +
                         ", ".join(n for n, _ in CHECKS))
    args = ap.parse_args(argv)
    print(f"ops_check {TODAY}")
    checks = selected_checks(args.skip)
    if layout_case() == "installed":
        skipped = [n for n, _ in checks if n in CHECKOUT_ONLY]
        checks = [(n, fn) for n, fn in checks if n not in CHECKOUT_ONLY]
        print(f"  an installed tool has no checkout; skipped: {', '.join(skipped)}")
    record_firings(run_checks(checks))
    if args.skip:
        print(f"\n  SKIPPED (by --skip flag): {', '.join(args.skip)}")
    print("\n" + "=" * 56)
    if failures:
        print(f"  {len(failures)} FAIL: fix before session work.")
        return 1
    if warnings:
        print(f"  {len(warnings)} WARN: resolve before session end.")
        return 0
    print("  All green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
