"""FAA registry ZIP -> aircraft records -> lookups by N-number and screens by owner name. PURE
over bytes: no egress, no canon write. Tested on a frozen synthetic ZIP shaped from
prior knowledge of the releasable database layout; the kickoff probe verifies the live shape and
a departure is a SchemaMismatch STOP, never an adapted zero.

An owner-name hit is a lead: the registrant of record is frequently an LLC, a trustee or a
manager, and the record names the vehicle, not the principal. Identity stays with the reviewer
and the ER procedure; this module marks the vehicle so the next step (the state registry, the
trust) is visible.
"""
import csv
import io
import zipfile

from wt.sources._base.names import core_token_sets, norm_keys, screen_joined_keys
from wt.sources._base.rawcache import SchemaMismatch
from wt.sources.faa.faa_client import MEMBERS

MASTER_REQUIRED = ["N-NUMBER", "SERIAL NUMBER", "MFR MDL CODE", "YEAR MFR", "TYPE REGISTRANT",
                   "NAME", "STREET", "CITY", "STATE", "ZIP CODE", "COUNTRY", "LAST ACTION DATE",
                   "CERT ISSUE DATE", "STATUS CODE", "MODE S CODE HEX", "EXPIRATION DATE",
                   "UNIQUE ID"]
MASTER_OTHER = ["STREET2", "COUNTY", "REGION", "CERTIFICATION", "TYPE AIRCRAFT", "TYPE ENGINE",
                "MODE S CODE", "FRACT OWNER", "AIR WORTH DATE", "KIT MFR", "KIT MODEL"]
OTHER_NAMES = ["OTHER NAMES(%d)" % i for i in range(1, 6)]
REF_REQUIRED = ["CODE", "MFR", "MODEL"]

# TYPE REGISTRANT codes (prior knowledge; the FAA's data dictionary is the authority at the probe).
REGISTRANT = {"1": "Individual", "2": "Partnership", "3": "Corporation", "4": "Co-Owned",
              "5": "Government", "7": "LLC", "8": "Non Citizen Corporation",
              "9": "Non Citizen Co-Owned"}
VEHICLE_WORDS = ("TRUSTEE", "TRUST", "BANK", "LEASING", "HOLDINGS", "AVIATION LLC", "MGMT",
                 "MANAGEMENT")

RECORD_COLS = ["n_number", "serial_number", "mfr_mdl_code", "manufacturer", "model", "year_mfr",
               "registrant_type", "registrant_type_code", "name", "other_names", "street",
               "street2", "city", "state", "zip", "country", "last_action_date",
               "cert_issue_date", "expiration_date", "status_code", "mode_s_hex", "unique_id",
               "vehicle_hint"]


