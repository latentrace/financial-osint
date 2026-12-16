"""FARA foreign-principal cache mode (additive; 2026-09-10).

`run_fara.py` fetches foreign principals ONLY for the registrants its name gate
matched, so a question of the other polarity -- is any name on OUR list a
foreign principal of SOME active registrant -- had no driver path. This mode
walks every registration number in a served registrant list and caches the
per-registrant foreign-principal endpoint, one JSON file per registrant, then
flattens the cache to one CSV row per (registrant, foreign principal).

    py -3.13 -m wt.sources.fara.run_fara_fp_cache --regs-from work/<job>/registrants_active.json \
        --fp-cache work/<job>/fp_cache [--csv work/<job>/fp_active_all.csv] [--only 90432,90431]

Transport is the frozen FaraClient (2.1 s spacing, 429/503 backoff, and the
eight-try 404 retry the endpoint's ~50 percent transient-404 flake needs); this
module never shortens it. A 404 that persists past every try is written as an
EMPTY list with the tries recorded, never as a missing file, so a resume can
tell a genuine empty set from a fetch that never completed. A transport exhaust
(RuntimeError) or a non-404 HTTP error writes NO file and lands in
errors.jsonl, so the next run retries exactly those; N consecutive errors stop
the loop (a 429/503 storm is a STOP, never a retry-loop).

Writes only under --fp-cache / --csv. Reads no canon. Mints nothing. Every
served field is untrusted data (the registrant's own free-text spelling).
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

CSV_COLS = ["reg_number", "registrant_name", "foreign_principal", "country"]


def _ascii(s):
    return str(s).encode("ascii", "replace").decode("ascii")


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _StatusTap:
    """Wraps the client's session so the HTTP status sequence behind one
    registrant's fetch is observable from OUTSIDE the frozen transport
    (tries = number of responses seen). Delegates get() unchanged; shares the
    session's headers object so BaseClient's Accept header stays in force."""

    def __init__(self, inner):
        self._inner = inner
        self.headers = inner.headers
        self.statuses = []

    def get(self, url, **kw):
        r = self._inner.get(url, **kw)
        self.statuses.append(r.status_code)
        return r


def _tap(client):
    if not isinstance(client.s, _StatusTap):
        client.s = _StatusTap(client.s)
    return client.s


def load_registrants(path):
    """[(reg_number, name)] from the served Active registrant list (the
    efile.fara.gov JSON, keys Registration_Number / Name), in file order."""
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    out = []
    for r in rows:
        reg = r.get("Registration_Number", r.get("REG_NUMBER", ""))
        name = r.get("Name", r.get("REGISTRANT_NAME", ""))
        reg = str(reg or "").strip()
        if reg:
            out.append((reg, str(name or "").strip()))
    return out


def fetch_one(client, reg):
    """One registrant through the frozen retry path; returns
    (rows, keys, statuses) where statuses is the HTTP sequence observed."""
    tap = _tap(client)
    n0 = len(tap.statuses)
    rows, keys = client.foreign_principals_for(reg)
    return rows, keys, tap.statuses[n0:]


def _record(reg, name, rows, keys, statuses):
    return {"reg_number": reg, "registrant_name": name, "fetched_at": _now(),
            "tries": len(statuses), "statuses": list(statuses),
            "row_count": len(rows), "keys": list(keys), "rows": rows}


def _write_record(outdir, rec):
    """Atomic per-registrant checkpoint: tmp file then os.replace, so a crash
    mid-write can never leave a truncated file that a resume would trust."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    final = outdir / f"{rec['reg_number']}.json"
    tmp = outdir / f"{rec['reg_number']}.json.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, ensure_ascii=True, indent=1)
    os.replace(tmp, final)
    return final


