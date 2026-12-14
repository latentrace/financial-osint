"""wt.security.gate - the machine-readable structural verdict.

state.py is reporting-only (it prints, never sys.exit) and on the current data state (0 core
edges) it CRASHES on a missing 'tier' column - so it cannot be the gate. This module runs the
STRUCTURAL invariants (the subset state.py's `checks()` covers) defensively and returns a
machine-readable verdict; the root entrypoint gate.py prints `GATE: GREEN|RED` and
sys.exit(0|1). Tier-A and the commit-boundary key on the EXIT CODE, never on prose (Part B.1).

It reads only columns it needs and guards every access, so it never dies on a column that a
mid-migration CSV lacks (the failure mode that makes state.py unusable as a gate). It does NOT
re-implement state.py's reporting; for orientation use state.py. ASCII-only.
"""
import argparse
import csv
import io
import os
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

import pandas as pd

from wt import money, paths
from wt.checkers import attr_source

GateResult = namedtuple("GateResult", ["green", "failures", "lines"])

FILES = ["nodes_v2.csv", "edges_v2.csv", "edges_v2_leaf.csv",
         "deals_v2.csv", "documents_v2.csv"]
KNOWN_COLLISION = set()  # inherited cross-file debt a graph may name here (state.py), not a new failure

# The tier ladder (check #6). The ground_truth floor is the state.py constant promoted
# to the gate; state.py stays the report, this is the refusal.
TIER_VOCAB = frozenset({"lead", "tentative", "corroborated", "ground_truth"})
GROUND_TRUTH_CONF_FLOOR = 0.69


def load(d):
    """Read the 5 canonical CSVs from dir `d`. CRLF-safe via pandas; all-string, NaN->''."""
    out = {}
    for f in FILES:
        p = os.path.join(d, f)
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        out[f] = pd.read_csv(p, dtype=str).fillna("")
    return out


def _col(df, name):
    return df[name] if name in df.columns else pd.Series([], dtype=str)


