#!/usr/bin/env python3
"""Fill canon `idNumber` from a job's key table, with the tie in `id_provenance`.

National ID numbers printed in public records go into canon on the Person they belong to, as
SCHEME:value (TR for the Turkish T.C. Kimlik No), each with an `id_provenance` entry naming how it
was tied, by which job and on what date. This tool is the owned path for that write.

Inputs:
  --keys  a job's key table: one row per printing, columns `name`, `id_number` and the record it
          is printed on (`gazette`, `gazette_file` or `record`). An empty name is a printing the
          builder could not tie to a name; it counts against every tie. Stays under the job's held/.
          An optional `tie` column records each printing's tie (a wt.graph.anchor_taxonomy.TIES
          key, e.g. registry_mirror_dated, name_search); with it the strongest recorded tie per
          number is used instead of printing_tie, and a number any other name carries holds.
  --regrade  for a value canon already holds, append a provenance entry when this corpus ties it
          more strongly than the entry recorded (printed_every above printed_majority inside decisive);
          never weaker (HOLD_REGRADE_WEAKER), never a value change.
  --column  idNumber (default; SCHEME:value) or innCode (a Russian
          person's 12-digit INN, written bare, check digits by anchor_taxonomy.valid("inn")). A run
          reads only its column's map rows: scheme RU for innCode, every other scheme for idNumber.
  --map   the ratified name-to-node map (inputs/id_number_map.csv): `name`, `node_id`, `scheme`,
          `src` (the canon Document of the record set, optional), `basis`. Mapping a printed name
          to a canon Person is an identity call: the maintainer ratifies each row; this tool never
          guesses one.

Per mapped name, every number printed beside it is graded with
wt.graph.anchor_taxonomy.printing_tie over the whole key table. A number fills when its tie is at
least corroboration and it passes the scheme's check digit. It holds (no write, reported) when the
check digit fails, when two different numbers qualify, or when canon already carries a different
value. A minority printing never fills. Names in the key table with no map row are reported as
NOT_IN_MAP: the people a mint job keys with their number.

DEFAULT = dry run: writes id_fill/<JOB>/ under work (staged nodes, report.csv with no number in it,
MANIFEST.json) and no canon. `--apply` writes canon from the staged bytes only when canon still
hashes to the manifest's base, on the maintainer's explicit go, with a .bak and a safe-apply-shaped
receipt for tools/commit_canon.py. ASCII-only stdout; CRLF-safe IO.
"""
import argparse
import csv
import hashlib
import json
import pathlib
import sys
from datetime import date as _date
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wt import paths  # noqa
from wt.graph import anchor_taxonomy as at  # noqa
from wt.graph import near_miss as nm  # noqa
from wt.security import gate  # noqa
from wt.security import safe_apply as sa  # noqa

RECORD_COLS = ("gazette", "gazette_file", "record")
FILL_COLUMNS = ("idNumber", "innCode")


def out(s):
    sys.stdout.write(str(s).encode("ascii", "replace").decode("ascii") + "\n")


