#!/usr/bin/env python3
"""Backfill a `country` column on nodes_v2.csv from the `country=<value>` token
buried in `notes`, ISO-normalized, so the FtM projector can later emit
LegalEntity:country (a REAL FtM home: type `country`).

DRY-RUN by default (writes ONLY work/ftm_country/staged_nodes_v2.csv, NEVER
data/). `--apply` is the gated canonical write -- DO NOT run it without the
signed kickoff and the maintainer's go.

Policy:
  - Extract: regex country=([^;\\]|]+) on notes; strip whitespace + trailing ']'.
  - ISO-normalize via the EXPLICIT MAP below. An UNMAPPED value is HELD
    (printed `HELD <id> UNMAPPED_country:<raw>`), never guessed.
  - Conflict: if `jurisdiction` is populated and its country-prefix (the part
    before '-', e.g. US-DE -> US) DISAGREES with the extracted ISO, HELD
    (`HELD <id> CONFLICT_jurisdiction`); do NOT overwrite.
  - If `country` is already set on the row, skip (no re-write).
  - Only OK rows get a value; every other row keeps country empty.

Run (from repo root):
    py -3.13 tools/ftm/migrate_country.py            # dry-run (default)
    py -3.13 tools/ftm/migrate_country.py --apply     # GATED canonical write (the maintainer)

stdout is ASCII-only (Windows cp1252). All file IO is explicit UTF-8.
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import shutil
import sys
from pathlib import Path

# allow `py -3.13 tools/ftm/migrate_country.py` from repo root without PYTHONPATH
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wt import paths  # noqa

NEW_COL = "country"
ANCHOR_COL = "dunsCode"  # append `country` immediately after this (last) column

COUNTRY_RE = re.compile(r"country=([^;\]|]+)")

# EXPLICIT name -> ISO 3166-1 alpha-2. Keys are lowercased, whitespace-stripped.
# Extend here only; an unmapped value is HELD, never guessed.
ISO_MAP = {
    "cayman islands": "KY",
    "cayman": "KY",
    "united states": "US",
    "liberia": "LR",
    "iraq": "IQ",
    "palestine": "PS",
    "korea south": "KR",
    "costa rica": "CR",
    "uzbekistan": "UZ",
    "cambodia": "KH",
    "morocco": "MA",
    "palau": "PW",
    "marshall islands": "MH",
    "japan": "JP",
    "united arab emirates": "AE",
    "libya": "LY",
    "saudi arabia": "SA",
    "congo democratic republic of the": "CD",
    "angola": "AO",
    "kazakhstan": "KZ",
    "benin": "BJ",
    "burma": "MM",
    "venezuela": "VE",
    "ukraine": "UA",
    "canada": "CA",
    "nigeria": "NG",
    "guinea": "GN",
    "greece": "GR",
    "yemen": "YE",
    "cyprus": "CY",
    "panama": "PA",
    "somalia": "SO",
    "algeria": "DZ",
    "serbia": "RS",
    "lebanon": "LB",
    "qatar": "QA",
    "india": "IN",
}


def extract_raw(notes: str):
    """Return the cleaned raw country token, or None if absent."""
    m = COUNTRY_RE.search(notes or "")
    if not m:
        return None
    return m.group(1).strip().rstrip("]").strip()


def to_iso(raw: str):
    """ISO alpha-2 for a raw token, or None if UNMAPPED."""
    return ISO_MAP.get(raw.strip().lower())


def jurisdiction_prefix(jurisdiction: str) -> str:
    """Country-prefix of a jurisdiction code (US-DE -> US, KY -> KY)."""
    return (jurisdiction or "").strip().split("-", 1)[0].upper()


def plan(rows, fieldnames):
    """Compute per-row decisions. Returns (writes, held, held_lines).
    writes: list of (row, iso); held_lines: printable HELD strings."""
    writes = []
    held = []
    held_lines = []
    for r in rows:
        # already set -> skip silently (no re-write)
        if (r.get(NEW_COL) or "").strip():
            continue
        raw = extract_raw(r.get("notes") or "")
        if raw is None:
            continue
        iso = to_iso(raw)
        if iso is None:
            held.append(r)
            held_lines.append(f"HELD {r['id']} UNMAPPED_country:{raw}")
            continue
        jpref = jurisdiction_prefix(r.get("jurisdiction") or "")
        if jpref and jpref != iso:
            held.append(r)
            held_lines.append(
                f"HELD {r['id']} CONFLICT_jurisdiction "
                f"(jurisdiction={r.get('jurisdiction')!r} prefix={jpref} vs country={iso})"
            )
            continue
        writes.append((r, iso))
    return writes, held, held_lines


def build_fieldnames(header):
    """Insert NEW_COL right after ANCHOR_COL (append if anchor missing)."""
    if NEW_COL in header:
        return list(header)
    out = list(header)
    if ANCHOR_COL in out:
        out.insert(out.index(ANCHOR_COL) + 1, NEW_COL)
    else:
        out.append(NEW_COL)
    return out


def read_rows(path):
    with io.open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        return rows, reader.fieldnames


def write_rows(path, fieldnames, rows):
    # default lineterminator '\r\n' (CRLF) matches canon; explicit UTF-8.
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            # ensure the new column key exists on every row (empty by default)
            r.setdefault(NEW_COL, "")
            writer.writerow(r)


def run(apply: bool) -> int:
    w = sys.stdout.write
    rows, header = read_rows(paths.NODES)
    fieldnames = build_fieldnames(header)

    writes, held, held_lines = plan(rows, fieldnames)

    # populate only the OK rows; everyone else gets an empty NEW_COL
    write_ids = {id(r) for r, _ in writes}
    iso_by_id = {id(r): iso for r, iso in writes}
    for r in rows:
        if id(r) in write_ids:
            r[NEW_COL] = iso_by_id[id(r)]
        else:
            r.setdefault(NEW_COL, r.get(NEW_COL, "") or "")

    w(f"PLAN writes={len(writes)} held={len(held)} total={len(rows)}\n")
    for line in held_lines:
        w(line + "\n")

    if apply:
        bak = Path(str(paths.NODES) + ".bak.country")
        shutil.copy2(paths.NODES, bak)
        w(f"APPLY wrote backup {bak}\n")
        write_rows(paths.NODES, fieldnames, rows)
        w(f"APPLY wrote {paths.NODES} (header cols={len(fieldnames)})\n")
    else:
        out_dir = paths.WORK / "ftm_country"
        out_dir.mkdir(parents=True, exist_ok=True)
        staged = out_dir / "staged_nodes_v2.csv"
        write_rows(staged, fieldnames, rows)
        w(f"DRY-RUN wrote {staged} (header cols={len(fieldnames)}); data/ untouched\n")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description="Backfill nodes_v2 country column (dry-run default).")
    ap.add_argument("--apply", action="store_true",
                    help="GATED canonical write to data/nodes_v2.csv (the maintainer only).")
    args = ap.parse_args(argv)
    return run(apply=args.apply)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