def run_checks(frames, baseline=None, attr_baseline=None):
    """Run the structural invariants. Returns GateResult(green, failures, lines).

    `baseline` is the edge rows already in canon, for the fold check in #7: a mapping
    edge_id -> (relationship_canonical, amountUsd), or one such mapping per edge file name.
    None reads it from the committed canon at git HEAD (head_baseline).
    `attr_baseline` is the node rows already in canon, for the attribute-source check in #8: a
    mapping node id -> row dict (nodes_rows). None reads it from git HEAD (head_nodes_baseline)."""
    n = frames["nodes_v2.csv"]
    e = frames["edges_v2.csv"]
    el = frames["edges_v2_leaf.csv"]
    d = frames["deals_v2.csv"]
    s = frames["documents_v2.csv"]
    failures, lines = [], []

    # 1. unique ids + id-column header presence (a header-less / truncated canonical file -
    #    e.g. an apply that opened 'w' and wrote only the new row - has no id column; this is
    #    exactly the canon-clobber class the gate must catch on ALL five files, not just core).
    for label, df, idc in [("nodes", n, "id"), ("edges core", e, "edge_id"),
                           ("edges leaf", el, "edge_id"), ("deals", d, "id"),
                           ("documents", s, "id")]:
        if idc not in df.columns:
            failures.append("%s: missing id column %r (header-less/truncated file?)" % (label, idc))
            continue
        dup = len(df) - df[idc].nunique()
        lines.append("[%s] rows=%d unique=%d dup=%d" % (label, len(df), df[idc].nunique(), dup))
        if dup:
            failures.append("%s: %d duplicate %s" % (label, dup, idc))

    # 2. cross-file edge_id collisions (a graph may name known debt above)
    col = set(_col(e, "edge_id")) & set(_col(el, "edge_id"))
    new = col - KNOWN_COLLISION
    lines.append("[cross-file collisions] %d -> new(excl known)=%d %s"
                 % (len(col), len(new), sorted(new) if new else ""))
    if new:
        failures.append("cross-file edge_id collisions (new): %s" % sorted(new))

    # 3. referential integrity across nodes+deals+docs
    valid = set(_col(n, "id")) | set(_col(d, "id")) | set(_col(s, "id"))
    allE = pd.concat([e, el]) if len(e) or len(el) else e
    bs = bt = 0
    if "source" in allE.columns:
        bs = int((~allE["source"].isin(valid)).sum())
    if "target" in allE.columns:
        bt = int((~allE["target"].isin(valid)).sum())
    lines.append("[referential] dangling sources=%d targets=%d" % (bs, bt))
    if bs or bt:
        failures.append("dangling references: sources=%d targets=%d" % (bs, bt))

    # 4. redirect-target safety
    if "status" in n.columns:
        redir = set(n[n["status"] == "redirect"]["id"]) if "id" in n.columns else set()
        if redir and "target" in allE.columns and "relationship_canonical" in allE.columns:
            badr = allE[(allE["target"].isin(redir)) &
                        (allE["relationship_canonical"] != "NODE_REDIRECT_OF")]
            lines.append("[redirect] non-NODE_REDIRECT_OF edges into redirects=%d" % len(badr))
            if len(badr):
                failures.append("%d edges point into redirect nodes" % len(badr))

    # 5. money-representation invariant. Amount columns must be whole-unit
    #    integer strings (no float/decimal/separator); an amount implies a currency
    #    (money is never a number alone); a currency must be ISO-4217-shaped. Guards
    #    every column via _col, so a mid-migration CSV lacking the money columns
    #    simply scores zero rather than crashing or false-failing.
    money_spec = [("deals", d, ["value_usd_low", "value_usd_high", "amountUsd"],
                   "amountUsd", "currency"),
                  ("edges core", e, ["amountUsd", "sharesValue"], "amountUsd", "currency")]
    for label, df, amount_cols, pair_amt, pair_cur in money_spec:
        bad_fmt = sum(1 for c in amount_cols for v in _col(df, c)
                      if v.strip() and not money.is_integer_amount(v.strip()))
        unpaired = bad_cur = 0
        if pair_amt in df.columns and pair_cur in df.columns:
            unpaired = sum(1 for a, cv in zip(df[pair_amt], df[pair_cur])
                           if a.strip() and not cv.strip())
        bad_cur = sum(1 for v in _col(df, pair_cur)
                      if v.strip() and not money.CURRENCY_RE.match(v.strip()))
        lines.append("[money %s] bad_format=%d unpaired=%d bad_currency=%d"
                     % (label, bad_fmt, unpaired, bad_cur))
        if bad_fmt or unpaired or bad_cur:
            failures.append("%s money-rep: bad_format=%d unpaired=%d bad_currency=%d"
                            % (label, bad_fmt, unpaired, bad_cur))

    # 6. tier-ladder invariant on both edge files (the money precedent applied
    #    to the crown metric): tier must be one of the 4 ladder values and non-blank;
    #    a ground_truth edge must carry confidence_score >= 0.69. Blank/unparseable
    #    confidence on ground_truth fails CLOSED here. A file lacking the tier or confidence column
    #    scores zero with a visible note (the defensive-_col contract).
    for label, df in [("edges core", e), ("edges leaf", el)]:
        if "tier" not in df.columns:
            lines.append("[tier %s] tier column absent (mid-migration tolerated; 0 checked)" % label)
            continue
        tiers = df["tier"].astype(str).str.strip()
        off = int((~tiers.isin(TIER_VOCAB)).sum())
        gt_mask = tiers == "ground_truth"
        n_gt = int(gt_mask.sum())
        if "confidence_score" not in df.columns:
            floor_bad = 0
            lines.append("[tier %s] off_vocab=%d gt=%d (confidence column absent; floor unchecked)"
                         % (label, off, n_gt))
        else:
            conf = pd.to_numeric(df.loc[gt_mask, "confidence_score"], errors="coerce")
            floor_bad = int((conf.isna() | (conf < GROUND_TRUTH_CONF_FLOOR)).sum())
            lines.append("[tier %s] off_vocab=%d gt=%d floor_bad=%d"
                         % (label, off, n_gt, floor_bad))
        if off:
            failures.append("%s tier: %d off-vocab/blank value(s) (ladder: %s)"
                            % (label, off, "/".join(sorted(TIER_VOCAB))))
        if floor_bad:
            failures.append("%s tier: %d ground_truth edge(s) below/without the %.2f "
                            "confidence floor" % (label, floor_bad, GROUND_TRUTH_CONF_FLOOR))

    # 7. the enumerated columns take only a vocabulary value (the
    #    BOUNDARY leg). A doc_type or a
    #    relationship_canonical outside inputs/vocab/ is RED, so a new value is a vocabulary
    #    row before it is a value in canon. A deprecated label is a line (its USE pointer is
    #    in the vocab verdict), and an absent column is tolerated with a line, as above.
    vf, vl = vocab_check(frames)
    failures += vf
    lines += vl
    #    The fold leg: a STAGED row on RELATED_TO, or on a Payment-edged verb
    #    with no money on the row, names why the verb fits with [FOLD: <reason>] in notes. With no
    #    reason it is RED; with one, the reason is a line. Rows the baseline holds unchanged are not
    #    staged, so a row already in canon is never re-checked. The baseline is the committed canon at
    #    git HEAD, or, where git cannot read HEAD, the live canon at wt.paths.DATA: a stage directory is live canon plus the changes, so its staged rows are the new ones.
    if baseline is None:
        base, source = head_baseline(), "git HEAD"
        if base is None:
            base, source = live_baseline(), "live canon"
        ff, fl = fold_check(frames, base, from_head=True, source=source)
    else:
        ff, fl = fold_check(frames, baseline)
    failures += ff
    lines += fl

    # 8. a node attribute value names its source (its BOUNDARY leg at the stage). A cell in attr_source.ATTR_COLUMNS that the stage fills or changes, against
    #    the committed canon at git HEAD (or the live canon where git cannot read HEAD), names its
    #    Document in what the stage adds, or the gate is RED. tools/commit_canon.py runs the same check
    #    over HEAD and the index at the commit, so a run now learns of a missing source when it stages.
    if attr_baseline is None:
        base, source = head_nodes_baseline(), "git HEAD"
        if base is None:
            base, source = live_nodes_baseline(), "live canon"
        af, al = attr_check(frames, base, from_head=True, source=source)
    else:
        af, al = attr_check(frames, attr_baseline)
    failures += af
    lines += al

    return GateResult(not failures, failures, lines)


