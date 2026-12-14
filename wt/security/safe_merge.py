"""wt.security.safe_merge - the owned applier for canon changes that DROP or REWIRE rows.

safe_apply validates prefix-preserving ADDs only (validate_preservation), so an entity-resolution merge
or an edge dedup cannot go through it. This module holds the assertions such a change needs, once,
beside safe_apply and sharing its read_rows / write_rows / write_bak / stage_and_gate / scan_branches /
write_receipt.

The caller supplies the adjudicated plan. Nothing here decides an identity:
  nodes         {victim: survivor} over nodes_v2 (documents_v2 and deals_v2 too: any row an edge
                can point at); victim and survivor in one file, one schema, no chains.
  edges         {victim_edge: survivor_edge} in one edge file (core or leaf).
  provenance    {victim: line}: one bracketed "[MERGED ...]" (a row) or "[DEDUP ...]" (an edge)
                segment naming the victim. Victims of one survivor may share a line; it lands once.
  fill          {victim: [cols]} copies the victim's value into an EMPTY survivor cell (skipped and
                reported when the cell is populated), or {victim: {col: value}} writes a normalized
                value there (refused when the cell is populated: addendum only). attr_provenance is
                never a fill column: the fold carries it (below).
  do_not_carry  {victim: [cols]}: the victim's values in these columns never reach a non-notes cell
                of the survivor (an LEI joined by name to a namesake, a foreign jurisdiction).
  union_cols    "|"-list columns unioned victim -> survivor; default alias and topics, minus each
                victim's do-not-carry columns.
  union_add     {survivor: {col: [values]}}: values the caller adds (a victim's spelling as alias).
  carry_notes   victims whose notes append to the survivor as "[from V] ..." (default: every row
                victim, no edge victim, the merge_verify and clean_edges conventions).
  add_rows      {file: [rows]} appended after every kept row (a supporting Document); lists in
                header order or dicts by column. The only ids minted, so the only ids branch-scanned.
  expect        {id: {col: value}}: the reading the adjudication rested on; a canon that moved since
                refuses.
  update        {edge_id: {col: (before, after)}}: cells of an edge changed where it stands, with no
                row dropped or added (safe_apply takes adds only). Every
                `before` must equal the live cell. notes are append-only: `after` starts with the live
                notes. The id column is refused, as are the endpoints (source, target: a rewire runs
                through the survivor map, as for fill), a column outside the edge file's header, a
                no-op pair, an empty plan (update={}),
                and an edge the merge plan also folds (a victim or a survivor). An updated
                edge is otherwise a third-party row: the merge's remap still runs over its pointer
                cells and its notes, starting from `after`.

What it does: folds each victim into its survivor (fill, union, carried notes, the provenance line; an
edge survivor takes the pair's maximum tier and the union of source_ids, merge_leg4's clean_edges
convention). Where nodes_v2 has attr_provenance, a copy fill also carries the victim's
entries for that column, the one crediting the value and any `conflicting` one, appended to the
survivor's cell in the victim's order. A cell the survivor already held, a column the
plan does not fill, and a "set" fill carry none: a normalized value is a new write, and its source is the
caller's to name (the [MERGED ...] line can carry src=S### and filled=<column>; the staged gate's check #8
refuses it otherwise). A filled covered cell whose victim holds no crediting entry is listed in the
report's attr_unentried. Then it drops the victim rows, then remaps victim ids in the pointer columns of every remaining
row (edge source, target and source_ids; canonical_node_id; key_identifier) and in third-party notes.
A survivor's notes are exempt for its own victims (they hold the provenance), and a [MERGED ...] or
[DEDUP ...] segment anywhere is a dated record of what happened, kept as written.

What it asserts BEFORE any write (verify_merge, run again over the re-read files after): the exact
per-file delta, all five files named; every non-victim row present in its original order with the
added rows after it; every changed cell in the set the plan allows, and a third-party cell equal to the
remap of its old value; fills only into empty cells; no union token dropped; survivor notes append
only; the survivor's attr_provenance is its old cell plus exactly the entries the fold carries, and a
victim whose entries it carries parses under ADR-045's grammar; no do-not-carry value carried; zero residual victim references outside survivor notes and
provenance segments; exactly one new provenance line per victim; no touched edge in a (source, target,
verb) duplicate or turned into a self-loop. Then: each changed file round-trips byte-identical through
csv (else the write would re-quote rows it never touched), gate.py GREEN over the staged five files,
the staged bytes equal what a prior check staged when that manifest is given, the kickoff's
Contract-Digest verifies when a kickoff is given, and no added id is already committed on another
branch. Apply writes a .bak per changed file (refusing to overwrite one), writes CRLF with newline="",
re-reads and re-verifies, restores every changed file from its .bak on any mismatch, and writes
safe_apply's receipt shape (with "mode" and "merge" keys added), which commit_canon --receipt
validates unchanged.

Refuses closed: SafeMergeRefused (a SafeApplyRefused) is raised with no canon written. The commit
still routes through tools/commit_canon.py. ASCII-only.
"""
import csv
import hashlib
import io
import pathlib
import re
from collections import namedtuple

from wt.checkers import attr_source
from wt.security import contract_digest, gate, stranded_id
from wt.security.safe_apply import (SafeApplyRefused, read_rows, refuse_packaged_canon, revert, scan_branches,
                                    stage_and_gate, write_bak, write_receipt, write_rows)

