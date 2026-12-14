"""T1-B applies: A1 bulk-join CIK fill, A2 Form-D FTS CIK fill, A3 submissions
enrichment.

Addendum-only per lt-graph-mutation: fill empty, union tokens, never
overwrite a populated curated field; conflicts get ENRICH_CONFLICT notes;
no_match rows stay byte-identical (GLEIF precedent — no attempt-note bloat
across ~3k rows). Tier bump lead->corroborated only on an exact, unambiguous,
freshly-filled match (pilot precedent; doc strength != node strength); for A2
"exact" is stricter than the resolver's core match — generic tokens like
"fund" are identity-bearing here (firm vs vehicle), only case/punctuation/
legal-form-suffix differences are forgiven. Unpadded CIK convention (kickoff
§5, signed 2026-06-11). Token logic reused from the frozen, tested apply.py —
not re-implemented.
"""
import re

import pandas as pd

from wt.sources.edgar.apply import _add_cik, next_s_id, append_docs  # noqa: F401
from wt.sources.edgar.resolver import FORM_TOKENS


def _s(x):
    """Canonical cells are NaN when empty; never let 'nan' leak into a field."""
    return "" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x)


def _as_object(out, *cols):
    """Cast target columns to object dtype before string fills. An all-empty source
    column is inferred as float64 (all-NaN) by pandas; assigning a string into a
    float64 cell is a FutureWarning today and a hard ERROR in pandas 3.x. object
    dtype accepts the string; a NaN stays NaN (still a float, so _s() maps it to '').
    A column that already holds strings is left as it is: object under pandas 2 (the
    dtype=str canonical read), the string type pandas 3 gives the same read."""
    for c in cols:
        if c in out.columns and not pd.api.types.is_string_dtype(out[c].dtype):
            out[c] = out[c].astype(object)



def _union_token(existing, prefix, value):
    """Union '<PREFIX>:<value>' into a ;-delimited field. Conflict-aware."""
    toks = [t for t in _s(existing).split(";") if t.strip()]
    have = [t for t in toks if t.strip().upper().startswith(prefix.upper() + ":")]
    want = f"{prefix}:{value}"
    if not have:
        return (";".join(toks + [want]) if toks else want), "filled"
    if any(t.strip() == want for t in have):
        return existing, "already_present"
    return existing, "conflict"


def apply_a1(nodes, diff, today):
    out = nodes.copy()
    _as_object(out, "registrationNumber", "tier", "notes")
    idx = {oid: i for i, oid in zip(out.index, out["id"])}
    for d in diff:
        status = d.get("status")
        if status == "no_match":
            continue  # byte-identical by design
        i = idx[d["org_id"]]
        notes = _s(out.at[i, "notes"])
        src = d.get("source_id", "")
        if status == "matched":
            new_val, outcome = _add_cik(_s(out.at[i, "registrationNumber"]), d["cik"])
            if outcome == "filled":
                out.at[i, "registrationNumber"] = new_val
                add = f"[ENRICHED {today}: src={src}; CIK={d['cik']}; {d.get('basis', '')}]"
                if out.at[i, "tier"] == "lead":
                    out.at[i, "tier"] = "corroborated"
                    add += f" [TIER {today}: lead->corroborated on exact EDGAR bulk match]"
            elif outcome == "already_present":
                add = f"[ENRICHED {today}: src={src}; CIK={d['cik']} already present]"
            else:
                add = (f"[ENRICH_CONFLICT {today}: EDGAR bulk CIK={d['cik']} conflicts "
                       f"with existing registrationNumber; not applied; src={src}]")
        else:  # ambiguous — held out for entity-resolution, never auto-merged
            add = (f"[ENRICH_HELD {today}: EDGAR A1 ambiguous; {d.get('basis', '')}; "
                   f"candidates={d.get('cik', '')}; src={src}; held for entity-resolution]")
        out.at[i, "notes"] = (notes + " " + add).strip()
    return out


def _name_tokens(name):
    """Lowercase, drop dots ("L.P." -> "lp"), split on non-alphanumerics,
    drop legal-form tokens. Token SEQUENCE, not set — word order matters."""
    s = _s(name).lower().replace(".", "")
    return [t for t in re.split(r"[^0-9a-z]+", s) if t and t not in FORM_TOKENS]


def _near_exact(name, matched_name):
    toks = _name_tokens(name)
    return bool(toks) and toks == _name_tokens(matched_name)


