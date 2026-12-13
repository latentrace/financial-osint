"""The day's landing plan: which pushed `claude/*` branches can land together, and which land alone.

the two-lane rule (2026-10-04), decision D5 of the job brief. The merge stays the maintainer's;
the number of merges in a day comes down by stacking the day's
canon-free branches on one landing branch and opening one pull request for them.

    py -3.13 tools/landing.py --plan                  # read origin, print the plan (run `git fetch origin --prune` first)
    py -3.13 tools/landing.py --plan --date 2026-10-05 --base origin/main

It reads refs and prints; it merges nothing, pushes nothing and opens nothing. Each pushed branch
ahead of the base gets one class:

    landed   merging it into the base changes no file (a squash-merged branch, or an empty one)
    canon    it touches data/*.csv: it lands on its own pull request, through the canon gate
    review   it touches a file the maintainer reads before it lands (hooks, settings, the security tools and
             wt/security, CI, a SKILL.md or a skill's reference file, a lane adapter, the ADR register,
             the hard rules): its own pull request; the list is tools/pr_tier.py's tier-3 rows plus
             every SKILL.md and every skills/*/references/*.md
    stack    everything else: it goes on the day's landing branch
    conflict a stack branch that does not merge cleanly into the base; it is refreshed first

The plan also prints the open branches' catalogue claims: the same
`tools/data_catalogue.py --claim-check` read, over this window, before the merge commands. Every catalogue
branch appends to one CSV, so a file-overlap line would fire on all of them; the collision is in the ids,
an id two branches took for different sources. The block is advisory: it never changes the exit code, and
a failed read prints one "not checked" line.

A keyboard session then runs the plan it prints: a linked worktree for `claude/landing-<date>` off
the base, one `git merge --no-ff` per stack branch in the order printed, the suite on the merged
tree, the session's own push, one pull request. A branch that goes red on the merged tree comes
off the stack and lands alone. ASCII-only prints. Exit 0 with a plan (an empty one included);
2 when git cannot read the refs.
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


_PR_TIER = []


def _pr_tier():
    """tools/pr_tier.py, loaded by path once so the plan runs as a script or from a test."""
    if not _PR_TIER:
        import importlib.util
        spec = importlib.util.spec_from_file_location("pr_tier_landing", Path(__file__).resolve().parent / "pr_tier.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PR_TIER.append(mod)
    return _PR_TIER[0]


def _tier_table():
    return _pr_tier().landing_tables()


# One table with the review tier (tools/pr_tier.py::RULES): CANON is its canon rows; REVIEW, the paths that
# land on their own pull request because a person reads them first, is its tier-3 rows (the gate's own
# files, CI, the instructions every session loads, the decision record) plus every SKILL.md and the
# reference files a skill opens.
CANON, REVIEW = _tier_table()
CLASSES = ("landed", "canon", "review", "stack", "conflict")


def _match(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def classify(files, adds_nothing=False, merges_clean=True):
    """The class of one branch from the files it changes against the base."""
    if adds_nothing or not files:
        return "landed"
    if any(_match(f, CANON) for f in files):
        return "canon"
    if any(_match(f, REVIEW) for f in files):
        return "review"
    return "stack" if merges_clean else "conflict"


def git(*args, repo=ROOT):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, r.stdout.strip()


def landed_by_history(ref, base, files, repo=ROOT):
    """Whether every file the branch changed already stood on the base, at some commit since the two
    diverged, with exactly the branch's content. A squash merge leaves the branch's commits outside
    the base's ancestry, and once the base moves on a merge test reads the old branch as a conflict;
    its files are still in the base's history, blob for blob. A file both sides changed inside one
    squash differs and keeps the branch out of this class, which errs toward showing it."""
    rc, mb = git("merge-base", base, ref, repo=repo)
    if rc != 0 or not files:
        return False
    for f in files:
        rc, blob = git("rev-parse", "--verify", "--quiet", f"{ref}:{f}", repo=repo)
        want = blob if rc == 0 else None                    # None: the branch deleted the file
        _, commits = git("rev-list", f"{mb}..{base}", "--", f, repo=repo)
        seen = False
        for c in commits.splitlines():
            rc, got = git("rev-parse", "--verify", "--quiet", f"{c}:{f}", repo=repo)
            if (got if rc == 0 else None) == want:
                seen = True
                break
        if not seen:
            return False
    return True


HISTORY_FILE_CAP = 80       # past this many changed files the history check is skipped (it runs git per file)
_SCOPE = []
_CATALOGUE = []


def _data_catalogue():
    """tools/data_catalogue.py, loaded by path once, as the other tools above are."""
    if not _CATALOGUE:
        import importlib.util
        spec = importlib.util.spec_from_file_location("data_catalogue_landing", ROOT / "tools" / "data_catalogue.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CATALOGUE.append(mod)
    return _CATALOGUE[0]


def catalogue_lines(remote="origin", base="origin/main", repo=ROOT, since=None):
    """The plan's catalogue-claims block as lines: `tools/data_catalogue.py --claim-check` over the plan's remote,
    base and window. Git that cannot be read is one 'not checked' line and not an error, since a plan without the
    block is still a plan."""
    try:
        lines, _conflicts = _data_catalogue().claim_check(remote, base, repo, since)
    except RuntimeError as e:
        return ["not checked: %s" % e]
    return lines


def scope_verdict(ref, branch, base, repo=ROOT):
    """A stack branch's diff checked against its briefs (`tools/loops/scope_check.py --auto`): 'GREEN  ...', 'RED  ...: <paths>' or 'SKIP  ...', one line."""
    if not _SCOPE:
        import importlib.util
        spec = importlib.util.spec_from_file_location("scope_check_landing", ROOT / "tools" / "loops" / "scope_check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SCOPE.append(mod)
    try:
        _, lines = _SCOPE[0].auto(repo, base, ref, branch)
    except subprocess.CalledProcessError:
        return "ERROR  git could not read %s against %s" % (ref, base)
    head = lines[0][len("SCOPE: "):]
    bad = [ln.strip().split(": ", 1)[0] for ln in lines[1:]]
    return head + (": " + ", ".join(bad) if bad else "")


def branches(remote="origin", base="origin/main", repo=ROOT, since=None):
    """One dict per pushed claude/* branch ahead of the base: name, date, ahead, files, class. With
    `since` (YYYY-MM-DD), a branch last committed before that day is listed with its date and no
    class, unread: origin holds scores of old branches and each read costs several git calls."""
    rc, out = git("for-each-ref", f"refs/remotes/{remote}/claude", "--format=%(refname:short)|%(committerdate:short)",
                  repo=repo)
    if rc != 0:
        raise RuntimeError("git could not list refs/remotes/%s/claude" % remote)
    rc, base_tree = git("rev-parse", base + "^{tree}", repo=repo)
    if rc != 0:
        raise RuntimeError("git could not resolve %s" % base)
    found = []
    for line in filter(None, out.splitlines()):
        ref, day = line.split("|")
        rc, ahead = git("rev-list", "--count", f"{base}..{ref}", repo=repo)
        if rc != 0 or ahead == "0":
            continue
        if since and day < since:
            found.append({"branch": ref[len(remote) + 1:], "date": day, "ahead": int(ahead), "files": [], "class": ""})
            continue
        _, names = git("diff", "--name-only", f"{base}...{ref}", repo=repo)
        files = [f for f in names.splitlines() if f]
        rc, merged = git("merge-tree", "--write-tree", base, ref, repo=repo)
        clean = rc == 0
        adds_nothing = (clean and merged.splitlines()[0] == base_tree) or (
            len(files) <= HISTORY_FILE_CAP and landed_by_history(ref, base, files, repo))
        found.append({"branch": ref[len(remote) + 1:], "date": day, "ahead": int(ahead), "files": files,
                      "class": classify(files, adds_nothing, clean)})
        if found[-1]["class"] != "landed":
            # the review tier, read here because CI cannot run it on this plan
            try:
                r = _pr_tier().branch_result(repo, base, ref)
                found[-1]["tier"] = {"tier": r["tier"], "tag": r["tag"], "stops": r["stops"]}
            except RuntimeError:
                pass
        if found[-1]["class"] == "stack":
            found[-1]["scope"] = scope_verdict(ref, found[-1]["branch"], base, repo)
    return sorted(found, key=lambda b: (b["date"], b["branch"]))


def recent(found, date, days):
    """(kept, older): the branches last committed within `days` days of `date`, and the rest. Origin
    holds old branches whose pull requests were squash-merged and never deleted; against a base that
    has since moved they read as conflicts, so the plan covers the day's work and counts the rest."""
    cutoff = (datetime.date.fromisoformat(date) - datetime.timedelta(days=days)).isoformat()
    kept = [b for b in found if b["date"] >= cutoff]
    return kept, [b for b in found if b["date"] < cutoff]


def plan_lines(found, date, base="origin/main", catalogue=None):
    """The plan as printed lines: the table, the checks, then the commands for the stack. `catalogue` is
    catalogue_lines(); with none the plan prints no catalogue block."""
    out = ["landing plan for %s against %s: %d branch(es) ahead" % (date, base, len(found))]
    for b in found:
        out.append("  %-9s %s  %2d ahead  %3d file(s)  %s" % (b["class"], b["date"], b["ahead"], len(b["files"]),
                                                              b["branch"]))
    stack = [b for b in found if b["class"] == "stack"]
    alone = [b for b in found if b["class"] in ("canon", "review", "conflict")]
    out.append("stack: %d; land alone: %d; already landed: %d" % (
        len(stack), len(alone), sum(1 for b in found if b["class"] == "landed")))
    tiered = [b for b in found if b.get("tier")]
    if tiered:
        out.append("review tier per branch (tools/pr_tier.py; who reads it before it lands):")
        for b in tiered:
            t = b["tier"]
            stop = ("  STOP: " + "; ".join(t["stops"])) if t["stops"] else ""
            out.append("  tier %d %-14s %s%s" % (t["tier"], t["tag"], b["branch"], stop))
    if stack:
        out.append("scope_check per stack branch (tools/loops/scope_check.py --auto; a RED branch changed paths "
                   "its briefs do not allow):")
        for b in stack:
            word, _, rest = b.get("scope", "-  not checked").partition("  ")
            out.append("  scope %-6s %s  %s" % (word, b["branch"], rest))
    if catalogue:
        out.append("catalogue claims (tools/data_catalogue.py --claim-check; an id two branches took for different "
                   "sources collides when the second lands):")
        out += ["  " + ln for ln in catalogue]
    if stack:
        landing = "claude/landing-%s" % date
        out += ["to stack them (a keyboard session, from the main checkout; the merge stays the maintainer's):",
                "  git worktree add .claude/worktrees/landing-%s -b %s %s" % (date, landing, base)]
        out += ["  git -C .claude/worktrees/landing-%s merge --no-ff origin/%s" % (date, b["branch"]) for b in stack]
        out += ["  (the suite on the merged tree; a branch that goes red comes off the stack)",
                "  git push -u origin %s" % landing,
                "  gh pr create --repo latentrace/financial-osint --base main --head %s --title ... --body-file ..." % landing]
    for b in alone:
        why = {"canon": "canon, through its own gate", "review": "a file the maintainer reads first",
               "conflict": "refresh it against the base first"}[b["class"]]
        out.append("  alone: %s (%s)" % (b["branch"], why))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plan", action="store_true", help="print the plan (the only mode)")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--days", type=int, default=2, help="plan branches last committed within this many days (default 2)")
    a = ap.parse_args(argv)
    cutoff = (datetime.date.fromisoformat(a.date) - datetime.timedelta(days=a.days)).isoformat()
    try:
        found, older = recent(branches(a.remote, a.base, since=cutoff), a.date, a.days)
    except RuntimeError as e:
        print("landing: %s" % e)
        return 2
    catalogue = catalogue_lines(a.remote, a.base, since=cutoff)
    for line in plan_lines(found, a.date, a.base, catalogue):
        print(line.encode("ascii", "replace").decode("ascii"))
    if older:
        print("%d older branch(es) on %s are ahead of %s and left out (--days %d); most are squash-merged pull "
              "requests whose branches were never deleted" % (len(older), a.remote, a.base, a.days))
    return 0


if __name__ == "__main__":
    sys.exit(main())
