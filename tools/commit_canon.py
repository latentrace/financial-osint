#!/usr/bin/env python3
"""tools/commit_canon.py - the canon-commit wrapper (Part A hygiene + Part B gate).

ONE wrapper every agent-run commit routes through (Decision 1):
  - scoped enumerated `git add` (never -A/.);
  - NO AI-attribution trailer (the hard rules / the lane adapters' git rules; OVERRIDES any harness default);
  - clean-tree pre-flight for a canon commit (no unrelated staged churn rides it);
  - the Part-B canon BOUNDARY: a
    data/*.csv commit lands ONLY with (a) a valid human-keyed diff-bound token (single-use;
    replay-logged), (b) a VERIFIED Tier-A predicate (--auto alone is refused; the evidence
    rides the safe-apply receipt), or (c) a VALIDATED safe-apply receipt sha-binding the
    staged canon to a gate-GREEN, delta-asserted apply -- the D1 path, where the run's ONE
    human approval (signed kickoff / in-session go) covers apply AND commit, and detection
    is the independent post-commit digest. gate.py must be GREEN over LIVE canon at the
    boundary, and every attribute cell a staged data/nodes_v2.csv fills or changes names its
    source in the same change (wt.checkers.attr_source); a stale index.lock is
    preflighted (auto-clear only if provably stale); the
    commit is BY PATHSPEC (a bare whole-index snapshot cannot sweep another lane's staged
    work). A NON-canon commit (code, docs, work/) needs only the hygiene. A dry run, and every
    refusal after staging, unstages what the run staged, so no enumerated set is left in the shared
    index for another commit to sweep.

Self-contained: runnable from a bare `py -3.13 tools/commit_canon.py ...` with no PYTHONPATH
(it bootstraps sys.path). Decision logic lives in wt.security.* and is
unit-tested in tests/test_adr018_invariant.py. ASCII-only stdout (Windows cp1252).

    py -3.13 tools/commit_canon.py --message "msg" --add path1 path2 [--dry-run]
    py -3.13 tools/commit_canon.py --message "msg" --add data/nodes_v2.csv \
        --tier B --job-id JOB --expected-delta "nodes 0/3 changed" --token <HEXTOKEN>
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root on sys.path

from wt.security import approval, commit_guard, contract_digest, gate  # noqa
from wt.checkers import attr_source  # noqa  (an attribute value names its source)

ROOT = pathlib.Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "tools" / "loops"))  # the verdict ledger is a tools/loops sibling
sys.path.insert(0, str(ROOT / "tools"))            # git_unlock is a tools/ sibling
import verdict_log  # noqa  (the gate verdict ledger; record-only + fail-soft -- D1)
import git_unlock  # noqa  (stale index.lock preflight -- Velocity Rebalance D2)

# persistent single-use token log (the replay guard approval.verify_token supports): a token
# is bound to its diff and honored one time
TOKEN_USED_LOG = ROOT / "work" / "adr018_partb" / "token_used.log"


_BROAD_PATHSPECS = (".", "-A", "--all", ":/", "*")
NODES_PATH = "data/nodes_v2.csv"


def _add_argv(paths):
    """The staging argv for the ENUMERATED paths: a force-add, so a gitignored receipt
    or ID map under work/ rides the commit the run owns instead of failing the wrapper
    (a plain `git add --` refuses an ignored work/<run>/receipt_*.json, and the receipt
    belongs in the same commit as the canon it binds). The scoped-add
    guard already refused a broad argv upstream; this is the second lock: a broad or
    flag-like pathspec raises rather than widening the set. Pure."""
    for p in paths:
        if p in _BROAD_PATHSPECS or p.startswith("-"):
            raise ValueError("broad or flag-like pathspec %r refused (enumerate files)" % p)
    return ["add", "-f", "--"] + list(paths)


def _ascii(s):
    """`s` printable on a cp1252 stdout/stderr: non-ASCII as backslash escapes."""
    return s.encode("ascii", "backslashreplace").decode("ascii")


def _git(args, check=True):
    # git writes UTF-8 whatever the locale, so the stream is decoded as UTF-8 by name. The
    # cp1252 default (Windows) leaves five bytes undefined (0x81/0x8d/0x8f/0x90/0x9d, all
    # common in UTF-8 canon) and cannot decode them.
    r = subprocess.run(["git"] + args, cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        sys.stderr.write(_ascii("git %s failed: %s\n" % (" ".join(args), r.stderr.strip())))
        sys.exit(3)
    return r.stdout


def _staged_diff_hash():
    """sha256 over `git diff --staged` exactly as git wrote it: the diff the Tier-B token binds.
    Raw bytes, so no locale codec or newline translation sits between the diff and the hash.
    A locale decode can fail on bytes the code page leaves undefined, and a 'replace' decode
    would let two diffs that differ only in undecodable bytes share a hash, so neither is used.
    A token minter hashes the same raw bytes."""
    r = subprocess.run(["git", "diff", "--staged"], cwd=str(ROOT), capture_output=True)
    if r.returncode != 0:
        sys.stderr.write(_ascii("git diff --staged failed: %s\n"
                                % r.stderr.decode("utf-8", "replace").strip()))
        sys.exit(3)
    return approval.staged_diff_hash(r.stdout)


def _staged_paths():
    out = _git(["diff", "--staged", "--name-only"])
    return [p.strip().replace("\\", "/") for p in out.splitlines() if p.strip()]


def _is_canon(p):
    return p.startswith("data/") and p.endswith(".csv")


def _unstage_this_run(before):
    """Unstage every path this run staged that was not staged before it, and return them. The index
    is the shared surface on the keyboard tree: a dry run or a refusal that leaves the enumerated set
    staged would hand it to the next bare or broad commit, canon included. A path staged before the run stays staged, with the content
    this run's add gave it."""
    added = [p for p in _staged_paths() if p not in set(before)]
    if added:
        head = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=str(ROOT),
                              capture_output=True).returncode == 0
        _git((["reset", "-q", "--"] if head else ["rm", "--cached", "-q", "-r", "--"]) + added)
    return added


