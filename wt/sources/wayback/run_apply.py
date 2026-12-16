"""Wayback archive_url APPLY (Job 3c) — pilot + remainder legs.

    py -3.13 -m wt.sources.wayback.run_apply --leg pilot       # 50 pilot doc_ids
    py -3.13 -m wt.sources.wayback.run_apply --leg remainder   # the rest (+S95 iff its snapshot GET is 200)

Fills empty `archive_url` + appends a per-row addendum note on documents_v2.csv.
UPDATE-only, append-only — no ADDs, no new S-id, no batch Document (kickoff §5
sign-off). Terminal lane per the two-lane division (canonical applies execute terminal-side).

Kickoff: the Wayback kickoff (all amendments bind — the
2026-06-12 review-approval amendment: recoveries, S95 held, placeholder
reclassification). Brief: job 3c of an earlier job list.

Effective apply set = diff `found` rows + the 4 amendment recoveries, MINUS S95
(held for its own verification). The pilot leg applies exactly the 50 doc_ids in
wayback_pilot50.csv; the remainder leg applies the effective set minus those 50,
plus S95 IFF a single GET to its snapshot URL returns 200 (else S95 is excluded
and recorded for the Save-Page-Now pass — never applied on a non-200).

Gates, in order (any failure = stop, runlog written, canonical untouched):
  1. Input identity. sha256 of the three work/ inputs must equal the brief's
     values; sha256 of documents_v2 must equal the leg's concurrent-writer
     baseline (pilot: kickoff §3 pre-run hash; remainder: the post-pilot hash).
     Any mismatch = stop (tampered input, concurrent writer, or wrong leg order).
  2. Effective set built; the leg's target id set derived and checked present in
     the effective set with a non-empty archive_url.
  3. Field-overwrite scan. Every target row's archive_url cell must currently be
     empty (fill-empty invariant; a populated cell = stop, never overwrite).

Write mechanics: documents_v2 is parsed with the csv module (string cells —
avoids the pandas empty-cell NaN trap) and re-serialized QUOTE_MINIMAL + CRLF, a
round-trip verified byte-identical to canonical, so the ONLY byte changes are the
target rows' archive_url + notes cells. A leg-specific .bak is written before the
canonical write; the write goes to a temp sibling and os.replace()s into place
atomically; the on-disk result is re-asserted, and any deviation stops the run.

Expected-delta assertions BEFORE write (kickoff §7):
  - documents_v2 row count delta exactly 0;
  - modified rows == the leg's enumerated target ids, and ONLY archive_url+notes
    cells change (every other cell byte-identical to the pre-write row);
  - nodes / edges core+leaf / deals byte-identical by hash.

STOPS after staging + verification. The remainder leg makes no Save Page Now
calls and mints no S-id; the kickoff completion block waits for the maintainer's confirm.
"""
import argparse
import copy
import csv
import datetime
import hashlib
import io
import os
import subprocess
import sys

from wt.paths import (DOCUMENTS, NODES, EDGES, EDGES_LEAF, DEALS, WORK, ROOT)

# --- expected input identities (brief Job 3c pre-conditions; abort on drift) ---
INPUT_SHA = {
    "wayback_diff.csv":
        "2e0d65dd8e9884b460f7f49eb3b76dbed3b28070a0f4581c2ffbab0b2a17d23b",
    "wayback_diff_amendments.csv":
        "ffd38bc38d06a751d4c3578c4258b3e0cd7c6a7d5d45a19aac531ec6b62405e3",
    "wayback_pilot50.csv":
        "6d5c03cb32d98d97940f1fd2255762002ad7bbe8b623a5c01159ba74f0a865a7",
}
# concurrent-writer baselines: documents_v2 must equal the leg's expected pre-state.
DOCS_BASELINE_PILOT = "c10949ddbf52bee73a2dc483bc7f64f53dd5ea5baffc05133bf73f59f595dbab"
DOCS_BASELINE_REMAINDER = "ec57491048cdc8fde0c4bff29f080a5598b7d4fe7286dd7977e2b1b47eaed91f"
HELD_FOR_REMAINDER = {"S95"}     # the one 202 row — applied on the remainder leg ONLY if its snapshot GET is 200
NOTE_TPL = "[WAYBACK 2026-06-12: archive_url from availability API; snapshot {ts}]"
from wt.sources._base.rawcache import user_agent  # F10: the user agent is the user's
UA = user_agent()