FILES = list(gate.FILES)
ROW_FILES = ("nodes_v2.csv", "documents_v2.csv", "deals_v2.csv")   # rows an edge can point at
EDGE_FILES = ("edges_v2.csv", "edges_v2_leaf.csv")
ID_COL = stranded_id.ID_COL
POINTER_COLS = ("source", "target", "source_ids", "canonical_node_id", "key_identifier")
ATTR_PROVENANCE = attr_source.ATTR_PROVENANCE   # the fold owns it: never a fill or union column
UNION_FORBIDDEN = set(POINTER_COLS) | {"id", "edge_id", "notes", "tier", "status", "name", "schema", ATTR_PROVENANCE}
TIER_RANK = {"lead": 0, "tentative": 1, "corroborated": 2, "ground_truth": 3}
VERB_COL = "relationship_canonical"
PROV_START_RE = re.compile(r"\[(?:MERGED|DEDUP)\b")
# A node that is already a resolved duplicate: a redirect row, or notes or a name that say so. An inactive status
# alone is a real company's state and is not one of these.
TOMBSTONE_NOTE_RE = re.compile(r"\bDUPLICATE of [OPDS]\d+|\[MERGED[^\]]*\bredirect\b", re.I)
TOMBSTONE_NAME_RE = re.compile(r"\(duplicate of [OPDS]\d+\)", re.I)

MergeResult = namedtuple("MergeResult", ["ok", "gate_green", "applied", "errors", "staged_sha256",
                                         "changes", "report"])


class SafeMergeRefused(SafeApplyRefused):
    """Raised when the merge contract is violated; no canon has been written (or, after a write,
    every changed file has been restored from its .bak)."""


