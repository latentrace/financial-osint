"""Sanctions-list driver: download the OFAC SDN and consolidated lists and the Consolidated
Screening List at their custodians, hold them with hashes, and screen names against them.
Lead-emit-only: NO canon write, NO merge, NO tier change (a hit is staged for the reviewer, who
verifies it at the list entry). Operator guide: docs/sources/SANCTIONS_README.md.

Modes:
  --probe                      egress + shape + known-answer probe on the SDN list; no staging.
  --pull [--lists sdn,cons,csl]   download the lists to work/sanctions/<date>/, write the
                               listing (name, bytes, sha256; method M2) and the counts digest.
  --screen <names.csv>         screen a CSV (columns: label, name) against the held lists;
                               pulls first unless --from-raw or --held <dir> names files.
  --from-raw <dir>             replay a raw cache (no egress).
  --resolve-demo               replay the frozen fixture cache into work/sanctions/resolve_demo.

Every screen lands one search-log row per name. A zero is bounded by the list's as-of date and
its coverage, never a clearance. A file that is not the expected shape is a SchemaMismatch STOP
(exit 2); an egress or policy block is an EGRESS-STOP (exit 3).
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
from wt.sources.sanctions import sanctions_parse as sp
from wt.sources.sanctions.sanctions_client import (OFAC_BASE, OFAC_FILES, OFAC_SLS_BASE,
                                                   SanctionsClient)

OUTDIR = paths.WORK / "sanctions"
FIXTURE_RAW = paths.ROOT / "tests" / "fixtures" / "sanctions" / "raw"
SOURCE = "sanctions"
OFAC_BASES = {"sls": OFAC_SLS_BASE, "legacy": OFAC_BASE}
# Known answer (prior knowledge, verified on a local machine): the Islamic Revolutionary Guard
# Corps has been an SDN entry since 2007 under several programs. Override with --probe-name.
PROBE_NAME = "ISLAMIC REVOLUTIONARY GUARD CORPS"
SCREEN_COLS = ["label", "query", "match", "list", "entry", "matched_name", "sdn_type",
               "programs", "source"]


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


def pull(client, lists, outdir, today):
    """Download the named lists, hold them under outdir with a listing, return the parsed
    entries per list and the listing rows."""
    outdir.mkdir(parents=True, exist_ok=True)
    held, listing = {}, []
    for name in lists:
        if name in OFAC_FILES:
            texts = client.ofac_list(name)
            for i, text in enumerate(texts):
                fname = OFAC_FILES[name][i]
                data = text.encode("latin-1", errors="replace")
                (outdir / fname).write_bytes(data)
                listing.append({"name": fname, "url": client.ofac_url(name, i), "bytes": len(data),
                                "sha256": hashlib.sha256(data).hexdigest(), "date": today,
                                "type": "csv", "container": "OFAC %s list" % name})
            held[name] = sp.parse_ofac(*texts, list_name=name)
        elif name == "csl":
            text = client.csl()
            data = text.encode("utf-8")
            (outdir / "consolidated.csv").write_bytes(data)
            listing.append({"name": "consolidated.csv", "url": client.csl_url, "bytes": len(data),
                            "sha256": hashlib.sha256(data).hexdigest(), "date": today,
                            "type": "csv", "container": "ITA Consolidated Screening List"})
            held["csl"] = sp.parse_csl(text)
        else:
            raise SystemExit("unknown list %r; choose from sdn, cons, csl" % name)
    write_listing(outdir / ("listing_%s.csv" % today), listing)
    digest = {name: sp.counts(entries) for name, entries in held.items()}
    (outdir / "counts.json").write_text(json.dumps(digest, indent=1, sort_keys=True),
                                        encoding="utf-8")
    return held, listing


def screen_names(names, held, outdir, log=None):
    """Screen every name against every held list; stage screen_results.csv."""
    rows = []
    for list_name, entries in held.items():
        index = sp.build_index(entries)
        for r in sp.screen(names, index):
            rows.append(r)
            if log is not None and r["match"] != "none":
                log.record(SOURCE, "%s: %s" % (list_name, r["query"]), n_results=1,
                           note="%s match %s" % (r["match"], r["entry"]))
    # one 'none' row per name when no list hit it at all
    hit_labels = {r["label"] for r in rows if r["match"] != "none"}
    final = [r for r in rows if r["match"] != "none"]
    for label, name in names:
        if label not in hit_labels:
            final.append({"label": label, "query": name, "match": "none", "list": "",
                          "entry": "", "matched_name": "", "sdn_type": "", "programs": "",
                          "source": ""})
            if log is not None:
                log.record(SOURCE, "%s: %s" % (",".join(held), name), n_results=0,
                           note="no exact, alias, joined or token match on the held lists")
    final.sort(key=lambda r: (r["label"], r["match"] == "none", r["list"], r["entry"]))
    _write_csv(outdir / "screen_results.csv", final, SCREEN_COLS)
    return final


def _digest(outdir, held, results=None, lists=()):
    lines = ["# Sanctions lists, held and screened", "",
             "Lists held: %s. A hit is a lead to verify at the list entry; a none is bounded by "
             "the list's as-of date. Nothing here is an identity call." % ", ".join(lists)]
    for name, entries in held.items():
        c = sp.counts(entries)
        lines.append("- %s: %d entries; by type %s" % (name, c["entries"],
                                                       json.dumps(c["by_type"], sort_keys=True)))
    if results is not None:
        by = {}
        for r in results:
            by[r["match"]] = by.get(r["match"], 0) + 1
        lines += ["", "Screen: %d rows; %s" % (len(results), json.dumps(by, sort_keys=True)),
                  "-> screen_results.csv"]
    (outdir / "RUN_DIGEST.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sanctions-list driver (lead-emit-only).")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--probe-name", default=PROBE_NAME)
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--lists", default="sdn,cons,csl")
    ap.add_argument("--screen", metavar="NAMES_CSV")
    ap.add_argument("--from-raw", metavar="DIR")
    ap.add_argument("--fetch-only", action="store_true", help="also persist the raw cache")
    ap.add_argument("--resolve-demo", action="store_true")
    ap.add_argument("--outdir", default=str(OUTDIR))
    ap.add_argument("--ofac-base", choices=sorted(OFAC_BASES), default="sls",
                    help="sls (default; served all six files 2026-09-30) or legacy (treasury.gov)")
    args = ap.parse_args(argv)
    today = date.today().isoformat()
    root = pathlib.Path(args.outdir)
    lists = [x.strip() for x in args.lists.split(",") if x.strip()]

    if args.resolve_demo:
        client = SanctionsClient(fetch=cache_fetch(FIXTURE_RAW), min_interval=0, sleep=lambda s: None)
        out = root / "resolve_demo"
        names_path = FIXTURE_RAW.parent / "names_fixture.csv"
        try:
            held, _ = pull(client, ["sdn", "cons", "csl"], out, today)
            results = screen_names(load_names(names_path), held, out, SearchLog(out / "search_log.csv"))
        except SchemaMismatch as e:
            print("SCHEMA-MISMATCH STOP:", e)
            return 2
        _digest(out, held, results, ["sdn", "cons", "csl"])
        print("resolve-demo staged PARTIAL to %s: %s; %d screen rows"
              % (out, {k: len(v) for k, v in held.items()}, len(results)))
        return 0

    if args.from_raw:
        client = SanctionsClient(fetch=cache_fetch(args.from_raw), min_interval=0, sleep=lambda s: None,
                                 ofac_base=OFAC_BASES[args.ofac_base])
    else:
        client = SanctionsClient(ofac_base=OFAC_BASES[args.ofac_base])

    try:
        if args.probe:
            texts = client.ofac_list("sdn")
            entries = sp.parse_ofac(*texts, list_name="sdn")
            c = sp.counts(entries)
            hits = [e for e in entries.values()
                    if sp.norm(args.probe_name) and sp.norm(args.probe_name) in sp.norm(e["name"])]
            print("probe: SDN %d entries (%d bytes primary); %r -> %d hit(s): %s"
                  % (c["entries"], len(texts[0]), args.probe_name, len(hits),
                     [(e["ent_num"], e["name"]) for e in hits[:3]]))
            return 0 if hits else 2
        out = root / today
        held, _ = pull(client, lists, out, today)
        results = None
        if args.screen:
            results = screen_names(load_names(args.screen), held, out, SearchLog(out / "search_log.csv"))
        _digest(out, held, results, lists)
        if args.fetch_only and not args.from_raw:
            index, _ = write_raw_cache(client.raw, out / "raw")
            print("raw cache: %d files under %s" % (len(index), out / "raw"))
        print("held %s under %s%s" % ({k: len(v) for k, v in held.items()}, out,
                                       "; screened %d rows" % len(results) if results else ""))
        if not args.pull and not args.screen:
            ap.error("one of --probe, --pull, --screen, --resolve-demo")
    except EgressBlocked as e:
        print("EGRESS-STOP:", e)
        print("The list host is not reachable from this lane. Report the blocked host; do not "
              "route around it. Run --pull --fetch-only on a local machine, then --from-raw here.")
        return 3
    except SchemaMismatch as e:
        print("SCHEMA-MISMATCH STOP:", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
