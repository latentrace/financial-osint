"""Append-only canonical apply for EDGAR enrichment.

Canonical convention (verified against nodes_v2.csv): SEC identifiers
(CIK/CRD/SEC#) live in `registrationNumber`, semicolon-delimited; LEI in
`leiCode`. We write CIK to `registrationNumber` so downstream
joins find it.

Mutation rules (lt-graph-mutation):
  - fill EMPTY registrationNumber, or UNION a CIK token into an existing value;
    never overwrite a populated curated field
  - a CIK that conflicts with an existing CIK is surfaced (ENRICH_CONFLICT note),
    not appended or overwritten
  - every change appends a provenance note; prior notes preserved
  - rows absent from the diff stay byte-identical; no rows added/dropped

Identifier-union, S-id minting, and notes-append mechanism delegate to
wt.sources._base.applyutil; the mutation policy above stays here.
"""
import pandas as pd

from wt.sources._base.applyutil import (append_note, next_s_id,  # noqa: F401
                                        union_semicolon)


def _add_cik(existing, cik):
    """Union a CIK token into a ;-delimited registrationNumber. CIK-conflict aware."""
    return union_semicolon(existing, "CIK", cik)


def apply_diff(nodes, diff, today):
    out = nodes.copy()
    idx = {oid: i for i, oid in zip(out.index, out["id"])}
    for d in diff:
        i = idx[d["org_id"]]
        notes = out.at[i, "notes"]
        status = d.get("status")
        if status == "matched":
            cik, src, url = d["cik"], d.get("source_id", ""), d.get("source_url", "")
            new_val, outcome = _add_cik(out.at[i, "registrationNumber"], cik)
            if outcome == "filled":
                out.at[i, "registrationNumber"] = new_val
                # filled= names the column the value went into (the commit boundary checks it)
                add = f"[ENRICHED {today}: src={src}; CIK={cik}; filled=registrationNumber; URL={url}]"
            elif outcome == "already_present":
                add = f"[ENRICHED {today}: src={src}; CIK={cik} already present]"
            else:
                add = (f"[ENRICH_CONFLICT {today}: EDGAR CIK={cik} conflicts with "
                       f"existing registrationNumber; not applied; src={src}]")
            out.at[i, "notes"] = append_note(notes, add)
        else:
            why = d.get("reject_reasons") or d.get("basis") or status
            add = f"[ENRICH_ATTEMPT {today}: EDGAR {status}; {why}]"
            out.at[i, "notes"] = append_note(notes, add)
    return out


def append_docs(documents, new_rows):
    """Append new Document rows; never mutate existing. Caller guarantees S-IDs
    are computed against next_s_id (union-aware) so no collision occurs."""
    add = pd.DataFrame(new_rows).reindex(columns=documents.columns).fillna("")
    return pd.concat([documents, add], ignore_index=True)
