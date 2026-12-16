"""The review tier a change carries: who must read it before it lands.

    py -3.13 tools/pr_tier.py --base origin/main                       # this branch against main
    py -3.13 tools/pr_tier.py --base origin/main --author latentrace --summary summary.md
    py -3.13 tools/pr_tier.py --paths data/nodes_v2.csv docs/x.md      # paths only, no git
    py -3.13 tools/pr_tier.py --eval                                   # the past pull requests

Stage 1 of three: this deterministic tier, then a model pass that may only raise it,
then a person. One table, `RULES`, is the contract; `tools/landing.py` reads its canon and land-alone
rows from here, so the landing plan and the review tier cannot drift. A file takes the first row it
matches (rows run highest tier first; fnmatch's `*` also crosses `/`); a change takes its highest
file; a detector over the diff's added and removed lines can raise a tier, and nothing lowers one.

Tiers and who reviews: 0, none beyond the author once CI and the AI review are green; 1, one person
other than the one who directed the change; 2, the maintainer (canon, a partner deliverable, a dependency, a
weakened check, a new host), and the other person too when the maintainer directed it; 3, both people.

A STOP (a key-shaped literal, a merge-conflict marker, a duplicated cycle_log run id) is a defect to
fix before anyone reviews. Exit 0 with a tier, 1 when a STOP fired, 2 when git cannot read the refs.
No model, no network, stdlib only; prints are ASCII (Windows stdout is cp1252), and no matched key
is ever printed.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL_FIXTURE = ROOT / "tests" / "fixtures" / "pr_tier_eval" / "cases.csv"

# (tier, tag, patterns), highest tier first; within a tier the first matching row names the tag.
RULES = (
    # The export makes docs/oss/scaffold/.github/ the public toolkit's .github/, whose release job builds, signs and
    # attests the wheel, so it sits with the root's, in a row of its own.
    (3, "root-of-trust", ("docs/oss/scaffold/.github/*",)),
    # tools/gate_firings.py runs inside both blocking hooks on every refusal
    (3, "root-of-trust", (".claude/*", "tools/hooks/*", "tools/security/*", "wt/security/*", "tools/lt.ps1",
                          "tools/lt_vault.py", "tools/gate_firings.py", "docs/security/patches/*", ".github/*",
                          ".gitignore",
                          ".gitattributes", ".gitleaks.toml", ".gitleaksignore", "docs/security/hooks/*",
                          # the cloud setup runs at every container start, outside the guard (H3), and the tests
                          # that hold the pinned guard's source, launcher and closure
                          "tools/remote_setup/*", "tests/test_guard_sync.py", "tests/test_guard_launch.py",
                          "tests/test_guard_closure.py")),
    (3, "governance", ("CLAUDE.md", "AGENTS.md", "COWORK_INSTRUCTIONS.md", "docs/PROJECT_INSTRUCTIONS.md",
                       "docs/adr/*", "docs/Rule_Map.md")),
    (2, "canon", ("data/*.csv",)),
    # canon's backups (CODEOWNERS): the maintainer reads them, but the landing plan's CANON stays data/
    (2, "canon-backup", ("archive/backups/*",)),
    (2, "partner", ("docs/outreach/*", "*/deliverable/*")),
    # */pyproject.toml reaches the toolkit scaffold's, the manifest a public install reads
    (2, "dependency", ("requirements*.txt", "*/requirements*.txt", "package.json", "package-lock.json",
                       "pyproject.toml", "*/pyproject.toml", "*.lock")),
    (1, "instructions", ("skills/*",)),
    (1, "code", ("*.py", "*.ps1", "*.psm1", "*.sh", "*.bat", "*.cmd", "*.vbs", "*.js", "*.mjs", "*.ts",
                 "pytest.ini", "env.tpl")),
)

REVIEWERS = {
    0: "none beyond the author, once CI and the AI review are green",
    1: "one person other than the one who directed the change",
    2: "the maintainer, and the other person too when the maintainer directed it",
    3: "both people",
}

# Seeded with the account the maintainer's sessions push as (the org that
# holds the old name cannot author a pull request); a second author joins by the maintainer's edit, one tier at a time.
TRUSTED_AUTHORS = ("latentrace",)

# Strong key prefixes only, behind a boundary so a "risk-..." slug never reads as sk-. The sk- body takes hyphens
# and underscores (project-scoped keys, sk-proj-...), as tools/hooks/pretooluse_guard.py does.
KEY_RE = re.compile(r"(?:^|[^A-Za-z0-9_-])(?:sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}"
                    r"|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}"
                    r"|AIza[0-9A-Za-z_-]{35}|tvly-[A-Za-z0-9-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
# The opening and closing markers, and the bare separator of exactly seven '=' (partial cleanup can leave only
# that); a Markdown heading underline of another length is not a marker.
CONFLICT_RE = re.compile(r"^(?:<{7} |>{7} |={7}$)")
# A weakened check is code, not a mention: a decorator or statement at the start of a line, a deselect in
# runner arguments, and only in tests, CI and test-runner config (the brief and this module name the
# patterns without weakening anything; the first self-run flagged both).
WEAKENED_RE = re.compile(r"^\s*(?:@pytest\.mark\.(?:skip|xfail)\b|pytest\.skip\(|continue-on-error:\s*true)")
DESELECT_RE = re.compile(r"--deselect\b")         # runner arguments: CI and runner config only
CHECK_PATHS = ("tests/", ".github/")
CHECK_FILES = ("pytest.ini", "conftest.py", "setup.cfg", "tox.ini")
TEST_DEF_RE = re.compile(r"^\s*def (test_\w+)")
HOST_RE = re.compile(r"[\"'](?:https?)://([A-Za-z0-9.-]+)")
# Shell scripts write URLs bare (curl https://...), so there any URL outside a comment is an endpoint.
HOST_BARE_RE = re.compile(r"(?:https?)://([A-Za-z0-9.-]+)")
SHELL_EXT = (".sh", ".ps1", ".psm1", ".bat", ".cmd")
COMMENT_START = ("#", "REM ", "rem ", "::", "<#")
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


def file_tier(path):
    """(tier, tag) for one path: the first row it matches, else (0, 'record')."""
    for tier, tag, patterns in RULES:
        if any(fnmatch.fnmatch(path, p) for p in patterns):
            return tier, tag
    return 0, "record"


# The tags .github/workflows/auto_merge.yml holds for the maintainer's own merge.
# CLAUDE.md's standing authorization lands a claude/** pull request that writes no canon; canon, its backups and a
# dependency (surface-and-ask) wait for him, and so does a tier-3 path that can run with privilege or steers every
# session. So do the files that make the rule: the workflow imports this module from
# main, and an auto-merged edit to it would loosen the next run.
AUTO_MERGE_HELD = ("canon", "canon-backup", "root-of-trust", "governance", "dependency")
AUTO_MERGE_RULE_FILES = ("tools/pr_tier.py", "tests/test_pr_tier.py", "tests/test_suite_workflow_tripwire.py")
# Within the held
# tags, these land by machine: a staged patch runs only when the maintainer applies it on a local machine
# (a private test checks each applies), and the ADRs and the hard rules record decisions that the
# instruction files, the hooks and the tests carry out. RULES, the review tiers tools/landing.py reads, is unchanged.
AUTO_MERGE_RELEASED = ("docs/security/patches/*", "docs/adr/*", "docs/Rule_Map.md")
# A .github/* YAML file lands when every line it adds or removes is a comment or blank (comment_only_paths). Only
# YAML: the column-0 rule in _is_comment rests on YAML's grammar, and in a script, a Dockerfile or CODEOWNERS a
# column-0 '#' line can still be read (a heredoc line, a `# syntax=` directive), so every other .github path holds.
AUTO_MERGE_COMMENT_ONLY = tuple(prefix + p for prefix in ("", "docs/oss/scaffold/") for p in (
    ".github/workflows/*.yml", ".github/workflows/*.yaml", ".github/actions/*/action.yml",
    ".github/actions/*/action.yaml", ".github/dependabot.yml", ".github/dependabot.yaml"))


# GitHub Actions substitutes an expression wherever it sits in a workflow or action file, before any shell reads the
# line, so a '#' line inside a `run: |` block that carries one still runs: `# ${{ github.event.pull_request.title }}`
# puts the title into the script. Such a line is never a comment here.
ACTIONS_EXPRESSION = ("${{", "}}")


def _is_comment(text):
    """A blank line, or a '#' line that starts at column 0, is not a shebang ('#!' picks the interpreter) and carries
    no Actions expression (ACTIONS_EXPRESSION).

    Column 0 is the rule because the diff shows three lines of context and cannot show whether an indented '#' line
    sits inside a `run: |` block, a quoted shell string or a heredoc, where it is script text: inside an open
    double-quoted string `# $(cmd)` runs cmd. A workflow's `run:` and `script:`
    blocks are always nested under a step, so no line at column 0 is inside one, and YAML reads it as a comment.
    The maintainer chose this over holding every workflow edit and over a full-file parse."""
    if any(mark in text for mark in ACTIONS_EXPRESSION):
        return False
    if not text.strip():
        return True
    return text.startswith("#") and not text.startswith("#!")


def comment_only_paths(diff_text):
    """The paths whose every added and removed line is a comment or blank, and none of them sits after a line
    that ends in a backslash: there a comment or blank line ends a shell command early (or, removed, joins it back
    up), so it changes what runs. A path the diff does not show, and an unreadable header, are never in the set."""
    out = set()
    for path, hunks in diff_hunks(diff_text).items():
        if path == UNREADABLE:
            continue
        ok = True
        for hunk in hunks:
            prev = {"+": None, "-": None}                   # the line before, in the new file and in the old
            for kind, text in hunk:
                sides = ("+", "-") if kind == " " else (kind,)
                if kind != " " and (not _is_comment(text) or (prev[kind] or "").rstrip().endswith("\\")):
                    ok = False
                for side in sides:
                    prev[side] = text
        if ok:
            out.add(path)
    return out


def held_for_jkr(paths, diff_text=None):
    """The paths that keep a pull request out of the auto-merge, in the order given. A .github/* path is read
    against the diff, so without one it holds."""
    quiet = comment_only_paths(diff_text)

    def held(p):
        if p in AUTO_MERGE_RULE_FILES:
            return True
        if file_tier(p)[1] not in AUTO_MERGE_HELD or any(fnmatch.fnmatch(p, r) for r in AUTO_MERGE_RELEASED):
            return False
        return not (p in quiet and any(fnmatch.fnmatch(p, c) for c in AUTO_MERGE_COMMENT_ONLY))
    return [p for p in paths if held(p)]


def auto_merge_holds(paths, diff_text):
    """Each reason a pull request waits for the maintainer instead of the auto-merge: a held path, a STOP, or a detector that
    raises (a key-shaped literal, a weakened check, a new host). An empty list lands it. No matched value is shown."""
    raises, stops = detect(diff_text)
    return (["held path %s (%s)" % (p, "merge-rule" if p in AUTO_MERGE_RULE_FILES else file_tier(p)[1])
             for p in held_for_jkr(paths, diff_text)]
            + ["STOP: %s" % s for s in stops] + ["%s: %s" % (tag, why) for _, tag, why in raises])


def landing_tables():
    """(CANON, REVIEW) for tools/landing.py: the canon rows, and every tier-3 row plus each SKILL.md and the
    reference files it opens (`references/*.md`), which hold a skill's rules."""
    canon = tuple(p for _, tag, pats in RULES if tag == "canon" for p in pats)
    review = tuple(p for tier, _, pats in RULES if tier == 3 for p in pats) + ("skills/*/SKILL.md", "skills/*/references/*.md")
    return canon, review


UNREADABLE = "(a diff header that could not be read)"
_C_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}


def _unquote(text):
    """A C-quoted git path ("a/caf\\303\\251.py") as text, or None when the quoting does not close."""
    out, i = bytearray(), 1
    while i < len(text):
        c = text[i]
        if c == '"':
            return out.decode("utf-8", "replace") if i == len(text) - 1 else None
        if c != "\\":
            out += c.encode("utf-8")
            i += 1
        elif re.fullmatch(r"[0-7]{3}", text[i + 1:i + 4]):
            out.append(int(text[i + 1:i + 4], 8) & 0xFF)
            i += 4
        elif text[i + 1:i + 2] in _C_ESCAPES:
            out.append(_C_ESCAPES[text[i + 1]])
            i += 2
        else:
            return None
    return None


def _header_path(rest):
    """The path a ---/+++ line names, without its a/ or b/: '' for /dev/null, None when unreadable. git
    C-quotes a path holding a quote, a backslash or a control character whatever core.quotepath says, and
    ends an unquoted path that holds a space with a tab."""
    path = _unquote(rest) if rest.startswith('"') else rest.rstrip("\t")
    if path == "/dev/null":
        return ""
    return path[2:] if path and path[:2] in ("a/", "b/") else None


def diff_hunks(diff_text):
    """{path: [hunk, ...]} from a unified diff, each hunk a list of (kind, text) with kind ' ', '+' or '-'; header
    lines are not content. The path comes from the ---/+++ lines (the new name wins), never by splitting
    `diff --git a/X b/Y`, which a path holding ' b/' defeats. A hunk whose header could not be read files under
    UNREADABLE, so detect() stops on it."""
    out, cur, in_hunk = {}, None, False
    for line in (diff_text or "").splitlines():
        if line.startswith("diff --git "):
            cur, in_hunk = None, False
            continue
        if not in_hunk and line.startswith(("--- ", "+++ ")):
            path = _header_path(line[4:])
            if path is None:
                cur = UNREADABLE
            elif path and cur != UNREADABLE and (line.startswith("+++ ") or cur is None):
                cur = path
            continue
        if line.startswith("@@"):
            in_hunk = True
            cur = UNREADABLE if cur is None else cur
            out.setdefault(cur, []).append([])
        elif in_hunk and line[:1] in ("+", "-", " "):
            out[cur][-1].append((line[0], line[1:]))
    return out


def diff_lines(diff_text):
    """{path: (added, removed)} from a unified diff (diff_hunks without the context lines)."""
    return {path: ([t for h in hunks for k, t in h if k == "+"], [t for h in hunks for k, t in h if k == "-"])
            for path, hunks in diff_hunks(diff_text).items()}


def run_ids_duplicated(cycle_log_text):
    """The run ids that appear more than once in cycle_log.csv's first column."""
    seen, dup = set(), []
    for i, line in enumerate((cycle_log_text or "").splitlines()):
        rid = line.split(",", 1)[0].strip()
        if i == 0 or not rid:
            continue
        if rid in seen and rid not in dup:
            dup.append(rid)
        seen.add(rid)
    return dup


def detect(diff_text, cycle_log_text=None):
    """(raises, stops): raises as (tier, tag, reason); stops as reasons. Never a matched value."""
    raises, stops = [], []
    files = diff_lines(diff_text)
    if UNREADABLE in files:
        stops.append("a diff header could not be read, so its lines carry no path (they are still scanned)")
    for path, (added, removed) in sorted(files.items()):
        in_tests = path.startswith("tests/")
        # every path, tests/ included: a real key under tests/ is still a key; fixtures build fakes at runtime
        if any(KEY_RE.search(ln) for ln in added):
            stops.append("key-shaped literal added in %s (value not shown)" % path)
            raises.append((3, "secret", "a key-shaped literal in %s" % path))
        if any(CONFLICT_RE.match(ln) for ln in added):
            stops.append("merge-conflict marker added in %s" % path)
        holds_checks = path.startswith(CHECK_PATHS) or path.rsplit("/", 1)[-1] in CHECK_FILES
        runner = path.startswith(".github/") or path.rsplit("/", 1)[-1] in CHECK_FILES
        if holds_checks and any(WEAKENED_RE.search(ln) or (runner and DESELECT_RE.search(ln)) for ln in added):
            raises.append((2, "check-weakened", "a skip, xfail, deselect or continue-on-error added in %s" % path))
        gone = {m.group(1) for ln in removed for m in [TEST_DEF_RE.match(ln)] if m} - \
               {m.group(1) for ln in added for m in [TEST_DEF_RE.match(ln)] if m}
        if holds_checks and gone:
            raises.append((2, "check-weakened", "test(s) removed from %s: %s" % (path, ", ".join(sorted(gone)))))
        if not in_tests and file_tier(path)[1] == "code":
            host_re = HOST_BARE_RE if path.lower().endswith(SHELL_EXT) else HOST_RE
            old = {h.lower() for ln in removed for h in host_re.findall(ln)}
            new = sorted({h.lower() for ln in added if not ln.lstrip().startswith(COMMENT_START)
                          for h in host_re.findall(ln)} - old - LOCAL_HOSTS)
            if new:
                raises.append((2, "new-host", "new host(s) in %s: %s" % (path, ", ".join(new))))
    dup = run_ids_duplicated(cycle_log_text)
    if dup:
        stops.append("duplicated run id(s) in inputs/cycle_log.csv: %s" % ", ".join(dup))
    return raises, stops


def classify(paths, diff_text="", author=None, cycle_log_text=None):
    """The change's tier: its highest file, raised by the detectors and by an untrusted author."""
    files = [(p,) + file_tier(p) for p in paths]
    files.sort(key=lambda f: -f[1])                      # stable: highest first, then the given order
    tier, tag = (files[0][1], files[0][2]) if files else (0, "record")
    raises, stops = detect(diff_text, cycle_log_text if "inputs/cycle_log.csv" in paths else None)
    if author and author not in TRUSTED_AUTHORS:
        raises.append((1, "author", "author %s is not on the trusted list" % author))
    for r_tier, r_tag, _ in raises:
        if r_tier > tier:
            tier, tag = r_tier, r_tag
    return {"tier": tier, "tag": tag, "files": files, "raises": raises, "stops": stops,
            "reviewers": REVIEWERS[tier]}


def summary_lines(result):
    """The result as markdown lines: the tier and the count first, then any STOP, raises, and each file."""
    out = ["Review tier %d (%s): %d file(s); who reviews: %s" % (
        result["tier"], result["tag"], len(result["files"]), result["reviewers"])]
    if result["stops"]:
        out += ["STOP (fix before review): %s" % s for s in result["stops"]]
    else:
        out.append("No STOP: no key-shaped literal, conflict marker or duplicated run id.")
    out += ["Raised to %d (%s): %s" % r for r in result["raises"]]
    out += ["- `%s`: tier %d (%s)" % f for f in result["files"]]
    return out


def eval_rows(path=EVAL_FIXTURE):
    """Each past pull request in the eval fixture, classified, with whether its tier is inside its bounds."""
    rows = []
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            lo = int(row["expected_min"]) if row["expected_min"] else None
            hi = int(row["expected_max"]) if row["expected_max"] else None
            r = classify([p for p in row["paths"].split(";") if p])
            ok = (lo is None or r["tier"] >= lo) and (hi is None or r["tier"] <= hi)
            rows.append({"id": row["id"], "kind": row["kind"], "layer": row["layer"], "ref": row["ref"],
                         "tier": r["tier"], "tag": r["tag"], "expected_min": lo, "expected_max": hi, "ok": ok,
                         "source": row["source"]})
    return rows


def eval_report(rows):
    asserted = [r for r in rows if r["layer"] == "tier"]
    out = ["eval: %d case(s); tier-layer cases inside their bounds: %d of %d" % (
        len(rows), sum(r["ok"] for r in asserted), len(asserted))]
    for r in rows:
        bounds = "%s..%s" % ("" if r["expected_min"] is None else r["expected_min"],
                             "" if r["expected_max"] is None else r["expected_max"])
        word = ("OK" if r["ok"] else "MISS") if r["layer"] == "tier" else ("seen" if r["ok"] else "GAP")
        out.append("  %-4s %-5s tier %d (%s)  bounds %-5s layer %-11s %s" % (
            word, r["id"], r["tier"], r["tag"], bounds, r["layer"], r["ref"]))
    return out


def _git(repo, *args):
    # core.quotepath=false: a non-ASCII path prints as itself, not C-quoted
    r = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(repo), *args], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def branch_result(repo, base, head, author=None):
    """classify() for `head` against `base`, read from git objects; RuntimeError when git cannot diff the refs.
    The CLI and tools/landing.py both call it, so the tier the landing plan prints is the CI step's tier."""
    rng = "%s...%s" % (base, head)
    # -z: each name exactly as stored; a quote or backslash in a name is C-quoted even with quotepath off
    rc, names = _git(repo, "diff", "--name-only", "-z", rng)
    if rc != 0:
        raise RuntimeError("git could not diff %s" % rng)
    paths = [p for p in names.split("\0") if p]
    # --no-textconv/--no-ext-diff: a .gitattributes docx driver otherwise aborts the diff (rc 128); the
    # prefixes are pinned because diff_lines reads a/ and b/, whatever diff.noprefix or mnemonicPrefix say
    _, diff_text = _git(repo, "diff", "--no-textconv", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
                        "-U0", rng)
    log = None
    if "inputs/cycle_log.csv" in paths:
        _, log = _git(repo, "show", "%s:inputs/cycle_log.csv" % head)
    return classify(paths, diff_text, author, log)


def _print(lines):
    for ln in lines:
        print(ln.encode("ascii", "replace").decode("ascii"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--author", default=None, help="the pull request's author login (CI passes it)")
    ap.add_argument("--summary", default=None, help="append the result as markdown here ($GITHUB_STEP_SUMMARY)")
    ap.add_argument("--paths", nargs="+", default=None, help="classify these paths, no git")
    ap.add_argument("--eval", nargs="?", const=str(EVAL_FIXTURE), default=None, help="run the past-PR eval")
    a = ap.parse_args(argv)
    if a.eval:
        rows = eval_rows(a.eval)
        _print(eval_report(rows))
        return 0 if all(r["ok"] for r in rows if r["layer"] == "tier") else 1
    if a.paths:
        result = classify(a.paths, author=a.author)
    else:
        try:
            result = branch_result(a.repo, a.base, a.head, a.author)
        except RuntimeError as e:
            print("pr_tier: %s" % e)
            return 2
    lines = summary_lines(result)
    _print(lines)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as fh:
            fh.write("### Review tier (advisory)\n\n" + "\n".join(lines) + "\n")
    return 1 if result["stops"] else 0


if __name__ == "__main__":
    sys.exit(main())