def _stop(message, before, code=2):
    """Print the refusal, give the index back as the run found it, and exit."""
    print(message)
    undone = _unstage_this_run(before)
    if undone:
        print("unstaged (this run had staged them): %s" % ", ".join(undone))
    sys.exit(code)


def _verdict_fields_for_commit(tier, auto, token_ok):
    """The (verifier, verdict) for a LANDED canon commit, mapped to the verdict_log
    controlled vocab ONLY (an off-vocab token makes append_row refuse). The commit
    reaches the recording site solely on commit_guard's ALLOW, so verdict is always
    'approved'. A Tier-B human-keyed token adds the the maintainer verifier; Tier-A's predicate is
    keyed on the expected-delta. We NEVER emit the off-vocab 'auto' / unproven 'state.py'
    token (that would trip the ledger's fail-closed guard). Pure."""
    verifier = "expected-delta;the maintainer" if token_ok else "expected-delta"
    return verifier, "approved"


def _record_canon_verdict(*, expected_delta, tier, auto, token_ok, run_id="",
                          evidence_ref="", reversal_ref="", commit_sha="", note="",
                          verdict_path=None):
    """Record-only: append ONE 'canon-write' verdict row AFTER a gated commit lands.
    Detection + audit, never a gate -- it records a decision already made; it
    cannot block, approve, or hold. FAIL-SOFT: a verdict-log error (off-vocab / IO) is
    swallowed with an ASCII WARN so it can never unwind the committed change or change the
    process exit code (mirrors wt.security.post_commit_digest). Trust model (the canon-write approval model
    Decision 4): this inline append is written on the agent's own path, so it is an audit record;
    the tamper-evident surface is the independent post-commit digest, not this row."""
    try:
        verifier, verdict = _verdict_fields_for_commit(tier, auto, token_ok)
        fields = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "gate_id": commit_sha,   # the commit IS the gate event -> a stable, unique row key
            "gate_type": "canon-write",
            "run_id": run_id,
            "claim": expected_delta,
            "evidence_ref": evidence_ref,
            "verifier": verifier,
            "verdict": verdict,
            "reversal_ref": reversal_ref or (("git revert %s" % commit_sha) if commit_sha else ""),
            "commit_sha": commit_sha,
            "note": note,
        }
        if verdict_path is not None:
            verdict_log.append_row(fields, path=verdict_path)
        else:
            verdict_log.append_row(fields)
    except Exception as e:  # fail-soft: a verdict-log error must never break a completed commit
        sys.stderr.write("[verdict_log] WARN: %s\n" % e.__class__.__name__)