def vocab_check(frames):
    """(failures, lines) for check #7 over the loaded frames: a doc_type or relationship_canonical
    outside inputs/vocab/ is a failure; deprecated labels and absent columns are lines. Shared by the
    gate (the BOUNDARY leg) and ops_check's orient lint (the LINT leg)."""
    failures, lines = [], []
    try:
        from wt import vocab
        indexes = vocab.load_indexes()
    except Exception as exc:  # the vocabulary files are committed; say so loudly if they are not
        return failures, ["[vocab] vocabulary files not loaded (%s); 0 checked" % type(exc).__name__]
    for label, name, kind, col in [("documents", "documents_v2.csv", "documents", "doc_type"),
                                   ("edges core", "edges_v2.csv", "edges", "relationship_canonical"),
                                   ("edges leaf", "edges_v2_leaf.csv", "edges", "relationship_canonical")]:
        df = frames[name]
        if col not in df.columns:
            lines.append("[vocab %s] %s column absent (mid-migration tolerated; 0 checked)" % (label, col))
            continue
        found = vocab.check_rows(kind, df.to_dict("records"), indexes)
        unk = [f for f in found if f.kind == "unknown_value"]
        dep = [f for f in found if f.kind == "deprecated_value"]
        shown = sorted({"%s (%s)" % (f.value, f.detail) for f in dep})
        lines.append("[vocab %s] %s unknown=%d deprecated=%d%s" % (
            label, col, len(unk), len(dep), (" in use: " + ", ".join(shown[:5])) if shown else ""))
        if unk:
            values = sorted({f.value for f in unk})
            failures.append("%s %s: %d row(s) with a value not in inputs/vocab/ (add the row first): %s"
                            % (label, col, len(unk), ", ".join(values[:8])))
    return failures, lines


_HEAD_BASELINE = {}


def head_baseline(root=None):
    """{edge file name: {edge_id: (relationship_canonical, amountUsd)}} read from the committed canon at
    git HEAD, cached per HEAD sha; None when git or the files at HEAD cannot be read. This is what
    "already in canon" means to the fold check: a row a commit has not yet taken is staged."""
    root = str(root or paths.ROOT)
    try:
        sha = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=30)
        if sha.returncode:
            return None
        sha = sha.stdout.strip()
        if sha in _HEAD_BASELINE:
            return _HEAD_BASELINE[sha]
        out = {}
        for name in ("edges_v2.csv", "edges_v2_leaf.csv"):
            blob = subprocess.run(["git", "-C", root, "show", "%s:data/%s" % (sha, name)],
                                  capture_output=True, timeout=120)
            if blob.returncode:
                return None
            rows = csv.DictReader(io.StringIO(blob.stdout.decode("utf-8-sig"), newline=""))
            out[name] = {(r.get("edge_id") or "").strip(): ((r.get("relationship_canonical") or "").strip(),
                                                            (r.get("amountUsd") or "").strip())
                         for r in rows}
        _HEAD_BASELINE[sha] = out
        return out
    except (OSError, subprocess.SubprocessError):
        return None