class MergePlan:
    """The validated plan (plan_merge builds it). Plain attributes; read-only by convention."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


# --------------------------------------------------------------------------- text helpers

def serialize(rows):
    """The bytes write_rows writes for `rows` (csv.writer, CRLF, UTF-8)."""
    buf = io.StringIO(newline="")
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def token_re(ids):
    """Exact-token pattern over `ids`: an id never matches inside a longer id (graph-mutation skill)."""
    if not ids:
        return None
    alt = "|".join(re.escape(i) for i in sorted(ids, key=len, reverse=True))
    return re.compile(r"(?<![A-Za-z0-9])(%s)(?![0-9])" % alt)


def prov_spans(text):
    """(start, end) of each balanced [MERGED ...] / [DEDUP ...] segment in `text`. An unbalanced
    opener is not a segment, so its text stays subject to the remap and the residual scan."""
    spans, pos = [], 0
    for m in PROV_START_RE.finditer(text or ""):
        if m.start() < pos:
            continue
        depth = 0
        for j in range(m.start(), len(text)):
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    spans.append((m.start(), j + 1))
                    pos = j + 1
                    break
    return spans


def _sub(text, rx, mapping, keep):
    return rx.sub(lambda m: m.group(0) if m.group(1) in keep else mapping[m.group(1)], text)


def remap_notes(text, rx, mapping, keep=()):
    """Victim ids -> survivor ids outside provenance segments; ids in `keep` stay as written."""
    if not text or rx is None:
        return text
    out, last = [], 0
    for s, e in prov_spans(text):
        out += [_sub(text[last:s], rx, mapping, keep), text[s:e]]
        last = e
    out.append(_sub(text[last:], rx, mapping, keep))
    return "".join(out)


def _uniq(tokens):
    seen, out = set(), []
    for t in tokens:
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def remap_pointer(col, text, rx, mapping):
    """A pointer cell remapped; a remapped source_ids list drops the duplicate it may create."""
    if not text or rx is None:
        return text
    new = _sub(text, rx, mapping, ())
    if new != text and col == "source_ids":
        new = ";".join(_uniq(new.split(";")))
    return new


def _refs(text, rx, outside_prov):
    if not text or rx is None:
        return set()
    spans = prov_spans(text) if outside_prov else []
    return {m.group(1) for m in rx.finditer(text)
            if not any(s <= m.start() < e for s, e in spans)}


def _seg_count(victim, text):
    rx = token_re([victim])
    return sum(1 for s, e in prov_spans(text) if rx.search(text[s:e]))


def _rank(tier):
    return TIER_RANK[tier]


def _union(cur, add, sep="|"):
    return sep.join(_uniq((cur.split(sep) if cur else []) + [a for a in add if a]))


# --------------------------------------------------------------------------- plan

def _index(canon):
    """{file: {id: row}} and {file: {col: i}}."""
    cols = {n: {c: i for i, c in enumerate(canon[n][0])} for n in FILES}
    rows = {}
    for n in FILES:
        ic = cols[n].get(ID_COL[n])
        rows[n] = {} if ic is None else {r[ic]: r for r in canon[n][1:] if len(r) > ic}
    return rows, cols


def plan_merge(canon, *, nodes=None, edges=None, provenance=None, fill=None, do_not_carry=None,
               union_cols=("alias", "topics"), union_add=None, carry_notes=None, add_rows=None,
               expect=None, update=None):
    """Validate the caller's plan against `canon` ({file: rows incl. header}). Returns a MergePlan;
    raises SafeMergeRefused listing every problem found. Pure."""
    nodes, edges = dict(nodes or {}), dict(edges or {})
    provenance, fill = dict(provenance or {}), dict(fill or {})
    do_not_carry, union_add = dict(do_not_carry or {}), dict(union_add or {})
    add_rows, expect = dict(add_rows or {}), dict(expect or {})
    if update is not None and not update:
        raise SafeMergeRefused("plan refused: update names no edge (pass None for a merge-only run)")
    update = dict(update or {})
    rows, cols = _index(canon)
    errs = []

    def locate(i, files):
        hit = [n for n in files if i in rows[n]]
        if not hit:
            errs.append("%s is not in canon (%s)" % (i, "/".join(files)))
            return None
        if len(hit) > 1:
            errs.append("%s is ambiguous: an id in %s" % (i, " and ".join(hit)))
            return None
        return hit[0]

    survivor_of, file_of, kind = {}, {}, {}
    for mapping, files, k in ((nodes, ROW_FILES, "row"), (edges, EDGE_FILES, "edge")):
        for v, s in mapping.items():
            if v in survivor_of:
                errs.append("%s is a victim twice" % v)
                continue
            if v == s:
                errs.append("%s maps to itself" % v)
                continue
            fv, fs = locate(v, files), locate(s, files)
            survivor_of[v], kind[v] = s, k
            if fv:
                file_of[v] = fv
            if fs:
                file_of.setdefault(s, fs)
            if fv and fs and fv != fs:
                errs.append("%s (%s) and its survivor %s (%s) must be in the same file" % (v, fv, s, fs))
            elif fv and fs and fv == "nodes_v2.csv":
                sc = cols[fv].get("schema")
                if sc is not None and rows[fv][v][sc] != rows[fv][s][sc]:
                    errs.append("cross-schema merge refused: %s is %s, %s is %s (fix the schema first)"
                                % (v, rows[fv][v][sc], s, rows[fv][s][sc]))
            if fv == "nodes_v2.csv":
                cell = lambda c: rows[fv][v][cols[fv][c]] if c in cols[fv] else ""  # noqa
                if (cell("status").strip().lower() == "redirect" or TOMBSTONE_NOTE_RE.search(cell("notes"))
                        or TOMBSTONE_NAME_RE.search(cell("name"))):
                    errs.append("%s is already a tombstone (a resolved duplicate: status, notes or name say "
                                "so); merging it again overrides that decision, which is the maintainer's" % v)
            if k == "edge":
                for i, fi in ((v, fv), (s, fs)):
                    tc = cols[fi].get("tier") if fi else None
                    if fi and (tc is None or rows[fi][i][tc] not in TIER_RANK):
                        errs.append("edge %s has an off-ladder tier; a dedup cannot rank it" % i)
    chained = sorted(set(survivor_of) & set(survivor_of.values()))
    if chained:
        errs.append("chain: %s are both victim and survivor (resolve clusters to one survivor)"
                    % ", ".join(chained))
    victims_of = {}
    for v, s in survivor_of.items():
        if v in file_of:
            victims_of.setdefault((file_of[v], s), []).append(v)

    # provenance: one balanced segment per victim, naming it
    for v in survivor_of:
        line = provenance.get(v)
        tag = "[DEDUP" if kind[v] == "edge" else "[MERGED"
        if not isinstance(line, str) or not line.strip():
            errs.append("no provenance line for %s" % v)
            continue
        if (not line.startswith(tag + " ") or prov_spans(line) != [(0, len(line))]
                or not token_re([v]).search(line)):
            errs.append("provenance for %s must be one %s ...] segment naming it" % (v, tag))
    for v in provenance:
        if v not in survivor_of:
            errs.append("provenance given for %s, which is not a victim" % v)

    # do-not-carry, fills, unions
    for v, cs in do_not_carry.items():
        if v not in survivor_of:
            errs.append("do-not-carry given for %s, which is not a victim" % v)
        elif v in file_of:
            errs += ["do-not-carry column %s is not in %s" % (c, file_of[v])
                     for c in cs if c not in cols[file_of[v]]]
    fills, claimed = {}, {}
    for v, spec in fill.items():
        if v not in survivor_of or v not in file_of:
            errs.append("fill given for %s, which is not a located victim" % v)
            continue
        f, s = file_of[v], survivor_of[v]
        mode, cmap = ("set", dict(spec)) if isinstance(spec, dict) else ("copy", {c: None for c in spec})
        bad = [c for c in cmap if c not in cols[f] or c in (ID_COL[f], "source", "target")]
        if bad:
            errs.append("fill for %s names column(s) it may not fill: %s" % (v, ", ".join(bad)))
            continue
        if ATTR_PROVENANCE in cmap:
            errs.append("fill for %s names %s, which is carried by the fold for each cell it fills"
                        % (v, ATTR_PROVENANCE))
            continue
        if (mode == "copy" and ATTR_PROVENANCE in cols[f] and kind.get(v) == "row"
                and set(cmap) & set(attr_source.ATTR_COLUMNS)):
            try:
                attr_source.parse_attr_provenance(rows[f][v][cols[f][ATTR_PROVENANCE]])
            except ValueError as e:
                errs.append("%s's %s does not parse (%s); the fold cannot carry its entries"
                            % (v, ATTR_PROVENANCE, e))
                continue
        dnc = sorted(set(cmap) & set(do_not_carry.get(v, ())))
        if dnc:
            errs.append("fill for %s names do-not-carry column(s) %s" % (v, ", ".join(dnc)))
            continue
        if mode == "set" and s in rows[f]:
            for c, val in cmap.items():
                if rows[f][s][cols[f][c]]:
                    errs.append("fill %s.%s from %s: the survivor cell is populated (addendum only)"
                                % (s, c, v))
                if (s, c) in claimed and claimed[(s, c)] != val:
                    errs.append("fill %s.%s claimed twice with different values" % (s, c))
                claimed[(s, c)] = val
        fills[v] = (mode, cmap)
    union_cols = tuple(union_cols or ())
    bad = [c for c in union_cols if c in UNION_FORBIDDEN]
    if bad:
        errs.append("union_cols may not include %s" % ", ".join(bad))
    for s, cmap in union_add.items():
        f = file_of.get(s)
        if s not in survivor_of.values() or f not in ROW_FILES:
            errs.append("union_add given for %s, which is not a row survivor" % s)
            continue
        bad = [c for c in cmap if c not in cols[f] or c in UNION_FORBIDDEN]
        if bad:
            errs.append("union_add for %s names column(s) it may not union: %s" % (s, ", ".join(bad)))
    carry = ({v for v in survivor_of if kind[v] == "row"} if carry_notes is None else set(carry_notes))
    errs += ["carry_notes names %s, which is not a victim" % v for v in sorted(carry - set(survivor_of))]

    # added rows: the only ids minted
    adds = {}
    for f, rs in add_rows.items():
        if f not in FILES:
            errs.append("add_rows for unknown file %s" % f)
            continue
        out = []
        for r in rs:
            if isinstance(r, dict):
                unknown = [c for c in r if c not in cols[f]]
                if unknown:
                    errs.append("add_rows %s: unknown column(s) %s" % (f, ", ".join(unknown)))
                    continue
                lst = [""] * len(canon[f][0])
                for c, val in r.items():
                    lst[cols[f][c]] = val
                r = lst
            r = list(r)
            if len(r) != len(canon[f][0]):
                errs.append("add_rows %s: a row of %d cells for a %d-column header"
                            % (f, len(r), len(canon[f][0])))
                continue
            rid = r[cols[f][ID_COL[f]]]
            others = [f] + ([g for g in EDGE_FILES if g != f] if f in EDGE_FILES else [])
            if not rid:
                errs.append("add_rows %s: a row with no id" % f)
            elif any(rid in rows[g] for g in others):
                errs.append("add_rows %s: %s is already in canon" % (f, rid))
            elif rid in [x[cols[f][ID_COL[f]]] for x in out]:
                errs.append("add_rows %s: %s added twice" % (f, rid))
            out.append(r)
        if out:
            adds[f] = out

    # the adjudicated reading
    for i, exp in expect.items():
        f = locate(i, FILES)
        if not f:
            continue
        for c, val in exp.items():
            if c not in cols[f]:
                errs.append("expect %s.%s: no such column in %s" % (i, c, f))
            elif rows[f][i][cols[f][c]] != val:
                errs.append("%s.%s is %r, adjudicated as %r (canon moved since adjudication?)"
                            % (i, c, rows[f][i][cols[f][c]], val))
    # in-place updates: every before is the live cell; notes append; nothing the merge folds
    updates, update_file = {}, {}
    folded = set(survivor_of) | set(survivor_of.values())
    for e, cmap in update.items():
        f = locate(e, EDGE_FILES)
        if not f:
            continue
        if e in folded:
            errs.append("update on %s refused: it is also in the merge plan (a victim or a survivor)" % e)
            continue
        if not isinstance(cmap, dict) or not cmap:
            errs.append("update %s must map columns to (before, after) pairs" % e)
            continue
        ok = {}
        for c, pair in cmap.items():
            where = "update %s.%s" % (e, c)
            if c not in cols[f]:
                errs.append("%s: %s is not a column of %s" % (where, c, f))
                continue
            if c == ID_COL[f]:
                errs.append("%s: the id column %s is not updatable" % (where, c))
                continue
            if c in ("source", "target"):
                errs.append("%s: an update never moves an edge's endpoint; a rewire runs through the "
                            "merge plan's survivor map" % where)
                continue
            if (not isinstance(pair, (tuple, list)) or len(pair) != 2
                    or not all(isinstance(x, str) for x in pair)):
                errs.append("%s must be a (before, after) pair of strings" % where)
                continue
            before, after = pair
            live = rows[f][e][cols[f][c]]
            if before != live:
                errs.append("%s: before %r is not the live cell %r (canon moved since the plan?)"
                            % (where, before, live))
                continue
            if before == after:
                errs.append("%s: before and after are equal (no change)" % where)
                continue
            if c == "notes" and not after.startswith(live):
                errs.append("%s is append-only: after must start with the live notes" % where)
                continue
            ok[c] = (before, after)
        updates[e], update_file[e] = ok, f
    if errs:
        raise SafeMergeRefused("plan refused: " + "; ".join(errs))
    return MergePlan(survivor_of=survivor_of, file_of=file_of, kind=kind, victims_of=victims_of,
                     provenance=provenance, fills=fills, do_not_carry=do_not_carry,
                     union_cols=union_cols, union_add=union_add, carry=carry, add_rows=adds,
                     rx=token_re(list(survivor_of)), update=updates, update_file=update_file)


def _update_want(plan, f, rid, col, base):
    """What an updated or third-party cell must read after the run: `base` (the update's after, or the
    old value) with the merge's remap applied where the remap reaches that column."""
    if col in POINTER_COLS:
        return remap_pointer(col, base, plan.rx, plan.survivor_of)
    if col == "notes":
        return remap_notes(base, plan.rx, plan.survivor_of)
    return base