def read_keys(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rec = next((r[c] for c in RECORD_COLS if r.get(c)), "")
            if not (r.get("id_number") and rec):
                raise SystemExit("refuse: key row without id_number and record: %r" % r.get("name"))
            # an empty name is an unattributed printing: it names no one and counts against every tie
            # a number printed in another script's digits is the same number, and canon holds it in ASCII
            row = ((r.get("name") or "").strip(), rec.strip(), at.ascii_form(r["id_number"]).strip())
            if "tie" in r:
                tie = (r["tie"] or "").strip()
                if tie not in at.TIES or tie == at.CANON_COLUMN:
                    raise SystemExit("refuse: key row %r has unknown tie %r" % (r.get("name"), tie))
                row += (tie,)
            rows.append(row)
    return rows


# --regrade order: the taxonomy's strength, then, inside decisive, printed_every above printed_majority (no other
# name carries the number vs one printing beside one other name)
RANK = {t: (s, {"printed_every": 2, "printed_majority": 1}.get(t, 0)) for t, s in at.TIES.items()}


def _valid(column, scheme, num):
    if column == "innCode":
        return len(num) == 12 and at.valid("inn", "", num)
    return at.valid("idnumber", scheme, num)


def _tie(keys, printings, name, num):
    """(tie, carried_by_another_name) for one number beside one name. Recorded ties (4-tuple key rows) give
    the strongest recorded; otherwise printing_tie over every printing."""
    recorded = [k[3] for k in keys if len(k) > 3 and k[0] == name and k[2] == num]
    if not recorded:
        return at.printing_tie(printings, name, num), False
    others = any(k[0] and k[0] != name and k[2] == num for k in keys)
    return max(recorded, key=lambda t: at.TIES[t]), others


def read_map(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [(r["name"].strip(), r["node_id"].strip(), (r.get("scheme") or "").strip().upper(),
                 (r.get("src") or "").strip()) for r in csv.DictReader(f)]


def plan(rows, keys, mapping, job, date, column="idNumber", regrade=False):
    """(new_rows, report) from canon rows (header first), key rows (name, record, number[, tie]) and
    map rows (name, node_id, scheme, src), filling `column` (idNumber or innCode). With regrade, a
    value canon already holds gains a new provenance entry when this corpus ties it more strongly than
    the entry recorded (REGRADE); a weaker tie holds (HOLD_REGRADE_WEAKER). Pure; writes nothing."""
    if column not in FILL_COLUMNS:
        raise SystemExit("refuse: --column must be one of %s, not %r" % (", ".join(FILL_COLUMNS), column))
    hdr = rows[0]
    for c in (column, "id_provenance", "schema"):
        if c not in hdr:
            raise SystemExit("refuse: nodes_v2 has no %s column (run the migration)" % c)
    ix = {c: i for i, c in enumerate(hdr)}
    where = {r[0]: i for i, r in enumerate(rows) if i}
    new = [list(r) for r in rows]
    printings = [(k[0], k[2], k[1]) for k in keys]
    mapped = {}
    for name, nid, scheme, src in mapping:
        if nid not in where:
            raise SystemExit("refuse: map row %r -> %s: node not in canon" % (name, nid))
        if rows[where[nid]][ix["schema"]] != "Person":
            raise SystemExit("refuse: map row %r -> %s: not a Person" % (name, nid))
        if not scheme:
            raise SystemExit("refuse: map row %r has no scheme" % name)
        if (scheme == "RU") != (column == "innCode"):
            continue  # a run reads only its own column's rows: RU (an INN) for innCode, the rest for idNumber
        mapped[name] = (nid, scheme, src)
    report = []
    for name in sorted(({k[0] for k in keys} - {""}) | set(mapped)):
        if name not in mapped:
            report.append({"name": name, "node_id": "", "tie": "", "decision": "NOT_IN_MAP"})
            continue
        nid, scheme, src = mapped[name]
        cands, bad, shared = [], False, False
        for num in sorted({k[2] for k in keys if k[0] == name}):
            tie, others = _tie(keys, printings, name, num)
            if at.TIES[tie] < at.CORROBORATION:
                continue
            if not _valid(column, scheme, num):
                bad = True
                continue
            if others:
                shared = True
                continue
            cands.append((num, tie))
        row = new[where[nid]]
        have = row[ix[column]]
        rep = {"name": name, "node_id": nid, "tie": cands[0][1] if len(cands) == 1 else ""}
        if shared and not cands:
            rep["decision"] = "HOLD_TWO_NAMES"
        elif bad and not cands:
            rep["decision"] = "HOLD_CHECK_DIGIT"
        elif len(cands) > 1:
            rep["decision"] = "HOLD_TWO_NUMBERS"
        elif not cands:
            rep["decision"] = "NO_QUALIFYING_PRINTING"
        else:
            value = cands[0][0] if column == "innCode" else "%s:%s" % (scheme, cands[0][0])
            entry = "%s:%s tie=%s job=%s date=%s" % (column, value, cands[0][1], job, date)
            if src:
                entry += " src=%s" % src
            prov = row[ix["id_provenance"]]
            if have == value:
                rep["decision"] = "PRESENT"
                if regrade:
                    was = at.parse_provenance(prov).get((column, value))
                    was_rank = RANK[was.tie] if was else RANK[at.CANON_COLUMN]
                    if RANK[cands[0][1]] > was_rank:
                        row[ix["id_provenance"]] = (prov + "; " + entry) if prov else entry
                        rep["decision"] = "REGRADE"
                    elif RANK[cands[0][1]] < was_rank:
                        rep["decision"] = "HOLD_REGRADE_WEAKER"
            elif have:
                rep["decision"] = "HOLD_CANON_DIFFERS"
            else:
                row[ix[column]] = value
                row[ix["id_provenance"]] = (prov + "; " + entry) if prov else entry
                rep["decision"] = "FILL"
        report.append(rep)
    return new, report


def gates(old, new, column="idNumber"):
    """Error strings (empty == green)."""
    if old[0] != new[0] or [r[0] for r in old] != [r[0] for r in new]:
        return ["header, row count or id order changed"]
    hdr = old[0]
    ix = {c: i for i, c in enumerate(hdr)}
    cols = (column, "id_provenance")
    errs = []
    for a, b in zip(old[1:], new[1:]):
        if a == b:
            continue
        nid = a[0]
        for i, col in enumerate(hdr):
            if a[i] != b[i] and col not in cols:
                errs.append("%s: column %s changed" % (nid, col))
        if a[ix[column]] and a[ix[column]] != b[ix[column]]:
            errs.append("%s: a populated %s was overwritten" % (nid, column))
        if not b[ix["id_provenance"]].startswith(a[ix["id_provenance"]]):
            errs.append("%s: id_provenance not kept as a prefix" % nid)
        try:
            prov = at.parse_provenance(b[ix["id_provenance"]])
        except ValueError as e:
            errs.append("%s: %s" % (nid, e))
            continue
        if (column, b[ix[column]]) not in prov:
            errs.append("%s: %s has no id_provenance entry" % (nid, column))
        da, db = dict(zip(hdr, a)), dict(zip(hdr, b))
        gained = nm._node_id_tokens(db, "Person") - nm._node_id_tokens(da, "Person")
        want = nm._node_id_tokens({column: b[ix[column]]}, "Person") if a[ix[column]] != b[ix[column]] else set()
        if gained != want:  # a fill gains exactly its value; a regrade (provenance only) gains nothing
            errs.append("%s: near-miss index did not gain exactly the new %s" % (nid, column))
    return errs


def _sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keys", required=True)
    ap.add_argument("--map", default=str(paths.ROOT / "inputs" / "id_number_map.csv"))
    ap.add_argument("--job", required=True)
    ap.add_argument("--date", default=_date.today().isoformat())
    ap.add_argument("--column", default="idNumber", choices=FILL_COLUMNS)
    ap.add_argument("--regrade", action="store_true",
                    help="record a stronger tie on values canon already holds (provenance only)")
    ap.add_argument("--apply", action="store_true", help="write canon (the maintainer's explicit go only)")
    a = ap.parse_args(argv)
    outdir = paths.WORK / "id_fill" / a.job
    staged, manifest_p = outdir / "staged" / "nodes_v2.csv", outdir / "MANIFEST.json"
    cur = sa.read_rows(paths.NODES)
    new, report = plan(cur, read_keys(a.keys), read_map(a.map), a.job, a.date, column=a.column,
                       regrade=a.regrade)
    errs = gates(cur, new, column=a.column)
    if errs:
        for e in errs[:40]:
            out("GATE FAIL " + e)
        raise SystemExit("refuse: %d gate failures; nothing written" % len(errs))
    fills = [r for r in report if r["decision"] in ("FILL", "REGRADE")]  # every row this run writes
    if not a.apply:
        res = sa.stage_and_gate(paths.DATA, {"nodes_v2.csv": new}, outdir / "staged_gate")
        if not res.green:
            raise SystemExit("refuse: staged result gate-RED: %s" % "; ".join(res.failures))
        sa.write_rows(staged, new)
        with open(outdir / "report.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["name", "node_id", "tie", "decision"], lineterminator="\n")
            w.writeheader()
            w.writerows(report)
        manifest_p.write_text(json.dumps({
            "job_id": a.job, "base_sha256": _sha(paths.NODES), "staged_sha256": _sha(staged),
            "fills": sum(r["decision"] == "FILL" for r in report),
            "regrades": sum(r["decision"] == "REGRADE" for r in report),
            "column": a.column, "gate": "GREEN"}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        for r in report:
            out("%-40s %-7s %-18s %s" % (r["name"], r["node_id"], r["tie"], r["decision"]))
        out("STAGED (no canon write): %d write(s), %d fill(s) and %d regrade(s); report %s"
            % (len(fills), sum(r["decision"] == "FILL" for r in report),
               sum(r["decision"] == "REGRADE" for r in report), outdir / "report.csv"))
        return 0
    m = json.loads(manifest_p.read_text(encoding="utf-8"))
    if _sha(paths.NODES) != m["base_sha256"]:
        raise SystemExit("refuse: canon moved since staging; re-stage")
    tmp = outdir / "rederived" / "nodes_v2.csv"
    sa.write_rows(tmp, new)
    if _sha(tmp) != m["staged_sha256"] or _sha(staged) != m["staged_sha256"]:
        raise SystemExit("refuse: re-derived or staged bytes differ from the manifest; re-stage")
    if not fills:
        raise SystemExit("refuse: nothing to fill")
    bak = ".bak.id_fill_" + a.job.lower()
    sa.write_bak(paths.NODES, bak)
    sa.write_rows(paths.NODES, new)
    if not gate.run_checks(gate.load(str(paths.DATA))).green:
        sa.revert(paths.NODES, bak)
        raise SystemExit("refuse: live gate RED after write; reverted")
    receipt = {"job_id": a.job, "ts": datetime.now().isoformat(timespec="seconds"), "applied": True,
               "gate": "GREEN", "bak_suffix": bak, "tier_a_changes": [],
               "files": {"nodes_v2.csv": {"rows_before": len(cur), "rows_after": len(new), "delta": 0,
                                          "sha256_after": _sha(paths.NODES)}}}
    (outdir / "receipt.json").write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n",
                                         encoding="utf-8")
    out("APPLIED: %d fill(s); receipt %s" % (len(fills), outdir / "receipt.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