_LIVE_BASELINE = {}


def live_baseline(data_dir=None):
    """{edge file name: {edge_id: (relationship_canonical, amountUsd)}} read from the live canon's edge
    files at `data_dir` (default wt.paths.DATA), cached per file size and mtime; None when either file
    cannot be read. The fold leg's baseline where git cannot read HEAD."""
    d = Path(data_dir) if data_dir is not None else paths.DATA
    out = {}
    try:
        for name in ("edges_v2.csv", "edges_v2_leaf.csv"):
            f = d / name
            st = f.stat()
            key = (str(f), st.st_size, st.st_mtime_ns)
            if key not in _LIVE_BASELINE:
                with open(f, encoding="utf-8-sig", newline="") as fh:
                    _LIVE_BASELINE[key] = {
                        (r.get("edge_id") or "").strip(): ((r.get("relationship_canonical") or "").strip(),
                                                           (r.get("amountUsd") or "").strip())
                        for r in csv.DictReader(fh)}
            out[name] = _LIVE_BASELINE[key]
    except (OSError, UnicodeDecodeError, csv.Error):
        return None
    return out


STAGE_OF_HEAD_SHARE = 0.5
_BASELINE_WORDS = {"git HEAD": ("the committed canon", "HEAD"), "live canon": ("the live canon", "live")}


def fold_check(frames, baseline, from_head=False, source="git HEAD"):
    """(failures, lines) for the fold leg of check #7 over both edge files. `baseline` as in run_checks;
    None (not readable) checks nothing and says so in a line, since checking every live row would
    turn the gate RED on canon a commit already took. With `from_head`, the frames must be a stage of
    that canon: at least STAGE_OF_HEAD_SHARE of HEAD's edge ids present. A stage directory or live
    canon carries nearly all of them; a test canon or a scratch directory does not, and comparing one
    with HEAD would call every row staged, so the leg says so and checks nothing there. `source` names
    the baseline ("git HEAD" or "live canon") in a line; the share test reads the same for either."""
    failures, lines = [], []
    if baseline is None:
        return failures, ["[fold] no baseline (git HEAD canon not readable); 0 staged rows checked"]
    if from_head:
        lines.append("[fold] baseline=%s" % source)
        whole, short = _BASELINE_WORDS.get(source, (source, source))
        if baseline and all(str(k).endswith(".csv") for k in baseline):
            head_ids = set().union(*[set(v) for v in baseline.values()])
        else:
            head_ids = set(baseline)
        have = set()
        for name in ("edges_v2.csv", "edges_v2_leaf.csv"):
            if "edge_id" in frames[name].columns:
                have |= set(frames[name]["edge_id"].astype(str).str.strip())
        present = len(head_ids & have)
        if head_ids and present < STAGE_OF_HEAD_SHARE * len(head_ids):
            return failures, lines + ["[fold] not a stage of %s (%d of %d %s edge ids present); "
                                      "0 staged rows checked" % (whole, present, len(head_ids), short)]
    try:
        from wt import vocab
        indexes = vocab.load_indexes()
    except Exception as exc:  # the vocabulary files are committed; say so loudly if they are not
        return failures, lines + ["[fold] vocabulary files not loaded (%s); 0 checked" % type(exc).__name__]
    per_file = bool(baseline) and all(str(k).endswith(".csv") for k in baseline)
    for label, name in [("edges core", "edges_v2.csv"), ("edges leaf", "edges_v2_leaf.csv")]:
        df = frames[name]
        if "relationship_canonical" not in df.columns:
            lines.append("[fold %s] relationship_canonical column absent; 0 checked" % label)
            continue
        base = baseline.get(name, {}) if per_file else baseline
        rows = df.to_dict("records")
        staged = [r for r in rows if vocab._staged(r, base)]
        found, reasons = vocab.check_folds(staged, indexes)
        lines.append("[fold %s] staged=%d folds=%d reasoned=%d"
                     % (label, len(staged), len(found) + len(reasons), len(reasons)))
        lines += ["  " + ln for ln in reasons]
        if found:
            failures.append("%s fold: %d staged row(s) on a generic verb, or on a Payment verb with no "
                            "money, with no [FOLD: <reason>] in notes: %s"
                            % (label, len(found), ", ".join("%s (%s)" % (f.row_id, f.value)
                                                            for f in found[:8])))
    return failures, lines


