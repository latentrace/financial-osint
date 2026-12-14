"""Append-only canonical apply for OpenCorporates enrichment — SCAFFOLD.

Canonical convention (verified against nodes_v2.csv header): registry numbers
live in `registrationNumber`, semicolon-delimited, stamped `SCHEME:VALUE`
(canon already carries CRO:/KvK:/RCS:/CH: forms; the FtM projector strips the
prefix on export, so SCHEME:VALUE is the STORAGE form, not the export form —
graph-mutation #5). An OC company number is jurisdiction-specific, so the
SCHEME depends on the jurisdiction's registry, NOT on "OC".

  >>> The jurisdiction -> scheme mapping is a KICKOFF DECISION. <<<
This module does not invent it. `apply_diff` requires each matched diff row to
carry an explicit `scheme` (resolved by the driver from the kickoff-signed
map); a row missing a scheme is a hard stop, never a guessed stamp.

Mutation rules (lt-graph-mutation), identical to the EDGAR apply:
  - fill EMPTY registrationNumber, or UNION the SCHEME:VALUE token into an
    existing value; never overwrite a populated curated field
  - a value that conflicts with an existing same-scheme token is surfaced
    (ENRICH_CONFLICT note), not appended or overwritten
  - every change appends a provenance note; prior notes preserved
  - rows absent from the diff stay byte-identical; no rows added/dropped

Identifier-union, S-id minting, and the notes-append idiom delegate to
wt.sources._base.applyutil; the mutation policy above stays here. NOTHING here
writes a file — the .bak / expected-delta / CHANGELOG gate is the driver's and
the maintainer's, run only after the kickoff is signed.
"""
import pandas as pd

from wt.sources._base.applyutil import append_note, next_s_id, union_semicolon  # noqa: F401


def _add_regnum(existing, scheme, value):
    """Union a SCHEME:VALUE registry token into a ;-delimited registrationNumber,
    conflict-aware (same mechanism as the EDGAR _add_cik)."""
    return union_semicolon(existing, scheme, value)


def apply_diff(nodes, diff, today):
    """Append-only enrichment of registrationNumber from OC matches.

    Each diff row: {org_id, status, scheme?, company_number?, jurisdiction?,
    source_id?, source_url?, reject_reasons?/basis?}. `scheme` is REQUIRED on a
    matched row (see module docstring) — its absence raises, by design.
    """
    out = nodes.copy()
    idx = {oid: i for i, oid in zip(out.index, out["id"])}
    for d in diff:
        i = idx[d["org_id"]]
        notes = out.at[i, "notes"]
        status = d.get("status")
        if status == "matched":
            scheme = d.get("scheme")
            if not scheme:
                raise ValueError(
                    f"OC matched row for {d['org_id']} has no registry scheme; "
                    f"the jurisdiction->scheme map is a kickoff decision and must "
                    f"be resolved before apply (no guessed stamp)."
                )
            num = d["company_number"]
            src, url = d.get("source_id", ""), d.get("source_url", "")
            new_val, outcome = _add_regnum(out.at[i, "registrationNumber"], scheme, num)
            if outcome == "filled":
                out.at[i, "registrationNumber"] = new_val
                # filled= names the column the value went into (the commit boundary checks it)
                add = f"[ENRICHED {today}: src={src}; {scheme}:{num}; filled=registrationNumber; URL={url}]"
            elif outcome == "already_present":
                add = f"[ENRICHED {today}: src={src}; {scheme}:{num} already present]"
            else:
                add = (f"[ENRICH_CONFLICT {today}: OC {scheme}:{num} conflicts with "
                       f"existing registrationNumber; not applied; src={src}]")
            out.at[i, "notes"] = append_note(notes, add)
        else:
            why = d.get("reject_reasons") or d.get("basis") or status
            add = f"[ENRICH_ATTEMPT {today}: OC {status}; {why}]"
            out.at[i, "notes"] = append_note(notes, add)
    return out


def append_docs(documents, new_rows):
    """Append new Document rows; never mutate existing. Caller computes S-IDs via
    next_s_id (union-aware) so no collision occurs. Mirrors the EDGAR apply."""
    add = pd.DataFrame(new_rows).reindex(columns=documents.columns).fillna("")
    return pd.concat([documents, add], ignore_index=True)
