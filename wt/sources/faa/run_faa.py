"""FAA aircraft registry driver: hold the releasable database with its hash, look up
N-numbers, and screen owner names. Lead-emit-only: NO canon write, NO merge (an owner of record
is often a vehicle; the reviewer and the ER procedure own identity). Operator guide:
docs/sources/FAA_README.md.

Modes:
  --probe                       egress + shape + known-answer probe; no staging.
  --pull                        download the ZIP to work/faa/<date>/ with a listing row
                                (name, bytes, sha256; method M2) and the counts digest.
  --lookup N123AB [N456CD ...]  records for N-numbers -> lookups.csv (a missing N-number is a
                                `none` row bounded by the file's date, never an absence).
  --owners <names.csv>          screen owner names (columns: label, name) -> owner_screen.csv.
  --zip <path>                  use a held ZIP instead of downloading (any mode).
  --from-raw <dir>              replay a raw cache (no egress).
  --resolve-demo                the frozen fixture ZIP -> work/faa/resolve_demo.

A file that is not the expected shape is a SchemaMismatch STOP (exit 2); an egress or policy
block is an EGRESS-STOP (exit 3).
"""
import argparse
import csv
import hashlib
import json
import pathlib
import sys
from datetime import date

from wt import paths
from wt.sources._base.listing import write_listing
from wt.sources._base.rawcache import (EgressBlocked, SchemaMismatch, cache_fetch,
                                       write_raw_cache)
from wt.sources._base.searchlog import SearchLog
from wt.sources.faa import faa_parse as fp
from wt.sources.faa.faa_client import FAAClient

OUTDIR = paths.WORK / "faa"
FIXTURE_RAW = paths.ROOT / "tests" / "fixtures" / "faa" / "raw"
SOURCE = "faa"
# Known answer, read in the live MASTER.txt of 2026-09-30: N11 (serial LJ-1964) is registered to
# the Federal Aviation Administration itself. N1, the first choice, has no MASTER row: it is a
# reserved N-number (RESERVED.txt, the FAA's flight program office). Override with --probe-n /
# --probe-name.
PROBE_N = "N11"
PROBE_NAME = "FEDERAL AVIATION ADMINISTRATION"
LOOKUP_COLS = ["query", "match"] + fp.RECORD_COLS
SCREEN_COLS = ["label", "query", "match"] + fp.RECORD_COLS


def _write_csv(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})


