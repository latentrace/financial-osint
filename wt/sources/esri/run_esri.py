"""ArcGIS REST driver: county and parish parcel layers and their owners of record (catalogue ASSET-12).
Lead-emit-only: NO canon write, NO match against canon, NO mint. Operator guide:
docs/sources/ESRI_README.md. Discovery step: catalogue NET-51 (the ezesri service directory) or the
county's own GIS page.

Modes:
  --list-layers           the pinned layers in the registry; no egress.
  --inspect URL           one layer's metadata only (fields, record limit, the custodian's last-edit stamp,
                          coded domains) to work/esri/inspect/<slug>/, with entry.draft.json for a person to
                          review into the registry. The one mode that takes a URL; no record is read.
  --layer ID --probe      the entry's known-answer probe; a miss is a STOP.
  --layer ID --owners CSV owner screen (columns label,name) to work/esri/<id>/<date>/owners_<slug>/: hits.csv,
                          records.csv, a listing, a search log and RUN_DIGEST.md. The probe runs first.
  --layer ID --query --where SQL
                          every record matching a WHERE clause to work/esri/<id>/<date>/query_<slug>/.
  --fetch-only            with any mode: persist the raw cache (index + sha256 manifest).
  --from-raw DIR          replay from a raw cache (no egress).
  --resolve-demo          replay the frozen synthetic fixture (tests/fixtures/esri/raw) into
                          work/esri/resolve_demo: a probe and an owner screen on the demo layer.

A record is what the layer published on the date read: the assessor's owner of record, not a finding
about anyone, and a name match is a lead (the namesake trap): a one-token name is held, and every hit
routes through entity resolution before anything enters canon. Layer text is data: owner names go to
the CSVs, never into the digest.

Exit codes: 2 SchemaMismatch, an ArcGIS error, a probe MISS, a COUNT-STOP or a capped id list;
3 EGRESS-STOP (a proxy denial or a PinBreach).
"""
import argparse
import csv
import hashlib
import json
import pathlib
import re
import sys
from datetime import date

from wt import paths
from wt.sources._base.listing import write_listing
from wt.sources._base.rawcache import EgressBlocked, SchemaMismatch, cache_fetch, write_raw_cache
from wt.sources._base.searchlog import SearchLog
from wt.sources.ckan.ckan_parse import pinned_host
from wt.sources.esri import esri_parse as ep
from wt.sources.esri.esri_client import CapExceeded, CountMismatch, EsriClient, dumps, query_url

OUTDIR = paths.WORK / "esri"
REGISTRY = pathlib.Path(__file__).resolve().parent / "layers.json"
FIXTURE_RAW = paths.ROOT / "tests" / "fixtures" / "esri" / "raw"
SOURCE = "esri"
KEPT = ("exact", "joined", "tokens")          # the match classes that are leads, from ep.classify
# The synthetic demo layer the frozen fixture answers for (gis.example.org is a reserved name).
DEMO_LAYER = {
    "id": "demo-parcels",
    "custodian": "Demo County (synthetic fixture)",
    "url": "https://gis.example.org/arcgis/rest/services/Parcels/MapServer/0",
    "catalogue": "ASSET-12",
    "object_id_field": "OBJECTID",
    "owner_fields": ["OWNER_NAME1", "OWNER_NAME2"],
    "parcel_field": "PARCEL_ID",
    "situs_fields": ["SITUS_ADDR"],
    "probe": {"where": "PARCEL_ID = '00-005'", "field": "OWNER_NAME1", "contains": "COUNTY"},
    "read": "2026-10-29",
}
DEMO_NAMES = [("demo-1", "Juniper Ridge Holdings LLC"), ("demo-2", "Juniper")]
HIT_COLUMNS = ["label", "query", "match", "object_id", "parcel", "owners", "situs", "record_url"]


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return s[:48] or "job"


def load_registry(path=REGISTRY):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    layers = data.get("layers") or {}
    for lid, entry in layers.items():
        problems = entry_problems(entry)
        if problems:
            raise SchemaMismatch("registry entry %s: %s" % (lid, "; ".join(problems)))
    return layers