def nodes_rows(df):
    """{node id: row dict} from a loaded nodes frame (load(), or a baseline read the same way)."""
    if "id" not in df.columns:
        return {}
    return {r["id"]: r for r in df.to_dict("records")}


def _nodes_frame(source):
    """A nodes file read exactly as load() reads one, so the two sides of check #8 agree cell for cell."""
    return pd.read_csv(source, dtype=str).fillna("")


_HEAD_NODES = {}


def head_nodes_baseline(root=None):
    """{node id: row dict} of data/nodes_v2.csv at git HEAD, read as load() reads a file, cached per HEAD
    sha; None when git or the file at HEAD cannot be read. Check #8's "already in canon"."""
    root = str(root or paths.ROOT)
    try:
        sha = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=30)
        if sha.returncode:
            return None
        sha = sha.stdout.strip()
        if sha not in _HEAD_NODES:
            blob = subprocess.run(["git", "-C", root, "show", "%s:data/nodes_v2.csv" % sha],
                                  capture_output=True, timeout=120)
            if blob.returncode:
                return None
            _HEAD_NODES[sha] = nodes_rows(_nodes_frame(io.BytesIO(blob.stdout)))
        return _HEAD_NODES[sha]
    except (OSError, subprocess.SubprocessError, ValueError, pd.errors.ParserError):
        return None


_LIVE_NODES = {}


def live_nodes_baseline(data_dir=None):
    """{node id: row dict} of the live nodes file at `data_dir` (default wt.paths.DATA), cached per file
    size and mtime; None when it cannot be read. Check #8's baseline where git cannot read HEAD."""
    f = (Path(data_dir) if data_dir is not None else paths.DATA) / "nodes_v2.csv"
    try:
        st = f.stat()
        key = (str(f), st.st_size, st.st_mtime_ns)
        if key not in _LIVE_NODES:
            _LIVE_NODES[key] = nodes_rows(_nodes_frame(f))
        return _LIVE_NODES[key]
    except (OSError, UnicodeDecodeError, ValueError, pd.errors.ParserError):
        return None


def attr_check(frames, baseline, from_head=False, source="git HEAD"):
    """(failures, lines) for check #8 over the staged nodes frame. `baseline` as in run_checks; None (not
    readable) checks nothing and says so in a line, since reading every live cell as staged would turn the
    gate RED on canon a commit already took. With `from_head`, the frame must be a stage of that canon (at
    least STAGE_OF_HEAD_SHARE of its node ids present), as in fold_check: a test canon is not one."""
    failures, lines = [], []
    if baseline is None:
        return failures, ["[attr-source] no baseline (git HEAD nodes not readable); 0 staged cells checked"]
    after = nodes_rows(frames["nodes_v2.csv"])
    if from_head:
        lines.append("[attr-source] baseline=%s" % source)
        whole, short = _BASELINE_WORDS.get(source, (source, source))
        present = len(set(baseline) & set(after))
        if baseline and present < STAGE_OF_HEAD_SHARE * len(baseline):
            return failures, lines + ["[attr-source] not a stage of %s (%d of %d %s node ids present); "
                                      "0 staged cells checked" % (whole, present, len(baseline), short)]
    hits = attr_source.unsourced_rows(baseline, after)
    lines.append("[attr-source] unsourced=%d" % len(hits))
    if hits:
        failures.append("nodes attr-source: " + " ".join(ln.strip() for ln in attr_source.refusal_lines(hits)))
    return failures, lines


def main():
    ap = argparse.ArgumentParser(description="Latent Trace machine-readable structural gate")
    ap.add_argument("--dir", default=str(paths.DATA), help="directory holding the 5 CSVs")
    a = ap.parse_args()
    try:
        res = run_checks(load(a.dir))
    except FileNotFoundError as ex:
        print("GATE: RED (missing file: %s)" % ex)
        sys.exit(2)
    for ln in res.lines:
        print("  " + ln)
    if res.failures:
        print("FAILURES:")
        for f in res.failures:
            print("  - " + f)
    print("GATE: %s" % ("GREEN" if res.green else "RED"))
    sys.exit(0 if res.green else 1)


if __name__ == "__main__":
    main()