def _updates_for(plan, f, rid):
    upd = getattr(plan, "update", None) or {}
    return upd.get(rid, {}) if plan.update_file.get(rid) == f else {}


def _attr_carry(plan, crow, cols, f, s):
    """(cell, unentried): survivor `s`'s attr_provenance after the fold, and the covered cells it fills
    from a victim holding no crediting entry, as (file, survivor, column, victim). Replays the fill in
    plan order over the canon rows `crow`, as build_merge does: a copy fill lands only in a cell still
    empty, so a later victim's value, and its entries, stay behind. Shared by build_merge and
    verify_merge. ADR-045; F4 of an earlier job."""
    c = cols[f]
    old = crow[f][s][c[ATTR_PROVENANCE]]
    cur = {col: crow[f][s][i] for col, i in c.items()}
    have = set(attr_source.split_entries(old))
    carried, unentried = [], []
    for v in plan.victims_of.get((f, s), ()):
        mode, cmap = plan.fills.get(v, ("copy", {}))
        vr = crow[f][v]
        filled = []
        for col, val in cmap.items():
            if mode == "set":
                cur[col] = val
            elif vr[c[col]] and not cur[col]:
                cur[col] = vr[c[col]]
                filled.append(col)
        filled = [col for col in filled if col in attr_source.ATTR_COLUMNS]
        if not filled:
            continue
        cell = vr[c[ATTR_PROVENANCE]]
        for e in attr_source.split_entries(cell):
            if attr_source.entry_column(e) in filled and e not in have:
                have.add(e)
                carried.append(e)
        credits = {e.column for e in attr_source.parse_attr_provenance(cell) if e.tie != "conflicting"}
        unentried += [(f, s, col, v) for col in filled if col not in credits]
    if not carried:
        return old, unentried
    return "; ".join(([old.strip()] if old.strip() else []) + carried), unentried