def load_names(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows or "name" not in rows[0]:
        raise SystemExit("names file needs a header with a `name` column (and optionally `label`)")
    return [((r.get("label") or r["name"]).strip(), r["name"].strip()) for r in rows
            if (r.get("name") or "").strip()]


def hold(zip_bytes, outdir, today, url):
    """Write the ZIP under outdir with a listing row; return the parsed records."""
    outdir.mkdir(parents=True, exist_ok=True)
    fname = "ReleasableAircraft_%s.zip" % today
    (outdir / fname).write_bytes(zip_bytes)
    digest = hashlib.sha256(zip_bytes).hexdigest()
    write_listing(outdir / ("listing_%s.csv" % today),
                  [{"name": fname, "url": url, "bytes": len(zip_bytes), "sha256": digest,
                    "date": today, "type": "zip", "container": "FAA releasable aircraft database"}])
    records = fp.parse_registry(fp.read_members(zip_bytes))
    counts = {"records": len(records), "by_registrant_type": {}, "by_vehicle_hint": {}}
    for r in records:
        counts["by_registrant_type"][r["registrant_type"]] = \
            counts["by_registrant_type"].get(r["registrant_type"], 0) + 1
        h = r["vehicle_hint"] or "none"
        counts["by_vehicle_hint"][h] = counts["by_vehicle_hint"].get(h, 0) + 1
    (outdir / "counts.json").write_text(json.dumps(counts, indent=1, sort_keys=True), encoding="utf-8")
    return records, digest


def stage_lookups(records, n_numbers, outdir, log=None):
    rows = []
    for key, rec in fp.lookup(records, n_numbers):
        row = {"query": key, "match": "record" if rec else "none"}
        if rec:
            row.update(rec)
        rows.append(row)
        if log is not None:
            log.record(SOURCE, "n-number %s" % key, n_results=1 if rec else 0,
                       reviewed=[(key, "the full document")] if rec else None)
    _write_csv(outdir / "lookups.csv", rows, LOOKUP_COLS)
    return rows


def stage_owner_screen(records, names, outdir, log=None):
    rows = fp.screen_owners(names, records)
    if log is not None:
        for label, name in names:
            hits = [r for r in rows if r["label"] == label and r["match"] != "none"]
            log.record(SOURCE, "owner %s" % name, n_results=len(hits),
                       note="; ".join(sorted({r["match"] for r in hits})) if hits else
                       "no exact, joined or token match on the registrant or other-names fields")
    _write_csv(outdir / "owner_screen.csv", rows, SCREEN_COLS)
    return rows


def _digest(outdir, records, digest, lookups=None, screen=None):
    lines = ["# FAA registry, held", "",
             "records: %d; ZIP sha256 %s" % (len(records), digest),
             "A registrant of record is often a vehicle (LLC, trustee, manager): vehicle_hint marks "
             "it; the principal is resolved through the state registries, never assumed."]
    if lookups is not None:
        lines += ["", "lookups: %d (%d found) -> lookups.csv"
                  % (len(lookups), sum(1 for r in lookups if r["match"] == "record"))]
    if screen is not None:
        by = {}
        for r in screen:
            by[r["match"]] = by.get(r["match"], 0) + 1
        lines += ["", "owner screen: %d rows; %s -> owner_screen.csv"
                  % (len(screen), json.dumps(by, sort_keys=True))]
    (outdir / "RUN_DIGEST.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="FAA registry driver (lead-emit-only).")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--probe-n", default=PROBE_N)
    ap.add_argument("--probe-name", default=PROBE_NAME)
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--lookup", nargs="+", metavar="N-NUMBER")
    ap.add_argument("--owners", metavar="NAMES_CSV")
    ap.add_argument("--zip", metavar="PATH", help="a held ZIP instead of a download")
    ap.add_argument("--from-raw", metavar="DIR")
    ap.add_argument("--fetch-only", action="store_true", help="also persist the raw cache")
    ap.add_argument("--resolve-demo", action="store_true")
    ap.add_argument("--outdir", default=str(OUTDIR))
    args = ap.parse_args(argv)
    today = date.today().isoformat()
    root = pathlib.Path(args.outdir)

    if args.resolve_demo:
        client = FAAClient(fetch=cache_fetch(FIXTURE_RAW), min_interval=0, sleep=lambda s: None)
        out = root / "resolve_demo"
        try:
            records, digest = hold(client.registry_zip(), out, today, client.url)
            log = SearchLog(out / "search_log.csv")
            lookups = stage_lookups(records, [PROBE_N, "N999ZZ"], out, log)
            screen = stage_owner_screen(records, load_names(FIXTURE_RAW.parent / "names_fixture.csv"),
                                        out, log)
        except SchemaMismatch as e:
            print("SCHEMA-MISMATCH STOP:", e)
            return 2
        _digest(out, records, digest, lookups, screen)
        print("resolve-demo staged PARTIAL to %s: %d records, %d lookups, %d screen rows"
              % (out, len(records), len(lookups), len(screen)))
        return 0

    if args.from_raw:
        client = FAAClient(fetch=cache_fetch(args.from_raw), min_interval=0, sleep=lambda s: None)
    else:
        client = FAAClient()

    try:
        if args.zip:
            zip_bytes, url = pathlib.Path(args.zip).read_bytes(), "file:" + args.zip
        else:
            zip_bytes, url = client.registry_zip(), client.url
        if args.probe:
            records = fp.parse_registry(fp.read_members(zip_bytes))
            key, rec = fp.lookup(records, [args.probe_n])[0]
            hit = bool(rec) and args.probe_name.upper() in rec["name"].upper()
            print("probe: %d records (%d bytes); %s -> %s; known answer %s"
                  % (len(records), len(zip_bytes), key, rec["name"] if rec else "none",
                     "HIT" if hit else "MISS"))
            return 0 if hit else 2
        if not (args.pull or args.lookup or args.owners):
            ap.error("one of --probe, --pull, --lookup, --owners, --resolve-demo")
        out = root / today
        records, digest = hold(zip_bytes, out, today, url)
        log = SearchLog(out / "search_log.csv")
        lookups = stage_lookups(records, args.lookup, out, log) if args.lookup else None
        screen = stage_owner_screen(records, load_names(args.owners), out, log) if args.owners else None
        _digest(out, records, digest, lookups, screen)
        if args.fetch_only and not args.from_raw and not args.zip:
            index, _ = write_raw_cache(client.raw, out / "raw")
            print("raw cache: %d files under %s" % (len(index), out / "raw"))
        print("held %d records under %s%s%s" % (
            len(records), out,
            "; %d lookups" % len(lookups) if lookups else "",
            "; %d screen rows" % len(screen) if screen else ""))
    except EgressBlocked as e:
        print("EGRESS-STOP:", e)
        print("registry.faa.gov is not reachable from this lane. Report the blocked host; do not "
              "route around it. Download on a local machine, then run here with --zip.")
        return 3
    except SchemaMismatch as e:
        print("SCHEMA-MISMATCH STOP:", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