def _valid_cache(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and isinstance(d.get("rows"), list) and "tries" in d


def cache_all(regs, outdir, client, max_consecutive_errors=3, log=print):
    """Walk regs, skip registrants already cached (resume), checkpoint each
    fetched one. Returns the summary counts; summary['stopped'] is True when
    the consecutive-error stop fired (rerun to resume)."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    summary = {"total": len(regs), "cached": 0, "skipped": 0, "empty": 0,
               "errors": 0, "stopped": False}
    consec = 0
    for i, (reg, name) in enumerate(regs, 1):
        if _valid_cache(outdir / f"{reg}.json"):
            summary["skipped"] += 1
            continue
        try:
            rows, keys, statuses = fetch_one(client, reg)
        except (requests.RequestException, RuntimeError) as e:
            summary["errors"] += 1
            consec += 1
            entry = {"reg_number": reg, "registrant_name": name, "at": _now(),
                     "error": f"{type(e).__name__}: {e}"}
            with open(outdir / "errors.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=True) + "\n")
            log(_ascii(f"[{i}/{len(regs)}] {reg} ERROR {type(e).__name__} "
                       f"(consecutive={consec})"))
            if consec >= max_consecutive_errors:
                summary["stopped"] = True
                log(_ascii(f"STOP: {consec} consecutive transport errors; "
                           f"rerun to resume from the cache"))
                break
            continue
        consec = 0
        _write_record(outdir, _record(reg, name, rows, keys, statuses))
        summary["cached"] += 1
        if not rows:
            summary["empty"] += 1
        log(_ascii(f"[{i}/{len(regs)}] {reg} rows={len(rows)} tries={len(statuses)} "
                   f"{name[:40]}"))
    return summary


def build_csv(cache_dir, regs, out_path):
    """Flatten the cache to one row per (registrant, foreign principal),
    sorted by registration number then principal. Returns rows written."""
    cache_dir = Path(cache_dir)
    rows = []
    for reg, name in regs:
        p = cache_dir / f"{reg}.json"
        if not _valid_cache(p):
            continue
        with open(p, encoding="utf-8") as fh:
            rec = json.load(fh)
        for r in rec["rows"]:
            rows.append({"reg_number": reg, "registrant_name": name,
                         "foreign_principal": str(r.get("FP_NAME", "") or "").strip(),
                         "country": str(r.get("COUNTRY_NAME", "") or "").strip()})
    rows.sort(key=lambda r: (int(r["reg_number"]) if r["reg_number"].isdigit()
                             else 10 ** 9, r["reg_number"], r["foreign_principal"]))
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def run_probe(client, reg, log=print, cache_dir=None, name=""):
    """Known-answer probe: fetch one registrant, print its rows (ASCII), return
    them; with cache_dir the same fetch is checkpointed so the loop skips it."""
    rows, keys, statuses = fetch_one(client, reg)
    log(_ascii(f"probe reg={reg} rows={len(rows)} tries={len(statuses)} statuses={statuses}"))
    for r in rows:
        log(_ascii(f"  FP_NAME={r.get('FP_NAME', '')!r} COUNTRY_NAME={r.get('COUNTRY_NAME', '')!r}"))
    if cache_dir is not None:
        _write_record(cache_dir, _record(reg, name, rows, keys, statuses))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="FARA foreign-principal cache mode (additive)")
    ap.add_argument("--regs-from", required=True,
                    help="served Active registrant list JSON (Registration_Number/Name)")
    ap.add_argument("--fp-cache", required=True, help="cache dir: one <reg>.json per registrant")
    ap.add_argument("--csv", default=None, help="flatten the cache to this CSV after the loop")
    ap.add_argument("--only", default="", help="comma-separated registration numbers: probe "
                    "and cache just these (known-answer gate), print their rows")
    ap.add_argument("--limit", type=int, default=0, help="stop after N registrants (smoke)")
    ap.add_argument("--max-consecutive-errors", type=int, default=3)
    a = ap.parse_args(argv)

    regs = load_registrants(a.regs_from)
    print(f"registrants loaded: {len(regs)} from {a.regs_from}", flush=True)
    from wt.sources.fara.fara_client import FaraClient
    client = FaraClient()

    if a.only:
        want = {x.strip() for x in a.only.split(",") if x.strip()}
        name_of = dict(regs)
        for reg in sorted(want):
            run_probe(client, reg, cache_dir=a.fp_cache, name=name_of.get(reg, ""))
        return 0

    if a.limit:
        regs = regs[:a.limit]
    summary = cache_all(regs, a.fp_cache, client, a.max_consecutive_errors,
                        log=lambda s: print(s, flush=True))
    print(f"cache summary: {summary}", flush=True)
    if a.csv:
        n = build_csv(a.fp_cache, regs, a.csv)
        print(f"wrote {n} (registrant, foreign principal) rows -> {a.csv}", flush=True)
    return 2 if summary["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