# --------------------------------------------------------------------------- build

def build_merge(canon, plan):
    """canon -> (result rows per file, changed cells, report). Pure; asserts nothing (verify_merge
    does). Fold, drop, remap, append, in that order."""
    res = {n: [list(r) for r in canon[n]] for n in FILES}
    rows, cols = _index(res)
    crow, _ = _index(canon)
    for e, cmap in (getattr(plan, "update", None) or {}).items():
        f = plan.update_file[e]
        for col, (_before, after) in cmap.items():
            rows[f][e][cols[f][col]] = after
    lines_in = {}
    skipped = []
    for v, s in plan.survivor_of.items():
        f = plan.file_of[v]
        c, vr, sr = cols[f], crow[f][v], rows[f][s]
        mode, cmap = plan.fills.get(v, ("copy", {}))
        for col, val in cmap.items():
            if mode == "set":
                sr[c[col]] = val
            elif vr[c[col]] and not sr[c[col]]:
                sr[c[col]] = vr[c[col]]
            elif vr[c[col]] and sr[c[col]] != vr[c[col]]:
                skipped.append((f, s, col, v))
        if plan.kind[v] == "row":
            for col in plan.union_cols:
                if col in c and col not in plan.do_not_carry.get(v, ()):
                    sr[c[col]] = _union(sr[c[col]], vr[c[col]].split("|"))
        else:
            sr[c["tier"]] = max(sr[c["tier"]], vr[c["tier"]], key=_rank)
            sr[c["source_ids"]] = ";".join(_uniq(sr[c["source_ids"]].split(";")
                                                 + vr[c["source_ids"]].split(";")))
        parts = [sr[c["notes"]].strip()]
        if v in plan.carry and vr[c["notes"]].strip():
            parts.append("[from %s] %s" % (v, vr[c["notes"]].strip()))
        line = plan.provenance[v]
        if line not in lines_in.setdefault((f, s), set()):
            lines_in[(f, s)].add(line)
            parts.append(line)
        sr[c["notes"]] = " ".join(p for p in parts if p)
    for s, cmap in plan.union_add.items():
        f = plan.file_of[s]
        for col, vals in cmap.items():
            rows[f][s][cols[f][col]] = _union(rows[f][s][cols[f][col]], list(vals))
    unentried = []
    for (f, s) in plan.victims_of:
        if f in ROW_FILES and ATTR_PROVENANCE in cols[f]:
            rows[f][s][cols[f][ATTR_PROVENANCE]], miss = _attr_carry(plan, crow, cols, f, s)
            unentried += miss

    mapping, rx = plan.survivor_of, plan.rx
    report = {"dropped": {}, "added": {}, "touched_edges": {}, "fills_skipped": skipped,
              "history_kept": [], "updated": {}, "attr_unentried": unentried}
    for e in (getattr(plan, "update", None) or {}):
        report["updated"].setdefault(plan.update_file[e], []).append(e)
    for f in FILES:
        ic, c = cols[f][ID_COL[f]], cols[f]
        gone = [r[ic] for r in res[f][1:] if plan.file_of.get(r[ic]) == f and r[ic] in mapping]
        if gone:
            report["dropped"][f] = gone
        res[f] = [res[f][0]] + [r for r in res[f][1:] if r[ic] not in gone]
        for r in res[f][1:]:
            own = set(plan.victims_of.get((f, r[ic]), ()))
            for col in POINTER_COLS:
                if col in c:
                    r[c[col]] = remap_pointer(col, r[c[col]], rx, mapping)
            if "notes" in c:
                r[c["notes"]] = remap_notes(r[c["notes"]], rx, mapping, keep=own)
                for s0, e0 in prov_spans(r[c["notes"]]):
                    for v in sorted(_refs(r[c["notes"]][s0:e0], rx, False) - own):
                        report["history_kept"].append((f, r[ic], v))
        if f in EDGE_FILES:
            t = [r[ic] for r in res[f][1:] if (r[c["source"]], r[c["target"]]) !=
                 (crow[f][r[ic]][c["source"]], crow[f][r[ic]][c["target"]])]
            if t:
                report["touched_edges"][f] = t
        if plan.add_rows.get(f):
            res[f] += [list(r) for r in plan.add_rows[f]]
            report["added"][f] = [r[ic] for r in plan.add_rows[f]]
    changes = _changes(canon, res)
    report["cells_changed"] = len(changes)
    return res, changes, report


def _changes(canon, res):
    out = []
    for f in FILES:
        ic = canon[f][0].index(ID_COL[f])
        before = {r[ic]: r for r in canon[f][1:]}
        for r in res[f][1:]:
            b = before.get(r[ic])
            if b is None:
                continue
            out += [(f, r[ic], col, b[i], r[i]) for i, col in enumerate(res[f][0]) if b[i] != r[i]]
    return out


# --------------------------------------------------------------------------- verify