def _preflight_index_lock():
    """D2: a stale .git/index.lock would stop the commit at exit 3 with a raw git error, so it
    is checked first. Provably-stale (0-byte, no git process, aged)
    -> auto-clear + note. Anything else -> refuse LOUDLY with the recovery recipe."""
    ax = git_unlock.assess()
    if ax.state == "absent":
        return
    if ax.state == "stale":
        git_unlock.clear_if_stale()
        print("[preflight] cleared a provably-stale .git/index.lock "
              "(0B, no git process, %ds old)" % ax.age)
        return
    print("REFUSED: .git/index.lock is LIVE (size=%dB age=%ds git-running=%s). "
          "Wait for the other git operation, or verify + clear: "
          "py -3.13 tools/git_unlock.py" % (ax.size, ax.age, ax.running))
    sys.exit(4)


def _load_used_tokens():
    if TOKEN_USED_LOG.exists():
        return set(TOKEN_USED_LOG.read_text(encoding="utf-8").split())
    return set()


def _persist_used_token(token):
    TOKEN_USED_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(TOKEN_USED_LOG, "a", encoding="utf-8") as f:
        f.write(token + "\n")


def _sha_of_worktree(repo_rel):
    """sha256 hex of the CURRENT working-tree bytes of repo_rel (receipt binding)."""
    return hashlib.sha256((ROOT / repo_rel).read_bytes()).hexdigest()