def apply_a2(nodes, diff, today):
    out = nodes.copy()
    _as_object(out, "registrationNumber", "tier", "notes")
    idx = {oid: i for i, oid in zip(out.index, out["id"])}
    for d in diff:
        status = d.get("status")
        if status == "no_match":
            continue  # byte-identical by design
        i = idx[d["org_id"]]
        notes = _s(out.at[i, "notes"])
        src = d.get("source_id", "")
        if status == "matched":
            new_val, outcome = _add_cik(_s(out.at[i, "registrationNumber"]), d["cik"])
            if outcome == "filled":
                out.at[i, "registrationNumber"] = new_val
                add = (f"[ENRICHED {today}: src={src}; CIK={d['cik']}; EDGAR Form-D "
                       f"FTS matched_name={d.get('matched_name', '')}; "
                       f"URL={d.get('source_url', '')}]")
                if (out.at[i, "tier"] == "lead"
                        and _near_exact(out.at[i, "name"], d.get("matched_name", ""))):
                    out.at[i, "tier"] = "corroborated"
                    add += f" [TIER {today}: lead->corroborated on exact EDGAR Form-D match]"
            elif outcome == "already_present":
                add = f"[ENRICHED {today}: src={src}; CIK={d['cik']} already present]"
            else:
                add = (f"[ENRICH_CONFLICT {today}: EDGAR Form-D CIK={d['cik']} conflicts "
                       f"with existing registrationNumber; not applied; src={src}]")
        else:  # ambiguous — held out for entity-resolution, never auto-merged
            add = (f"[ENRICH_HELD {today}: EDGAR A2 ambiguous; {d.get('basis', '')}; "
                   f"candidates={d.get('candidate_ciks', '')}; src={src}; "
                   "held for entity-resolution]")
        out.at[i, "notes"] = (notes + " " + add).strip()
    return out


US_STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS "
    "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV "
    "WI WY DC".split())
# EDGAR stateOfIncorporation foreign codes -> ISO country, mapped ONLY as
# encountered and verified (kickoff amendment 2026-06-12). Unmapped codes are
# held for review, never written raw — no third format in canonical.
EDGAR_FOREIGN = {"E9": "KY", "Y9": "JE"}


def norm_jurisdiction(code):
    """SEC stateOfIncorporation -> canonical jurisdiction convention.
    Returns (normalized, ok); ok=False means hold for review (incl. empty)."""
    c = _s(code).strip().upper()
    if not c:
        return "", False
    if c in US_STATES:
        return f"US-{c}", True
    if c in EDGAR_FOREIGN:
        return EDGAR_FOREIGN[c], True
    return "", False


def parse_submission(raw):
    """Flatten a data.sec.gov submissions JSON to the A3 enrichment fields.
    An all-zeros EIN is SEC's no-EIN-on-file placeholder, not an identifier
    (A3 pilot lesson 2026-06-12) — treated as absent."""
    ein = str(raw.get("ein") or "").strip()
    if ein and not ein.strip("0-"):
        ein = ""
    return {
        "cik": str(int(raw["cik"])),
        "name": raw.get("name", ""),
        "state_of_incorporation": str(raw.get("stateOfIncorporation") or "").strip(),
        "ein": ein,
        "former_names": [f.get("name", "") for f in (raw.get("formerNames") or [])
                         if f.get("name")],
    }


def apply_a3(nodes, diff, today):
    out = nodes.copy()
    _as_object(out, "jurisdiction", "taxNumber", "alias", "notes")
    idx = {oid: i for i, oid in zip(out.index, out["id"])}
    for d in diff:
        i = idx[d["org_id"]]
        src = d.get("source_id", "")
        parts, conflicts = [], []
        soi = str(d.get("state_of_incorporation") or "").strip()
        if soi:
            cur = _s(out.at[i, "jurisdiction"]).strip()
            if not cur:
                out.at[i, "jurisdiction"] = soi
                parts.append(f"jurisdiction={soi}")
            elif cur.upper() != soi.upper():
                conflicts.append(f"jurisdiction={soi} vs existing {cur}")
        ein = str(d.get("ein") or "").strip()
        if ein:
            new_val, outcome = _union_token(_s(out.at[i, "taxNumber"]), "EIN", ein)
            if outcome == "filled":
                out.at[i, "taxNumber"] = new_val
                parts.append(f"EIN={ein}")
            elif outcome == "conflict":
                conflicts.append(f"EIN={ein} vs existing taxNumber")
        former = d.get("former_names") or []
        if former:
            toks = [t.strip() for t in _s(out.at[i, "alias"]).split(";")
                    if t.strip()]
            new = [f for f in former if f not in toks]
            if new:
                out.at[i, "alias"] = ";".join(toks + new)
                parts.append(f"+{len(new)} alias")
        notes = _s(out.at[i, "notes"])
        if parts:
            notes = (notes + f" [ENRICHED {today}: src={src}; CIK={d.get('cik', '')} "
                     "submissions; " + "; ".join(parts) + "]").strip()
        for c in conflicts:
            notes = (notes + f" [ENRICH_CONFLICT {today}: EDGAR submissions {c}; "
                     f"not applied; src={src}]").strip()
        out.at[i, "notes"] = notes
    return out