def verify_merge(canon, result, plan, expected_deltas):
    """Every assertion the merge owes, over (canon, result). Returns error strings; [] is valid.
    Pure. Run before the write on the built result and after it on the re-read files."""
    errs = []
    missing = [n for n in FILES if n not in (expected_deltas or {})]
    unknown = [n for n in (expected_deltas or {}) if n not in FILES]
    if missing or unknown:
        return ["expected_deltas must name exactly the five canonical files (missing %s%s)"
                % (", ".join(missing) or "none", (", unknown " + ", ".join(unknown)) if unknown else "")]
    crow, cols = _index(canon)
    rx, mapping = plan.rx, plan.survivor_of
    for f in FILES:
        if not result.get(f) or result[f][0] != canon[f][0]:
            errs.append("%s: header changed or file empty" % f)
            continue
        d = len(result[f]) - len(canon[f])
        if d != expected_deltas[f]:
            errs.append("%s: delta %+d != expected %+d" % (f, d, expected_deltas[f]))
        ic = cols[f][ID_COL[f]]
        kept = [r[ic] for r in canon[f][1:] if not (plan.file_of.get(r[ic]) == f and r[ic] in mapping)]
        adds = plan.add_rows.get(f, [])
        if [r[ic] for r in result[f][1:]] != kept + [r[ic] for r in adds]:
            errs.append("%s: rows not preserved in order (every non-victim row, then the added rows)" % f)
        elif result[f][len(kept) + 1:] != adds:
            errs.append("%s: added rows differ from the plan's" % f)
    if errs:
        return errs

    survivors = {(plan.file_of[s], s) for s in mapping.values()}
    for f in FILES:
        c = cols[f]
        ic = c[ID_COL[f]]
        n_kept = len(result[f]) - 1 - len(plan.add_rows.get(f, []))
        for a in result[f][1:n_kept + 1]:
            rid = a[ic]
            b = crow[f][rid]
            own = plan.victims_of.get((f, rid), [])
            role = "third" if (f, rid) not in survivors else ("edge" if f in EDGE_FILES else "row")
            fillc = {}
            for v in own:
                mode, cmap = plan.fills.get(v, ("copy", {}))
                for col, val in cmap.items():
                    fillc.setdefault(col, []).append(val if mode == "set" else crow[f][v][c[col]])
            unionc = set()
            if role == "row":
                unionc = {col for col in plan.union_cols if col in c}
                unionc |= set(plan.union_add.get(rid, {}))
            for i, col in enumerate(canon[f][0]):
                if a[i] == b[i]:
                    continue
                where = "%s %s.%s" % (f, rid, col)
                if role == "third":
                    upd = _updates_for(plan, f, rid)
                    if col not in upd and col not in POINTER_COLS and col != "notes":
                        errs.append("%s changed outside the allowed set" % where)
                        continue
                    want = _update_want(plan, f, rid, col, upd[col][1] if col in upd else b[i])
                    if a[i] != want:
                        errs.append("%s is %r, the plan makes it %r" % (where, a[i], want) if col in upd
                                    else "%s is not the remap of its old value" % where)
                elif col == "notes":
                    prefix = remap_notes(b[i].strip(), rx, mapping, keep=set(own))
                    if not a[i].startswith(prefix):
                        errs.append("%s: survivor notes are not append-only" % where)
                elif role == "edge" and col in ("tier", "source_ids"):
                    pass   # value checked below, changed or not
                elif role == "row" and col == ATTR_PROVENANCE:
                    pass   # the fold's carry, checked below, changed or not
                elif col in unionc:
                    old, new = set(filter(None, b[i].split("|"))), set(filter(None, a[i].split("|")))
                    src = set(plan.union_add.get(rid, {}).get(col, ()))
                    for v in own:
                        if col in plan.union_cols and col not in plan.do_not_carry.get(v, ()):
                            src |= set(filter(None, crow[f][v][i].split("|")))
                    if not old <= new:
                        errs.append("%s dropped a prior token" % where)
                    if new - old - src:
                        errs.append("%s gained tokens from nowhere: %s" % (where, sorted(new - old - src)))
                elif col in fillc:
                    if b[i]:
                        errs.append("%s was populated; a fill writes only an empty cell" % where)
                    elif a[i] not in fillc[col]:
                        errs.append("%s is not a value the plan fills" % where)
                elif col in POINTER_COLS:
                    if a[i] != remap_pointer(col, b[i], rx, mapping):
                        errs.append("%s is not the remap of its old value" % where)
                else:
                    errs.append("%s changed outside the allowed set" % where)

    # completeness: what the plan folds into a survivor is THERE, including where the survivor's
    # cell would read as unchanged (a dedup that never took the victim's source ids, a tier never
    # raised, a fill never made, a union never done)
    rres, _ = _index(result)
    for (f, s), vs in plan.victims_of.items():
        c, sb, sa = cols[f], crow[f][s], rres[f].get(s)
        if sa is None:
            continue   # the provenance check below names it
        if f in EDGE_FILES:
            want = max([sb[c["tier"]]] + [crow[f][v][c["tier"]] for v in vs], key=_rank)
            if sa[c["tier"]] != want:
                errs.append("%s %s.tier is %r, not the pair's maximum %r" % (f, s, sa[c["tier"]], want))
            toks = sb[c["source_ids"]].split(";") + [t for v in vs for t in crow[f][v][c["source_ids"]].split(";")]
            if sa[c["source_ids"]] != remap_pointer("source_ids", ";".join(_uniq(toks)), rx, mapping):
                errs.append("%s %s.source_ids is not the union of the pair's source ids" % (f, s))
        else:
            for col in plan.union_cols:
                if col not in c:
                    continue
                have = set(sa[c[col]].split("|"))
                need = {t for v in vs if col not in plan.do_not_carry.get(v, ())
                        for t in crow[f][v][c[col]].split("|") if t}
                if need - have:
                    errs.append("%s %s.%s is missing victim token(s) %s" % (f, s, col, sorted(need - have)))
            for col, vals in plan.union_add.get(s, {}).items():
                if set(filter(None, vals)) - set(sa[c[col]].split("|")):
                    errs.append("%s %s.%s is missing the plan's added value(s)" % (f, s, col))
            if ATTR_PROVENANCE in c:
                want, _ = _attr_carry(plan, crow, cols, f, s)
                if sa[c[ATTR_PROVENANCE]] != want:
                    errs.append("%s %s.%s is %r, the fold carries %r"
                                % (f, s, ATTR_PROVENANCE, sa[c[ATTR_PROVENANCE]], want))
        want_fill = {}
        for v in vs:
            mode, cmap = plan.fills.get(v, ("copy", {}))
            for col, val in cmap.items():
                cur = want_fill.get(col, sb[c[col]])
                vv = val if mode == "set" else crow[f][v][c[col]]
                if mode == "set" or (vv and not cur):
                    want_fill[col] = vv
        for col, val in want_fill.items():
            if col in POINTER_COLS:
                val = remap_pointer(col, val, rx, mapping)
            if sa[c[col]] != val:
                errs.append("%s %s.%s is %r, the plan fills %r" % (f, s, col, sa[c[col]], val))

    # updates: every planned cell holds its after (remapped where the merge reaches it), changed or not
    for e, cmap in (getattr(plan, "update", None) or {}).items():
        f = plan.update_file[e]
        a = rres[f].get(e)
        if a is None:
            errs.append("update: %s is missing from the result" % e)
            continue
        for col, (_before, after) in cmap.items():
            want = _update_want(plan, f, e, col, after)
            if a[cols[f][col]] != want:
                errs.append("update: %s %s.%s is %r, the plan makes it %r" % (f, e, col, a[cols[f][col]], want))

    # do-not-carry: the victim's value never reaches a non-notes survivor cell it was not in
    for v, dcols in plan.do_not_carry.items():
        f, s = plan.file_of[v], mapping[v]
        sb, sa = crow[f][s], rres[f].get(s)
        if sa is None:
            continue
        for col in dcols:
            val = crow[f][v][cols[f][col]].strip()
            if not val:
                continue
            pat = re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(val))
            for i, cc in enumerate(canon[f][0]):
                if cc != "notes" and pat.search(sa[i]) and not pat.search(sb[i]):
                    errs.append("do-not-carry: %s's %s %r reached %s.%s" % (v, col, val, s, cc))

    # residual: zero victim references outside survivor notes and provenance segments
    for f in FILES:
        c = cols[f]
        ic = c[ID_COL[f]]
        add_ids = {r[ic] for r in plan.add_rows.get(f, [])}
        for r in result[f][1:]:
            own = set(plan.victims_of.get((f, r[ic]), ()))
            for col, i in c.items():
                if i == ic:
                    continue
                if col == "notes":
                    if r[ic] in add_ids:
                        continue   # the caller's own provenance for this merge
                    found = _refs(r[i], rx, True) - own
                else:
                    found = _refs(r[i], rx, False)
                errs += ["residual: %s %s.%s still names %s" % (f, r[ic], col, v) for v in sorted(found)]

    # provenance: exactly one new [MERGED]/[DEDUP] line per victim, in its survivor's notes
    for v, s in mapping.items():
        f = plan.file_of[v]
        ni = cols[f]["notes"]
        sa = rres[f].get(s)
        if sa is None:
            errs.append("provenance: survivor %s is missing from the result" % s)
            continue
        if sa[ni].count(plan.provenance[v]) != 1:
            errs.append("provenance: %s's line appears %d times in %s's notes"
                        % (v, sa[ni].count(plan.provenance[v]), s))
        base = _seg_count(v, crow[f][s][ni]) + sum(
            _seg_count(v, crow[f][w][ni]) for w in plan.victims_of.get((f, s), ()) if w in plan.carry)
        got = _seg_count(v, sa[ni])
        if got != base + 1:
            errs.append("provenance: %s is named in %d new provenance segments of %s's notes, not 1"
                        % (v, got - base, s))

    # touched edges: no (source, target, verb) duplicate, no new self-loop
    for f in EDGE_FILES:
        c = cols[f]
        ic = c[ID_COL[f]]
        # touched = a moved endpoint or a changed verb (an update that retypes an edge in place)
        touched = {r[ic] for r in result[f][1:] if r[ic] in crow[f] and
                   (r[c["source"]], r[c["target"]], r[c[VERB_COL]]) !=
                   (crow[f][r[ic]][c["source"]], crow[f][r[ic]][c["target"]], crow[f][r[ic]][c[VERB_COL]])}
        groups = {}
        for r in result[f][1:]:
            groups.setdefault((r[c["source"]], r[c["target"]], r[c[VERB_COL]]), []).append(r[ic])
            if (r[ic] in touched and r[c["source"]] == r[c["target"]]
                    and crow[f][r[ic]][c["source"]] != crow[f][r[ic]][c["target"]]):
                errs.append("%s: touched edge %s is now a self-loop on %s" % (f, r[ic], r[c["source"]]))
        for key, members in groups.items():
            if len(members) > 1 and touched & set(members):
                errs.append("%s: touched edge(s) now duplicate (source, target, verb) %s: %s -- put "
                            "them in the edge survivor map" % (f, "/".join(key), ", ".join(members)))
    return errs


