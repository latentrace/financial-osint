"""Sanctions-list files -> entries -> a screen of names against them. PURE: no I/O, no egress,
no canon write. Tested on frozen synthetic files shaped from prior knowledge of the
OFAC legacy format and the Consolidated Screening List header; the kickoff probe verifies the
live shape and a departure is a SchemaMismatch STOP, never an adapted zero.

A screen result is a lead to verify at the list entry, never an identity: name-only is never
merge evidence (PROJECT_INSTRUCTIONS), and a sanctioned namesake is the trap this file exists
to make visible rather than to resolve.
"""
import csv
import io

from wt.sources._base.names import (core_token_sets, core_tokens, norm_key, norm_keys,
                                    screen_joined_keys)
from wt.sources._base.rawcache import SchemaMismatch

NULL = "-0-"

# OFAC legacy column layouts (prior knowledge; no header row in the files).
SDN_COLS = ["ent_num", "name", "sdn_type", "program", "title", "call_sign", "vess_type",
            "tonnage", "grt", "vess_flag", "vess_owner", "remarks"]
ADD_COLS = ["ent_num", "add_num", "address", "city_state_zip", "country", "add_remarks"]
ALT_COLS = ["ent_num", "alt_num", "alt_type", "alt_name", "alt_remarks"]

# CSL columns this parser needs; the file carries more (prior knowledge, verified at the probe).
CSL_REQUIRED = ["source", "name", "type", "programs"]
CSL_OPTIONAL = ["_id", "entity_number", "alt_names", "addresses", "ids", "start_date",
                "end_date", "federal_register_notice", "source_list_url",
                "source_information_url", "remarks", "citizenships", "nationalities",
                "dates_of_birth", "places_of_birth", "title", "license_requirement",
                "license_policy", "standard_order"]

def _clean(v):
    v = (v or "").strip()
    return "" if v == NULL else v


norm = norm_key   # the shared screen key (wt.sources._base.names)


def _rows(text, cols, where):
    rows = []
    for n, r in enumerate(csv.reader(io.StringIO(text)), start=1):
        # The live files end with a DOS EOF byte (\x1a) after the last CRLF (probe 2026-09-30).
        if not r or (len(r) == 1 and not r[0].replace("\x1a", "").strip()):
            continue
        if len(r) != len(cols):
            raise SchemaMismatch("%s line %d: %d fields, expected %d (%s)"
                                 % (where, n, len(r), len(cols), cols[:4]))
        rows.append({c: _clean(v) for c, v in zip(cols, r)})
    if not rows:
        raise SchemaMismatch("%s: no rows (an empty file is a broken fetch, not an empty list)"
                             % where)
    return rows


def parse_ofac(primary, addresses, alternates, list_name="sdn"):
    """The three legacy files -> {ent_num: entry}. Every entry carries its programs, its
    alternate names and its addresses; an alt or address row for an unknown entry is a STOP."""
    entries = {}
    for r in _rows(primary, SDN_COLS, list_name + " primary"):
        if not r["ent_num"].isdigit():
            raise SchemaMismatch("%s primary: ent_num %r is not numeric" % (list_name, r["ent_num"]))
        entries[r["ent_num"]] = {
            "list": list_name, "ent_num": r["ent_num"], "name": r["name"],
            "sdn_type": r["sdn_type"] or "unknown",
            "programs": [p.strip() for p in r["program"].replace("]", " ").replace("[", " ").split()
                         if p.strip()],
            "title": r["title"], "remarks": r["remarks"], "aliases": [], "addresses": [],
            "vessel": {k: r[k] for k in ("call_sign", "vess_type", "tonnage", "grt", "vess_flag",
                                         "vess_owner") if r[k]},
        }
    for r in _rows(alternates, ALT_COLS, list_name + " alt"):
        e = entries.get(r["ent_num"])
        if e is None:
            raise SchemaMismatch("%s alt: ent_num %s has no primary row" % (list_name, r["ent_num"]))
        if r["alt_name"]:
            e["aliases"].append({"type": r["alt_type"], "name": r["alt_name"]})
    for r in _rows(addresses, ADD_COLS, list_name + " add"):
        e = entries.get(r["ent_num"])
        if e is None:
            raise SchemaMismatch("%s add: ent_num %s has no primary row" % (list_name, r["ent_num"]))
        e["addresses"].append({"address": r["address"], "city_state_zip": r["city_state_zip"],
                               "country": r["country"]})
    return entries