def entry_problems(entry):
    """What keeps an entry from being pinned: a layer URL, owner fields, a probe with all three parts."""
    out = []
    if not ep.is_layer_url(entry.get("url", "")):
        out.append("url is not an https ArcGIS layer URL")
    if not entry.get("owner_fields"):
        out.append("no owner_fields")
    for f in (entry.get("owner_fields") or []) + [entry.get("parcel_field") or "OBJECTID"]:
        if not ep.FIELD_NAME.match(f or ""):
            out.append("field %r is not a plain name" % f)
    probe = entry.get("probe") or {}
    if not (probe.get("where") and probe.get("field") and probe.get("contains")):
        out.append("probe lacks where, field or contains")
    return out


def _host(url):
    return pinned_host(url, {"*"})[0] or url.split("/")[2].lower()


def _client(hosts, from_raw=None, resolve_demo=False):
    if resolve_demo or from_raw:
        return EsriClient(hosts, fetch=cache_fetch(FIXTURE_RAW if resolve_demo else from_raw),
                          min_interval=0, sleep=lambda s: None)
    return EsriClient(hosts)


def _write_csv(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def record_url(layer_url, oid):
    """The custodian's own view of one record, re-runnable by anyone."""
    return query_url(layer_url, {"objectIds": str(oid), "outFields": "*", "f": "html"})


def run_probe(client, entry, log=None):
    """(hit, detail): the probe's WHERE must return at least one record whose field holds the text."""
    p = entry["probe"]
    summary = ep.summarize(client.info(entry["url"]))
    n, ids, feats = client.records(entry["url"], p["where"], summary["object_id_field"],
                                   summary["max_record_count"])
    want = p["contains"].upper()
    hit = any(want in str((f.get("attributes") or {}).get(p["field"]) or "").upper() for f in feats)
    if log is not None:
        log.record(SOURCE, "probe %s" % entry["id"], n_results=n, match_rule="exact",
                   note="probe %s" % ("HIT" if hit else "MISS"))
    return hit, "%d record(s) for the probe's WHERE; %s" % (n, "HIT" if hit else "MISS")


def screen(client, entry, names, log=None):
    """(hit rows, record rows, notes) for (label, name) pairs against one pinned layer."""
    info = client.info(entry["url"])
    summary, book = ep.summarize(info), ep.codebook(info)
    oid = summary["object_id_field"]
    hits, records, notes, seen = [], [], [], set()
    for label, name in names:
        toks = ep.query_tokens(name)
        if len(toks) < 2:
            hits.append({"label": label, "query": name, "match": "held"})
            notes.append("%s: held, fewer than two query tokens (the namesake trap)" % label)
            if log is not None:
                log.record(SOURCE, name, verdict="skipped", match_rule="token",
                           note="held: one-token name against a county owner roll")
            continue
        where = ep.owner_where(entry["owner_fields"], toks)
        try:
            n, ids, feats = client.records(entry["url"], where, oid, summary["max_record_count"])
        except CapExceeded:
            # A name too common for the layer to list in one answer is recorded and skipped; a short
            # or inconsistent answer (CountMismatch) still stops the whole run.
            hits.append({"label": label, "query": name, "match": "capped"})
            notes.append("%s: capped, the layer would not list every match; screen it with a narrower name" % label)
            if log is not None:
                log.record(SOURCE, name, verdict="skipped", match_rule="token",
                           note="capped: the layer would not list every id for these tokens")
            continue
        kept = 0
        for feat in feats:
            attrs = feat.get("attributes") or {}
            owners = [str(attrs.get(f) or "") for f in entry["owner_fields"]]
            cls = ep.classify(name, owners)
            if not cls:
                continue
            kept += 1
            row, unmapped = ep.decode(attrs, info, book)
            obj = attrs.get(oid)
            hits.append({"label": label, "query": name, "match": cls, "object_id": obj,
                         "parcel": row.get(entry.get("parcel_field") or "", ""),
                         "owners": "; ".join(o for o in owners if o),
                         "situs": "; ".join(row.get(f, "") for f in entry.get("situs_fields") or [] if row.get(f)),
                         "record_url": record_url(entry["url"], obj)})
            if obj not in seen:
                seen.add(obj)
                records.append(dict(row, _object_id=obj, _record_url=record_url(entry["url"], obj)))
            for f, code in unmapped:
                notes.append("%s: field %s carried a code with no label (%s)" % (label, f, code))
        if not kept:
            hits.append({"label": label, "query": name, "match": "none"})
        notes.append("%s: %d record(s) matched the tokens on the server; %d kept as exact, joined or tokens"
                      % (label, n, kept))
        if log is not None:
            log.record(SOURCE, name, n_results=kept, match_rule="token",
                       note="%d server matches on %d tokens; %d kept" % (n, len(toks), kept))
    return hits, records, notes


def _digest(outdir, entry, names, hits, notes, label):
    by = {}
    for h in hits:
        if h.get("match") in KEPT:
            by.setdefault(h["label"], {}).setdefault(h["match"], 0)
            by[h["label"]][h["match"]] += 1
    lines = ["# ArcGIS owner screen %s" % label, "",
             "layer: %s (%s, catalogue %s)" % (entry["id"], _host(entry["url"]), entry.get("catalogue", "")),
             "names screened: %d; with a kept hit: %d" % (len(names), len(by)), ""]
    lines += ["- %s: %s" % (lbl, json.dumps(c, sort_keys=True)) for lbl, c in sorted(by.items())]
    lines += ["", "Notes:"] + ["- %s" % n for n in notes if not n.split(": ", 1)[-1].startswith("field ")]
    lines += ["", "A hit is the assessor's owner of record on the date read, and a name match is a lead: "
              "it routes through entity resolution before any canon touch. Owner names are in hits.csv, "
              "not here."]
    (outdir / "RUN_DIGEST.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _read_names(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [(r.get("label") or r.get("name"), r.get("name") or "") for r in csv.DictReader(f)
                if (r.get("name") or "").strip()]


def stage_owners(client, entry, names, out, today):
    log = SearchLog(out / "search_log.csv")
    hit, detail = run_probe(client, entry, log)
    if not hit:
        raise SchemaMismatch("probe MISS on %s: %s" % (entry["id"], detail))
    hits, records, notes = screen(client, entry, names, log)
    _write_csv(out / "hits.csv", hits, HIT_COLUMNS)
    cols = sorted({k for r in records for k in r})
    _write_csv(out / "records.csv", records, cols)
    data = (out / "hits.csv").read_bytes()
    write_listing(out / ("listing_%s.csv" % today), [{
        "name": "hits.csv", "url": entry["url"], "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "date": today, "type": "csv",
        "container": "%s (%s)" % (entry["id"], entry.get("custodian", ""))}])
    _digest(out, entry, names, hits, notes, today)
    return hits, records, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description="ArcGIS REST driver (lead-emit-only).")
    ap.add_argument("--list-layers", action="store_true")
    ap.add_argument("--inspect", metavar="URL")
    ap.add_argument("--layer")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--owners", metavar="CSV")
    ap.add_argument("--query", action="store_true")
    ap.add_argument("--where")
    ap.add_argument("--registry", default=str(REGISTRY))
    ap.add_argument("--fetch-only", action="store_true")
    ap.add_argument("--from-raw", metavar="DIR")
    ap.add_argument("--resolve-demo", action="store_true")
    ap.add_argument("--outdir", default=str(OUTDIR))
    args = ap.parse_args(argv)
    today = date.today().isoformat()
    root = pathlib.Path(args.outdir)
    out, client = None, None

    try:
        if args.resolve_demo:
            entry = DEMO_LAYER
            client = _client({_host(entry["url"])}, resolve_demo=True)
            out = root / "resolve_demo"
            hits, _, _ = stage_owners(client, entry, DEMO_NAMES, out, today)
            kept = sum(h["match"] in KEPT for h in hits)
            print("resolve-demo staged to %s: probe HIT; %d kept hit(s) for %d names" % (out, kept, len(DEMO_NAMES)))
            return 0

        if args.inspect:
            url = args.inspect.strip()
            if not ep.is_layer_url(url):
                print("REFUSED: --inspect takes an https ArcGIS layer URL ending in /FeatureServer/<n> or /MapServer/<n>")
                return 2
            client = _client({_host(url)}, from_raw=args.from_raw)
            info = client.info(url)
            summary = ep.summarize(info)
            out = root / "inspect" / slug(_host(url) + "_" + url.rsplit("/services/", 1)[-1])
            out.mkdir(parents=True, exist_ok=True)
            (out / "layer.json").write_text(dumps(info), encoding="utf-8", newline="\n")
            (out / "codebook.json").write_text(dumps(ep.codebook(info)), encoding="utf-8", newline="\n")
            draft = ep.suggest_entry(url, summary)
            draft["read"] = today
            (out / "entry.draft.json").write_text(dumps(draft), encoding="utf-8", newline="\n")
            print("inspected %s: %d fields, record limit %d, last edit %s; draft entry at %s (review it, "
                  "build its probe from a record held, then add it to the registry)"
                  % (_host(url), len(summary["fields"]), summary["max_record_count"],
                     summary["last_edit"] or "not published", out / "entry.draft.json"))
            return 0

        layers = load_registry(args.registry)
        if args.list_layers:
            if not layers:
                print("no layer pinned yet; --inspect a layer URL and review its draft entry into %s" % args.registry)
            for lid, e in sorted(layers.items()):
                print("%-28s %-12s %s" % (lid, e.get("catalogue", ""), _host(e["url"])))
            return 0

        if not args.layer:
            ap.error("one of --list-layers, --inspect, --resolve-demo, or --layer with --probe, --owners or --query")
        if args.layer not in layers:
            print("REFUSED: %r is not a pinned layer in %s" % (args.layer, args.registry))
            return 2
        entry = dict(layers[args.layer], id=args.layer)
        client = _client({_host(entry["url"])}, from_raw=args.from_raw)

        if args.probe:
            hit, detail = run_probe(client, entry)
            print("probe %s: %s" % (entry["id"], detail))
            out = root / entry["id"] / today / "probe"
            return 0 if hit else 2
        if args.owners:
            out = root / entry["id"] / today / ("owners_" + slug(pathlib.Path(args.owners).stem))
            names = _read_names(args.owners)
            hits, records, notes = stage_owners(client, entry, names, out, today)
            kept = sum(h["match"] in KEPT for h in hits)
            print("screened %d names on %s: %d kept hit(s) over %d record(s); %s"
                  % (len(names), entry["id"], kept, len(records), out))
            return 0
        if args.query:
            if not args.where:
                ap.error("--query needs --where")
            summary = ep.summarize(client.info(entry["url"]))
            n, ids, feats = client.records(entry["url"], args.where, summary["object_id_field"],
                                           summary["max_record_count"])
            book = ep.codebook(client.info(entry["url"]))
            rows = []
            for feat in feats:
                attrs = feat.get("attributes") or {}
                row, _ = ep.decode(attrs, client.info(entry["url"]), book)
                obj = attrs.get(summary["object_id_field"])
                rows.append(dict(row, _object_id=obj, _record_url=record_url(entry["url"], obj)))
            out = root / entry["id"] / today / ("query_" + slug(args.where))
            _write_csv(out / "records.csv", rows, sorted({k for r in rows for k in r}))
            SearchLog(out / "search_log.csv").record(SOURCE, args.where, n_results=n, match_rule="exact",
                                                     note="direct WHERE on %s" % entry["id"])
            print("held %d record(s) for the WHERE clause under %s" % (n, out))
            return 0
        ap.error("--layer needs --probe, --owners or --query")
    except EgressBlocked as e:
        print("EGRESS-STOP:", e)
        print("The layer's host is not reachable from this lane, or a request left the pinned hosts. "
              "Report it; do not route around it. Run --fetch-only on a local machine, then --from-raw here.")
        return 3
    except (SchemaMismatch, ep.EsriError) as e:
        print("SCHEMA-MISMATCH STOP:", e)
        return 2
    except (CountMismatch, CapExceeded) as e:
        print("COUNT-STOP:", e)
        return 2
    finally:
        if args.fetch_only and client is not None and out is not None and not args.from_raw:
            index, _ = write_raw_cache(client.raw, out / "raw")
            print("raw cache: %d requests under %s" % (len(index), out / "raw"))


if __name__ == "__main__":
    sys.exit(main())