DIFF_CSV = WORK / "wayback_diff.csv"
AMEND_CSV = WORK / "wayback_diff_amendments.csv"
PILOT_CSV = WORK / "wayback_pilot50.csv"
TMP = DOCUMENTS.parent / (DOCUMENTS.name + ".tmp")

OTHER_CANON = {"nodes_v2.csv": NODES, "edges_v2.csv": EDGES,
               "edges_v2_leaf.csv": EDGES_LEAF, "deals_v2.csv": DEALS}

# per-leg config: baseline hash, .bak name, staged diff + runlog paths
LEGS = {
    "pilot": {
        "baseline": DOCS_BASELINE_PILOT,
        "bak": DOCUMENTS.parent / (DOCUMENTS.name + ".pre_wayback.bak"),
        "diff": WORK / "wayback_apply_pilot_diff.csv",
        "runlog": WORK / "wayback_apply_pilot_runlog.txt",
    },
    "remainder": {
        "baseline": DOCS_BASELINE_REMAINDER,
        "bak": DOCUMENTS.parent / (DOCUMENTS.name + ".pre_wayback_remainder.bak"),
        "diff": WORK / "wayback_apply_remainder_diff.csv",
        "runlog": WORK / "wayback_apply_remainder_runlog.txt",
    },
}


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _read_dicts(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _serialize(rows):
    """csv QUOTE_MINIMAL + CRLF — verified byte-identical to canonical."""
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


# The snapshot GET never leaves the archive: an archive_url cell is data, and neither it nor a
# redirect may aim the request at an address on the operator's own network. Every hop,
# the first included, must be http(s) on an Internet Archive host, on its default port, with no
# credentials in the URL. Redirects are followed one at a time, at most MAX_REDIRECTS.
ARCHIVE_HOSTS = frozenset({"web.archive.org", "archive.org", "wayback.archive.org"})
MAX_REDIRECTS = 5


def _archive_url_ok(url):
    from urllib.parse import urlsplit
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        return False
    return (p.scheme in ("http", "https") and (p.hostname or "").lower() in ARCHIVE_HOSTS
            and p.username is None and p.password is None and port in (None, 80, 443))


def _verify_snapshot(url, get=None):
    """One GET to a snapshot URL (hazard #1: single attempt, no retry loop).
    Returns (ok, detail) where ok is True only on a final 200 from an archive host."""
    from urllib.parse import urljoin
    import requests
    get = get or requests.get
    if not _archive_url_ok(url):
        return False, f"refused: not an Internet Archive URL ({url[:120]})"
    try:
        for _ in range(MAX_REDIRECTS + 1):
            r = get(url, allow_redirects=False, timeout=30, headers={"User-Agent": UA})
            location = r.headers.get("Location") if r.status_code in (301, 302, 303, 307, 308) else None
            if not location:
                return r.status_code == 200, f"HTTP {r.status_code} (final url {url})"
            url = urljoin(url, location)
            if not _archive_url_ok(url):
                return False, f"refused: redirect off the Internet Archive ({url[:120]})"
        return False, f"refused: more than {MAX_REDIRECTS} redirects"
    except requests.RequestException as e:
        return False, f"{type(e).__name__}: {e}"[:200]


def _state(label, log):
    """Run state.py against data/ and fold its output into the runlog."""
    log.append(f"--- state.py ({label}) {_utcnow()} ---")
    try:
        out = subprocess.run(
            [sys.executable, str(ROOT / "state.py"), "--dir", str(DOCUMENTS.parent)],
            capture_output=True, text=True, timeout=300)
        log.append(out.stdout.rstrip())
        if out.returncode != 0:
            log.append(f"state.py exit {out.returncode}; stderr:\n{out.stderr.rstrip()}")
    except Exception as e:                       # structural check is evidence, not a gate
        log.append(f"state.py invocation failed: {type(e).__name__}: {e}")
    log.append("--- end state.py ---")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leg", choices=sorted(LEGS), default="pilot",
                    help="pilot = the 50 wayback_pilot50.csv ids; "
                         "remainder = effective set minus the pilot (+S95 iff 200)")
    args = ap.parse_args()
    cfg = LEGS[args.leg]
    BAK, APPLY_DIFF, RUNLOG = cfg["bak"], cfg["diff"], cfg["runlog"]
    baseline = cfg["baseline"]

    log = [f"Wayback apply — {args.leg.upper()} leg (Job 3c) — start {_utcnow()}"]

    def write_log():
        RUNLOG.write_text("\n".join(log) + "\n", encoding="utf-8")
        print("\n".join(log))

    def die(msg):
        log.append(f"STOP: {msg}")
        write_log()
        sys.exit(msg)

    # ---- Gate 1: input identity -------------------------------------------
    for name, expected in INPUT_SHA.items():
        got = _sha(WORK / name)
        log.append(f"input {name} sha256: {got}")
        if got != expected:
            die(f"{name} sha256 {got} != expected {expected} (tampered input).")
    docs_sha_pre = _sha(DOCUMENTS)
    log.append(f"documents_v2.csv sha256 pre-apply: {docs_sha_pre}")
    if docs_sha_pre != baseline:
        die(f"documents_v2 sha256 {docs_sha_pre} != {args.leg} baseline {baseline} "
            "(concurrent writer or wrong leg order); stop, diagnose, do not apply.")
    other_pre = {name: _sha(p) for name, p in OTHER_CANON.items()}
    for name, h in other_pre.items():
        log.append(f"{name} sha256 pre-apply: {h}")
    log.append("input gate: PASS (3 work inputs + documents baseline verified)")

    # ---- Gate 2: build effective apply set, derive the leg's target set ----
    diff = _read_dicts(DIFF_CSV)
    amend = _read_dicts(AMEND_CSV)
    pilot_rows = _read_dicts(PILOT_CSV)
    diff_by_id = {r["doc_id"]: r for r in diff}

    effective = {}                               # doc_id -> (archive_url, ts, status, origin)
    for r in diff:
        if r["outcome"] == "found":
            effective[r["doc_id"]] = (r["archive_url"], r["snapshot_timestamp"],
                                      r["snapshot_status"], "diff")
    for r in amend:                              # 4 recoveries — supply archive data for flake rows
        did = r["doc_id"]
        if did in effective:
            die(f"recovery {did} already a found row in the diff (unexpected overlap).")
        effective[did] = (r["archive_url"], r["snapshot_timestamp"],
                          r["snapshot_status"], f"recovery<-{r['copy_from']}")
    for held in HELD_FOR_REMAINDER:              # S95 enters only via its own GET gate, below
        effective.pop(held, None)
    log.append(f"effective apply set: {len(effective)} rows "
               f"(diff found + {len(amend)} recoveries - {sorted(HELD_FOR_REMAINDER)} held)")

    pilot = [r["doc_id"] for r in pilot_rows]
    if len(pilot) != 50:
        die(f"pilot has {len(pilot)} ids, expected 50.")
    if len(set(pilot)) != len(pilot):
        die("pilot has duplicate doc_ids.")
    pilot_set = set(pilot)
    if pilot_set & HELD_FOR_REMAINDER:
        die(f"pilot contains held ids {sorted(pilot_set & HELD_FOR_REMAINDER)}.")
    missing = [d for d in pilot if d not in effective]
    if missing:
        die(f"pilot ids not in effective set: {missing}.")

    if args.leg == "pilot":
        target = pilot
    else:
        # remainder = effective set minus the already-applied pilot ids
        target = sorted(set(effective) - pilot_set)
        log.append(f"remainder base: {len(target)} rows (effective {len(effective)} - pilot 50)")
        # S95 mini-gate: one GET to its snapshot URL; 200 -> include, else queue to SPN
        s_id = sorted(HELD_FOR_REMAINDER)[0]
        s_row = diff_by_id.get(s_id)
        if s_row is None or not s_row.get("archive_url"):
            log.append(f"{s_id}: no snapshot url in diff; excluded, queued for SPN pass.")
        else:
            ok, detail = _verify_snapshot(s_row["archive_url"])
            log.append(f"{s_id} snapshot GET ({s_row['archive_url']}): {detail}")
            if ok:
                effective[s_id] = (s_row["archive_url"], s_row["snapshot_timestamp"],
                                   s_row["snapshot_status"], "held-202-verified")
                target.append(s_id)
                log.append(f"{s_id}: snapshot 200 -> INCLUDED in remainder.")
            else:
                log.append(f"{s_id}: snapshot not 200 -> EXCLUDED, recorded for the "
                           "Save-Page-Now pass (never applied on a non-200).")

    target_set = set(target)
    no_au = [d for d in target if not effective[d][0]]
    if no_au:
        die(f"target ids with empty archive_url in effective set: {no_au}.")
    log.append(f"target gate: PASS ({len(target)} {args.leg} ids, all in effective set "
               "with archive_url)")

    # ---- load documents_v2 (string cells; byte-faithful) ------------------
    with open(DOCUMENTS, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if _serialize(rows) != DOCUMENTS.read_bytes():
        die("csv round-trip not byte-identical to documents_v2 — refusing to "
            "rewrite (quoting/lineterminator drift).")
    header = rows[0]
    idx = {c: header.index(c) for c in ("id", "sourceUrl", "archive_url", "notes")}
    by_id = {}
    for i, r in enumerate(rows[1:], start=1):
        by_id[r[idx["id"]]] = i
    orig_count = len(rows) - 1

    # ---- Gate 3: field-overwrite scan (fill-empty invariant) --------------
    for d in target:
        if d not in by_id:
            die(f"target id {d} not present in documents_v2.")
        cur = rows[by_id[d]][idx["archive_url"]]
        if cur.strip() != "":
            die(f"{d} archive_url already populated ({cur!r}); fill-empty only, stop.")
    log.append(f"field-overwrite gate: PASS (all {len(target)} archive_url cells empty)")

    _state("pre-apply", log)

    # ---- apply in memory --------------------------------------------------
    new_rows = copy.deepcopy(rows)
    applied = []                                 # for the staged apply diff
    for d in target:
        i = by_id[d]
        au, ts, status, origin = effective[d]
        old_notes = new_rows[i][idx["notes"]]
        note = NOTE_TPL.format(ts=ts)
        new_notes = (old_notes + " " + note) if old_notes else note
        new_rows[i][idx["archive_url"]] = au
        new_rows[i][idx["notes"]] = new_notes
        applied.append({
            "doc_id": d, "url": rows[i][idx["sourceUrl"]], "archive_url": au,
            "snapshot_timestamp": ts, "snapshot_status": status,
            "origin": origin, "note_added": note})

    # ---- expected-delta assertions BEFORE write (kickoff §7) --------------
    if len(new_rows) - 1 != orig_count:
        die(f"row count delta {len(new_rows) - 1 - orig_count} != 0.")
    modified = [i for i in range(len(rows)) if rows[i] != new_rows[i]]
    modified_ids = {new_rows[i][idx["id"]] for i in modified}
    if modified_ids != target_set:
        die(f"modified id set != target set; "
            f"unexpected={sorted(modified_ids - target_set)}, "
            f"missing={sorted(target_set - modified_ids)}.")
    if len(modified) != len(target):
        die(f"modified row count {len(modified)} != target {len(target)}.")
    allowed = {idx["archive_url"], idx["notes"]}
    for i in modified:
        changed = {c for c in range(len(header)) if rows[i][c] != new_rows[i][c]}
        if not changed <= allowed:
            die(f"row {new_rows[i][idx['id']]} changed cells "
                f"{sorted(changed - allowed)} outside archive_url/notes.")
        if rows[i][idx["archive_url"]].strip() != "":      # fill-empty re-check
            die(f"row {new_rows[i][idx['id']]} archive_url was not empty pre-write.")
        if not new_rows[i][idx["notes"]].endswith("]"):
            die(f"row {new_rows[i][idx['id']]} note addendum malformed.")
        old_notes = rows[i][idx["notes"]]
        if old_notes and not new_rows[i][idx["notes"]].startswith(old_notes):
            die(f"row {new_rows[i][idx['id']]} dropped prior notes (not append-only).")
    log.append(f"expected-delta assertions: PASS (row delta 0; {len(modified)} rows "
               "modified == target set; only archive_url+notes cells changed; "
               "notes append-only)")

    # ---- backup + atomic write -------------------------------------------
    if BAK.exists():
        die(f"{BAK.name} already exists — prior apply? refusing to clobber backup.")
    BAK.write_bytes(DOCUMENTS.read_bytes())
    log.append(f"backup written: {BAK.name} (sha256 {_sha(BAK)})")

    payload = _serialize(new_rows)
    TMP.write_bytes(payload)
    # re-read the temp from disk and re-assert before swapping it into place
    with open(TMP, encoding="utf-8", newline="") as fh:
        disk_rows = list(csv.reader(fh))
    if disk_rows != new_rows:
        TMP.unlink()
        die("on-disk temp does not match the asserted in-memory rows; aborting.")
    os.replace(TMP, DOCUMENTS)
    log.append("documents_v2.csv written (atomic replace).")

    # ---- post-write verification -----------------------------------------
    docs_sha_post = _sha(DOCUMENTS)
    log.append(f"documents_v2.csv sha256 post-apply: {docs_sha_post}")
    for name, p in OTHER_CANON.items():
        h = _sha(p)
        if h != other_pre[name]:
            die(f"{name} changed during apply ({other_pre[name]} -> {h}); "
                "investigate (canonical should be byte-identical).")
    log.append("other canonical (nodes/edges/leaf/deals): byte-identical by hash PASS")
    # every non-modified row must equal the .bak; modified rows carry the fills
    with open(BAK, encoding="utf-8", newline="") as fh:
        bak_rows = list(csv.reader(fh))
    with open(DOCUMENTS, encoding="utf-8", newline="") as fh:
        final_rows = list(csv.reader(fh))
    if len(final_rows) != len(bak_rows):
        die("post-write row count differs from backup.")
    post_mod = [i for i in range(len(bak_rows)) if bak_rows[i] != final_rows[i]]
    if {final_rows[i][idx["id"]] for i in post_mod} != target_set:
        die("post-write modified set != target set.")
    log.append(f"post-write row diff vs .bak: {len(post_mod)} rows == target set PASS")

    _state("post-apply", log)

    # ---- stage the applied-rows diff -------------------------------------
    cols = ["doc_id", "url", "archive_url", "snapshot_timestamp",
            "snapshot_status", "origin", "note_added"]
    with open(APPLY_DIFF, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(applied)
    log.append(f"staged {APPLY_DIFF.name}: {len(applied)} applied rows "
               f"(sha256 {_sha(APPLY_DIFF)})")

    log.append(f"finished {_utcnow()}")
    if args.leg == "pilot":
        log.append("PILOT COMPLETE — 50 rows applied, verified. STOPPED after the "
                   "pilot: no remainder, no S95, no Save Page Now, no new S-id. "
                   "Remainder waits on the maintainer's pilot review (kickoff §6 stop-and-wait).")
    else:
        log.append(f"REMAINDER COMPLETE — {len(target)} rows applied, verified. "
                   "STOPPED after staging+verification: no Save Page Now, no new "
                   "S-id. Kickoff completion block waits for the maintainer's confirm.")
    write_log()


if __name__ == "__main__":
    main()