def parse_csl(text):
    """The Consolidated Screening List CSV -> a list of entries keyed by row. STOP when the
    header lacks a required column."""
    reader = csv.DictReader(io.StringIO(text))
    header = reader.fieldnames or []
    missing = [c for c in CSL_REQUIRED if c not in header]
    if missing:
        raise SchemaMismatch("csl: header lacks %s (seen %s)" % (missing, header[:12]))
    entries = []
    for r in reader:
        if not (r.get("name") or "").strip():
            continue
        aliases = [a.strip() for a in (r.get("alt_names") or "").split(";") if a.strip()]
        entries.append({
            "list": "csl", "source": r["source"].strip(), "name": r["name"].strip(),
            "sdn_type": (r.get("type") or "").strip().lower() or "unknown",
            "programs": [p.strip() for p in (r.get("programs") or "").split(";") if p.strip()],
            "entity_number": (r.get("entity_number") or "").strip(),
            "csl_id": (r.get("_id") or "").strip(),
            "aliases": [{"type": "a.k.a.", "name": a} for a in aliases],
            "addresses": [{"address": a.strip()} for a in (r.get("addresses") or "").split(";")
                          if a.strip()],
            "ids": (r.get("ids") or "").strip(),
            "source_url": (r.get("source_list_url") or "").strip(),
            "remarks": (r.get("remarks") or "").strip(),
        })
    if not entries:
        raise SchemaMismatch("csl: no rows (an empty file is a broken fetch)")
    return entries


def build_index(entries):
    """{normalized name: [entry]} over primary names and aliases. ``entries`` is a dict of OFAC
    entries or a list of CSL entries."""
    index = {}
    items = entries.values() if isinstance(entries, dict) else entries
    for e in items:
        # every reading of a native-script name; an ASCII name has one key
        keys = set(norm_keys(e["name"])).union(*(norm_keys(a["name"]) for a in e["aliases"]))
        for k in keys:
            if k:
                index.setdefault(k, []).append(e)
    return index


def _entry_key(e):
    if e["list"] == "csl":
        return "csl:%s:%s" % (e["source"], e.get("entity_number") or e.get("csl_id") or e["name"])
    return "ofac:%s:%s" % (e["list"], e["ent_num"])


def screen(names, index, min_tokens=2):
    """Screen a list of (label, name) pairs against an index. Each result row names the match
    class: ``exact`` (normalized name equals a primary name), ``alias`` (equals an alternate
    name), ``joined`` (the letters of a name or alias with other word breaks, Ali Reza for
    Alireza), ``tokens`` (the query's core tokens are a subset of an entry's, at least
    ``min_tokens`` of them), or ``none``. Every non-empty class is a lead for review; a
    ``none`` is bounded by the list's own as-of date, not a clearance."""
    names = list(names)
    wanted = frozenset().union(*(screen_joined_keys(name) for _, name in names))
    # token and joined indexes built once per call
    tokens, joined = [], {}
    seen_keys = set()
    for entries in index.values():
        for e in entries:
            k = _entry_key(e)
            if k in seen_keys:
                continue
            seen_keys.add(k)
            toks = frozenset().union(*core_token_sets(e["name"]), *(
                t for a in e["aliases"] for t in core_token_sets(a["name"])))
            tokens.append((toks, e))
            for n in [e["name"]] + [a["name"] for a in e["aliases"]]:
                for k in screen_joined_keys(n) & wanted:
                    joined.setdefault(k, []).append(e)
    rows = []
    for label, name in names:
        # Query on every reading of the name (one key for an ASCII name, as before); an
        # entry reached under two keys is reported once.
        keys = norm_keys(name)
        hits, seen = [], set()
        for key in sorted(keys):
            batch = [e for e in index.get(key, []) if id(e) not in seen]
            for e in batch:
                cls = "exact" if keys & norm_keys(e["name"]) else "alias"
                hits.append((cls, e))
            seen |= {id(e) for e in batch}
        exact = bool(hits)
        for key in sorted(screen_joined_keys(name)):
            for e in joined.get(key, []):
                if id(e) not in seen:
                    seen.add(id(e))
                    hits.append(("joined", e))
        if not exact:
            for q in core_token_sets(name):
                if len(q) >= min_tokens:
                    for toks, e in tokens:
                        if q <= toks and id(e) not in seen:
                            seen.add(id(e))
                            hits.append(("tokens", e))
        if not hits:
            rows.append({"label": label, "query": name, "match": "none", "list": "", "entry": "",
                         "matched_name": "", "sdn_type": "", "programs": "", "source": ""})
        for cls, e in hits:
            rows.append({"label": label, "query": name, "match": cls, "list": e["list"],
                         "entry": _entry_key(e), "matched_name": e["name"],
                         "sdn_type": e["sdn_type"], "programs": ";".join(e["programs"]),
                         "source": e.get("source", "OFAC")})
    return rows


def counts(entries):
    items = entries.values() if isinstance(entries, dict) else entries
    by_type, by_program = {}, {}
    n = 0
    for e in items:
        n += 1
        by_type[e["sdn_type"]] = by_type.get(e["sdn_type"], 0) + 1
        for p in e["programs"]:
            by_program[p] = by_program.get(p, 0) + 1
    return {"entries": n, "by_type": by_type, "by_program": by_program}