def _load_receipt(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        print("receipt unreadable: %s" % e.__class__.__name__)
        return None


def _is_canon_path(path):
    return path.startswith("data/") and path.endswith(".csv")


def unrelated_changes(porcelain, staged):
    """Pure. The `git status --porcelain` lines that make a canon commit unsafe to cut from this
    tree, as repo paths: (a) any canonical CSV outside the staged set carrying ANY status -- a
    second lane's canon write in flight, in the index or the worktree (the serial-writer rule);
    (b) any path outside the staged set that is STAGED in the index (x in MADRCU) -- a bare
    commit would sweep it, and a pre-staged file is the cross-lane signal. Untracked
    files (`??`) and worktree-only edits (x == ' ') outside the set are NOT unrelated churn: the
    wrapper commits by pathspec, which cannot carry them, so another lane's generated page or a
    scratch folder on a shared tree does not refuse a clean, receipt-valid canon commit. Renames
    report the destination."""
    bad = []
    for line in porcelain.splitlines():
        if not line.strip():
            continue
        x, path = line[0], line[3:].strip().replace("\\", "/")
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path in staged:
            continue
        if _is_canon_path(path) or x in "MADRCU":
            bad.append(path)
    return bad


def _working_tree_clean_except(staged):
    """True iff nothing outside the staged set would make the canon commit unsafe: see
    unrelated_changes() for the rule (canon files outside the set, or index-staged paths
    outside the set, refuse; untracked and worktree-only edits elsewhere do not)."""
    return not unrelated_changes(_git(["status", "--porcelain"]), staged)


def main():
    ap = argparse.ArgumentParser(description="the canon-write approval model canon-commit wrapper")
    ap.add_argument("--message", required=True)
    ap.add_argument("--add", nargs="+", required=True, help="enumerated paths (never -A/.)")
    ap.add_argument("--tier", default="", help="A or B for a canon commit")
    ap.add_argument("--auto", action="store_true", help="Tier-A predicate satisfied (report-after)")
    ap.add_argument("--job-id", default="")
    ap.add_argument("--expected-delta", default="")
    ap.add_argument("--token", default="", help="human-keyed diff-bound token (Tier B, armed)")
    ap.add_argument("--receipt", default="",
                    help="safe-apply job-receipt JSON (D1: the run's one approval covers the "
                         "commit when the receipt sha-binds the staged canon to the gated apply)")
    ap.add_argument("--kickoff", default="",
                    help="the run's signed kickoff doc (PHOENIX Stint B, P2): the "
                         "Contract-Digest over its expected-delta block is re-verified at "
                         "this boundary too; an edited or unsigned contract refuses closed. "
                         "Pre-2026-07-23 kickoffs are grandfathered by omission")
    ap.add_argument("--run-id", default="", help="cycle_log FK for the verdict-ledger row (record-only)")
    ap.add_argument("--evidence-ref", default="", help="verdict-ledger proof pointer: staged-diff/.bak/gate.py")
    ap.add_argument("--reversal-ref", default="", help="verdict-ledger undo pointer; defaults to 'git revert <sha>'")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    ok, why = commit_guard.scoped_add_ok(["git", "add"] + a.add)
    if not ok:
        print("REFUSED: %s" % why)
        sys.exit(2)
    msg = commit_guard.sanitize_message(a.message)
    if not msg.strip():
        print("REFUSED: empty commit message after AI-trailer strip")
        sys.exit(2)

    # P2 (PHOENIX Stint B): the frozen contract is re-verified at the commit boundary
    # BEFORE anything stages -- a goalpost edit between apply and commit refuses here.
    if a.kickoff:
        try:
            d = contract_digest.verify_kickoff(a.kickoff)
            print("contract: VERIFIED (%s)" % d)
        except contract_digest.ContractDigestError as e:
            print("REFUSED: %s" % e)
            sys.exit(2)
        except Exception as e:  # nothing escapes this boundary as a raw traceback
            print("REFUSED: contract verify crashed (%s: %s)" % (e.__class__.__name__, e))
            sys.exit(2)

    _preflight_index_lock()
    before = _staged_paths()
    _git(_add_argv(a.add))
    staged = _staged_paths()
    canon = [p for p in staged if _is_canon(p)]
    canon_staged = bool(canon)

    token_ok = False
    if canon_staged and a.token:
        kl = approval.load_key()
        if not kl.honored:
            print("token NOT honored: %s" % kl.reason)
        else:
            dh = _staged_diff_hash()
            used = _load_used_tokens()
            v = approval.verify_token(kl.key, a.token, dh, a.expected_delta,
                                      a.tier or "B", a.job_id, used_log=used)
            token_ok = v.ok
            if v.ok:
                _persist_used_token(a.token)   # single-use: replay refused next time (D2)
            else:
                print("token rejected: %s" % v.reason)

    # D1: the validated safe-apply receipt lets the run's ONE approval cover the commit leg.
    receipt_valid = False
    tier_a_evidence = []
    if canon_staged and a.receipt:
        receipt = _load_receipt(a.receipt)
        receipt_valid, r_why = commit_guard.receipt_ok(receipt, canon, _sha_of_worktree)
        print("receipt: %s (%s)" % ("VALID" if receipt_valid else "invalid", r_why))
        if receipt:
            tier_a_evidence = receipt.get("tier_a_changes") or []

    # D2: a Tier-A claim is VERIFIED at this boundary, never self-asserted.
    predicate_ok = False
    if canon_staged and a.tier == "A" and a.auto:
        predicate_ok, p_why = commit_guard.tier_a_predicate_ok(tier_a_evidence)
        print("tier-a predicate: %s (%s)" % ("VERIFIED" if predicate_ok else "NOT verified", p_why))

    # D2: gate must be GREEN over LIVE canon at commit time (pre-write gating lives in
    # safe_apply; this is the same check again at the commit itself).
    if canon_staged:
        g = gate.run_checks(gate.load(str(ROOT / "data")))
        if not g.green:
            _stop("REFUSED: gate.py is RED over live canon: %s" % "; ".join(g.failures), before)
        print("gate: GREEN (live canon, checked at the commit boundary)")

    # ADR-045 (an earlier job Stage A): every node attribute cell the staged nodes file fills or changes
    # names its Document in the same change, by a `filled=` tag with src=S###, an attr_provenance entry
    # or an id_provenance entry. HEAD's file against the index's; refuses closed and unstages on a hit.
    if NODES_PATH in canon:
        hits = attr_source.unsourced_cells(_git(["show", "HEAD:" + NODES_PATH], check=False),
                                           _git(["show", ":" + NODES_PATH]))
        if hits:
            _stop(_ascii("REFUSED: " + "\n".join(attr_source.refusal_lines(hits))), before)
        print("attr-source: GREEN (every attribute cell the commit fills or changes names its source)")

    unrelated = unrelated_changes(_git(["status", "--porcelain"]), staged) if canon_staged else []
    clean = not unrelated
    if unrelated:
        print("unrelated changes that block a canon commit (canon outside the set, or index-staged "
              "outside the set): %s" % ", ".join(unrelated[:12]))
    decision = commit_guard.commit_decision(
        canon_staged=canon_staged, tier=a.tier, auto=a.auto,
        token_ok=token_ok, working_tree_clean=clean,
        predicate_ok=predicate_ok, receipt_ok=receipt_valid)
    if not decision.allow:
        _stop("REFUSED canon commit: %s\n  -> options: pass --receipt <safe-apply receipt> (the run-approval "
              "path, D1), or hand the scoped commit to the maintainer." % decision.reason, before)

    if canon_staged and a.tier == "A" and a.auto:
        msg = msg + "\n\n[tier-a] propagation deferred (Neo4j reload + FtM export held until report window closes)"

    print("staged: %s" % ", ".join(staged))
    print("canon : %s" % (", ".join(canon) if canon else "(none)"))
    print("decision: ALLOW (%s)" % decision.reason)
    if a.dry_run:
        print("DRY-RUN: would commit with message:\n---\n%s\n---" % msg)
        undone = _unstage_this_run(before)
        print("DRY-RUN: index left as found; unstaged %s" % (", ".join(undone) if undone else "nothing"))
        return
    # D2: commit BY PATHSPEC (never a bare whole-index snapshot) -- a shared-index sweep
    # cannot ride this commit even when another lane has pre-staged files.
    _git(["commit", "-m", msg, "--"] + a.add)
    print("committed (pathspec-scoped to the enumerated set).")
    if canon_staged:
        # record-only verdict-ledger row for the landed canon write (the canon-apply capability detection +
        # audit; fail-soft, never a gate). rev-parse is check=False so a git error here
        # cannot sys.exit after the commit already landed.
        commit_sha = _git(["rev-parse", "HEAD"], check=False).strip()
        _record_canon_verdict(
            expected_delta=a.expected_delta, tier=a.tier, auto=a.auto, token_ok=token_ok,
            run_id=a.run_id, evidence_ref=a.evidence_ref, reversal_ref=a.reversal_ref,
            commit_sha=commit_sha, note=("%s | %s" % (a.job_id, decision.reason)).strip(" |"))


if __name__ == "__main__":
    main()