# --------------------------------------------------------------------------- manifest

def write_manifest(path, staged_sha256):
    """The check leg's staged-bytes manifest: one '<sha256>  <file>' line per canonical file."""
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        for n in FILES:
            fh.write("%s  %s\n" % (staged_sha256[n], n))


def read_manifest(path):
    out = {}
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split("  ", 1)
            out[name.strip()] = digest.strip()
    return out


def write_cell_changes(path, changes):
    """The changed cells as a CRLF CSV for review from disk."""
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\r\n")
        w.writerow(["file", "row_id", "column", "before", "after"])
        w.writerows(changes)


# --------------------------------------------------------------------------- the applier

def safe_merge(*, canon_dir, expected_deltas, stage_dir, bak_suffix, nodes=None, edges=None,
               provenance=None, fill=None, do_not_carry=None, union_cols=("alias", "topics"),
               union_add=None, carry_notes=None, add_rows=None, expect=None, update=None, apply=False,
               kickoff=None, staged_sha256=None, receipt_path=None, job_id="", branch_scan=None):
    """Plan -> build -> verify -> stage -> gate -> (optionally) write, refusing closed.

    canon_dir        directory holding the five canonical CSVs.
    expected_deltas  {file: net row delta} for ALL five files.
    stage_dir        throwaway dir the five result files are staged to and gated in.
    bak_suffix       .bak suffix per changed file; an existing .bak with it refuses the apply.
    apply            False = check (stage, gate, scan; no write); True = also write canon.
    kickoff          the signed kickoff: its Contract-Digest is verified first.
    staged_sha256    {file: sha256} or a manifest path (write_manifest) from the check leg: the
                     apply refuses unless its staged bytes are identical.
    receipt_path     on a successful apply, the receipt tools/commit_canon.py --receipt validates.
    branch_scan      injectable (tests); the default fetches origin and scans off-HEAD branches.
    The plan arguments are plan_merge's (see the module docstring).

    Returns MergeResult(ok, gate_green, applied, errors, staged_sha256, changes, report)."""
    if kickoff is not None:
        try:
            contract_digest.verify_kickoff(kickoff)
        except contract_digest.ContractDigestError as e:
            raise SafeMergeRefused("contract digest verify failed: %s" % e)
    canon_dir, stage_dir = pathlib.Path(canon_dir), pathlib.Path(stage_dir)
    canon = {n: read_rows(canon_dir / n) for n in FILES}
    raw = {n: (canon_dir / n).read_bytes() for n in FILES}
    plan = plan_merge(canon, nodes=nodes, edges=edges, provenance=provenance, fill=fill,
                      do_not_carry=do_not_carry, union_cols=union_cols, union_add=union_add,
                      carry_notes=carry_notes, add_rows=add_rows, expect=expect, update=update)
    result, changes, report = build_merge(canon, plan)
    errs = verify_merge(canon, result, plan, expected_deltas)
    if errs:
        raise SafeMergeRefused("; ".join(errs))
    changed = [n for n in FILES if result[n] != canon[n]]
    for n in changed:
        if serialize(canon[n]) != raw[n]:
            raise SafeMergeRefused(
                "%s does not round-trip byte-identical through csv (line endings or quoting differ "
                "from csv.writer CRLF); a write would rewrite rows the merge never touched. Normalize "
                "the file in its own gated pass first" % n)

    g = stage_and_gate(canon_dir, result, stage_dir)
    if not g.green:
        raise SafeMergeRefused("staged result is gate.py-RED: %s" % "; ".join(g.failures))
    staged = {n: _sha((stage_dir / n).read_bytes()) for n in FILES}
    if staged_sha256 is not None:
        want = staged_sha256 if isinstance(staged_sha256, dict) else read_manifest(staged_sha256)
        moved = [n for n in FILES if want.get(n) != staged[n]]
        if moved:
            raise SafeMergeRefused("the result differs from what the check staged for %s (canon "
                                   "moved since the check?); re-run the check and review"
                                   % ", ".join(moved))

    new_ids = {}
    for f, rs in plan.add_rows.items():
        ic = canon[f][0].index(ID_COL[f])
        new_ids[f] = {r[ic] for r in rs}
    try:
        scan_branches(canon_dir, new_ids, branch_scan)
    except SafeApplyRefused as e:   # one exception type for the caller to branch on
        raise SafeMergeRefused(str(e))

    if not apply:
        return MergeResult(True, True, False, [], staged, changes, report)

    # apply: refuse the packaged graph; refuse to overwrite a .bak; refuse if canon moved since it was read
    try:
        refuse_packaged_canon(canon_dir)
    except SafeApplyRefused as e:
        raise SafeMergeRefused(str(e))
    held = [n for n in changed if (canon_dir / (n + bak_suffix)).exists()]
    if held:
        raise SafeMergeRefused("a .bak with suffix %s already exists for %s; a .bak is never "
                               "overwritten -- choose a new suffix" % (bak_suffix, ", ".join(held)))
    moved = [n for n in FILES if (canon_dir / n).read_bytes() != raw[n]]
    if moved:
        raise SafeMergeRefused("canon moved since it was read: %s" % ", ".join(moved))
    baked, problems = [], []
    try:
        for n in changed:
            write_bak(canon_dir / n, bak_suffix)
            baked.append(n)
        for n in changed:
            write_rows(canon_dir / n, result[n])
        back = {n: read_rows(canon_dir / n) for n in FILES}
        problems += ["%s re-read differs from the result" % n for n in FILES if back[n] != result[n]]
        if not problems:
            problems += verify_merge(canon, back, plan, expected_deltas)
        problems += ["%s on disk differs from the staged bytes" % n for n in changed
                     if _sha((canon_dir / n).read_bytes()) != staged[n]]
    except Exception as e:  # restore, then refuse; nothing half-written survives
        for n in baked:
            revert(canon_dir / n, bak_suffix)
        raise SafeMergeRefused("write failed (%s: %s); restored %s from %s"
                               % (e.__class__.__name__, e, ", ".join(baked) or "nothing", bak_suffix))
    if problems:
        for n in baked:
            revert(canon_dir / n, bak_suffix)
        raise SafeMergeRefused("ON-DISK MISMATCH after the write (%s); every changed file restored "
                               "byte-identical from its %s" % ("; ".join(problems[:5]), bak_suffix))

    if receipt_path:
        write_receipt(
            receipt_path, canon_dir, job_id=job_id, bak_suffix=bak_suffix,
            counts={n: (len(canon[n]), len(result[n]), len(result[n]) - len(canon[n])) for n in FILES},
            extra={"mode": "merge" if plan.survivor_of or plan.add_rows or not plan.update else "update",
                   "update": {e: {c: list(p) for c, p in cm.items()} for e, cm in plan.update.items()},
                   "merge": {"nodes": {v: s for v, s in plan.survivor_of.items() if plan.kind[v] == "row"},
                             "edges": {v: s for v, s in plan.survivor_of.items() if plan.kind[v] == "edge"},
                             "dropped": report["dropped"], "added": report["added"],
                             "cells_changed": report["cells_changed"], "staged_sha256": staged}})
    return MergeResult(True, True, True, [], staged, changes, report)