def _iso(yyyymmdd):
    s = (yyyymmdd or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s


def _rows(text, required, where):
    """DictReader over a member file: header cells stripped, the trailing empty column the
    files carry dropped, every value stripped. STOP when a required column is absent."""
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        raise SchemaMismatch("%s: empty file" % where)
    header = [h.strip() for h in header]
    missing = [c for c in required if c not in header]
    if missing:
        raise SchemaMismatch("%s: header lacks %s (seen %s)" % (where, missing, header[:10]))
    rows = []
    for r in reader:
        if not any(v.strip() for v in r):
            continue
        rows.append({h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(header) if h})
    if not rows:
        raise SchemaMismatch("%s: no rows (an empty member is a broken download)" % where)
    return rows


def read_members(zip_bytes):
    """{member key: text} for the members this parser uses; a missing MASTER is a STOP."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise SchemaMismatch("registry: not a ZIP (%s)" % e) from e
    names = {n.upper(): n for n in zf.namelist()}
    out = {}
    for key in ("master", "aircraft_ref"):
        want = MEMBERS[key].upper()
        if want not in names:
            raise SchemaMismatch("registry: ZIP lacks %s (members %s)" % (MEMBERS[key], sorted(names)[:8]))
        # The live members are UTF-8 with a byte-order mark (browser download 2026-09-30); a
        # latin-1 read turned the BOM into three header characters and hid N-NUMBER.
        try:
            out[key] = zf.read(names[want]).decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise SchemaMismatch("registry: %s is not UTF-8 (%s)" % (MEMBERS[key], e)) from e
    return out


def vehicle_hint(name, type_code):
    up = (name or "").upper()
    if type_code == "7" or " LLC" in up or up.endswith("LLC") or " L.L.C" in up:
        hint = "llc"
    elif any(w in up for w in ("TRUSTEE", "TRUST")):
        hint = "trustee"
    elif any(w in up for w in VEHICLE_WORDS):
        hint = "manager"
    else:
        hint = ""
    return hint


def parse_registry(members):
    """Member texts -> list of aircraft records, model names joined from the reference file."""
    ref = {}
    for r in _rows(members["aircraft_ref"], REF_REQUIRED, "ACFTREF"):
        ref[r["CODE"]] = (r["MFR"], r["MODEL"])
    records = []
    for r in _rows(members["master"], MASTER_REQUIRED, "MASTER"):
        code = r["MFR MDL CODE"]
        mfr, model = ref.get(code, ("", ""))
        others = [r.get(c, "") for c in OTHER_NAMES if r.get(c, "")]
        tcode = r["TYPE REGISTRANT"]
        records.append({
            "n_number": "N" + r["N-NUMBER"].lstrip("N"),
            "serial_number": r["SERIAL NUMBER"],
            "mfr_mdl_code": code, "manufacturer": mfr, "model": model,
            "year_mfr": r["YEAR MFR"],
            "registrant_type": REGISTRANT.get(tcode, "code " + tcode if tcode else ""),
            "registrant_type_code": tcode,
            "name": r["NAME"], "other_names": "; ".join(others),
            "street": r["STREET"], "street2": r.get("STREET2", ""), "city": r["CITY"],
            "state": r["STATE"], "zip": r["ZIP CODE"], "country": r["COUNTRY"],
            "last_action_date": _iso(r["LAST ACTION DATE"]),
            "cert_issue_date": _iso(r["CERT ISSUE DATE"]),
            "expiration_date": _iso(r["EXPIRATION DATE"]),
            "status_code": r["STATUS CODE"], "mode_s_hex": r["MODE S CODE HEX"],
            "unique_id": r["UNIQUE ID"],
            "vehicle_hint": vehicle_hint(r["NAME"], tcode),
        })
    return records


def by_n_number(records):
    return {rec["n_number"]: rec for rec in records}


def lookup(records, n_numbers):
    """(n_number, record or None) per query; the query is normalized to the N-prefixed form."""
    idx = by_n_number(records)
    out = []
    for q in n_numbers:
        key = "N" + q.strip().upper().lstrip("N")
        out.append((key, idx.get(key)))
    return out


def owner_index(records):
    """{normalized owner name: [record]} over the registrant and the other-names fields."""
    idx = {}
    for rec in records:
        names = [rec["name"]] + [n for n in rec["other_names"].split("; ") if n]
        for n in names:
            for k in sorted(norm_keys(n)):   # every reading; ASCII has one
                if k:
                    idx.setdefault(k, []).append(rec)
    return idx


def screen_owners(names, records, min_tokens=2):
    """Screen (label, name) pairs against the registry's owner names: ``exact`` on the
    normalized name, ``joined`` when an owner name has the same letters with other word breaks,
    ``tokens`` when the query's core tokens (two or more) sit inside an owner's, else ``none``.
    Every hit is a lead: the registrant may be a vehicle."""
    names = list(names)
    wanted = frozenset().union(*(screen_joined_keys(name) for _, name in names))
    joined = {}
    for rec in records:
        for n in [rec["name"]] + [n for n in rec["other_names"].split("; ") if n]:
            for k in screen_joined_keys(n) & wanted:
                joined.setdefault(k, []).append(rec)
    idx = owner_index(records)
    tokens = [(frozenset().union(*core_token_sets(rec["name"])), rec) for rec in records]
    rows = []
    for label, name in names:
        # every reading of the name (one key for an ASCII name, as before); a record reached
        # under two keys is reported once
        hits, seen = [], set()
        for key in sorted(norm_keys(name)):
            batch = [rec for rec in idx.get(key, []) if id(rec) not in seen]
            hits += [("exact", rec) for rec in batch]
            seen |= {id(rec) for rec in batch}
        exact = bool(hits)
        for key in sorted(screen_joined_keys(name)):
            for rec in joined.get(key, []):
                if id(rec) not in seen:
                    seen.add(id(rec))
                    hits.append(("joined", rec))
        if not exact:
            for q in core_token_sets(name):
                if len(q) >= min_tokens:
                    new = [rec for toks, rec in tokens if q <= toks and id(rec) not in seen]
                    hits += [("tokens", rec) for rec in new]
                    seen |= {id(rec) for rec in new}
        if not hits:
            rows.append({"label": label, "query": name, "match": "none"})
        for cls, rec in hits:
            row = {"label": label, "query": name, "match": cls}
            row.update(rec)
            rows.append(row)
    return rows
