"""Wayback availability sweep: one archive.org/wayback/available query per
documents_v2 row, staged to work/wayback_diff.csv. Fetch-only — Job 3b.

    py -3.13 -m wt.sources.wayback.run_availability [--dry-run N]

Kickoff: the Wayback kickoff (SIGNED; hazards §4 and
batch plan §6 bind). Terminal lane: sandbox egress to archive.org is
proxy-blocked (kickoff §3 probe).

Gates, in order (any failure = stop, runlog written, nothing staged):
  1. documents_v2 identity: sha256 recorded to runlog (fills kickoff §3);
     row set must be exactly 380 unique S-ids including S81/S82 — the two
     T1-B batch Documents minted AFTER the kickoff's 378-row derivation
     (dated amendment in the kickoff). Any other delta = concurrent writer,
     stop. Every row must carry a url.
  2. schema gate on the first 5 responses (kickoff §3): JSON object with
     `url` + `archived_snapshots` (empty dict OR closest carrying
     url/timestamp/status/available). Mismatch = stop, re-plan; never adapt
     silently.

Sweep: <=1 req/s (BaseClient min_interval=1.0); backoff per hazard #5 — on
429/5xx sleep 10s, then 30s, then the row degrades to outcome=error and the
sweep continues; >=10 consecutive 429-walled rows = stop, checkpoint
preserved, re-run to resume. The url passes verbatim as the query param —
no trimming, no scheme rewriting (hazard #6). closest.status is recorded
verbatim and adjudicated by nobody tonight (hazard #4).

Writes (all UTF-8, all under work/ — nothing canonical):
  work/wayback_checkpoint.csv  one row per processed doc, flushed every 25
                               rows (kickoff §6 step 2); re-running skips
                               doc_ids already present
  work/wayback_diff.csv        doc_id, url, archive_url, snapshot_timestamp,
                               snapshot_status, outcome — document order,
                               written only when ALL rows are processed
  work/wayback_runlog.txt      sha256s, gate results, outcome counts,
                               fetched-at stamps

--dry-run N processes only N pending rows and routes checkpoint/diff/runlog
to work/tmp_wayback_dryrun* paths — a dry run never touches the live
checkpoint (hazard #2, GLEIF lesson).

STOPS after staging — no canonical writes, no Save Page Now calls, no new
S-id (§5 sign-off: per-row addendum notes carry provenance at apply).
Diff review is the maintainer's (kickoff §6: no step 4 without it).
"""
import argparse
import csv
import datetime
import hashlib
import sys
from collections import Counter
from urllib.parse import urlparse

import pandas as pd

from wt.paths import DOCUMENTS, WORK
from wt.sources._base.client import BaseClient, retry_on

API = "https://archive.org/wayback/available"
from wt.sources._base.rawcache import user_agent  # F10: the user agent is the user's
UA = user_agent()
EXPECTED_ROWS = 380           # 378 at kickoff signing + S81/S82 (T1-B mints)
POST_SIGNING_IDS = {"S81", "S82"}
SCHEMA_GATE_N = 5
CKPT_EVERY = 25
CKPT_COLS = ["doc_id", "url", "archive_url", "snapshot_timestamp",
             "snapshot_status", "outcome", "fetched_at", "detail"]
DIFF_COLS = ["doc_id", "url", "archive_url", "snapshot_timestamp",
             "snapshot_status", "outcome"]


class WaybackClient(BaseClient):
    """availability API transport: 1 req/s pacing, hazard-#5 backoff."""

    def __init__(self, session=None):
        super().__init__(
            session, min_interval=1.0, timeout=30, tries=3,
            retryable=retry_on({429}, any_5xx=True),
            backoff=lambda attempt, r: (10.0, 30.0)[attempt],
            exhaust_template="availability GET failed after {tries} tries: {url}",
            headers={"User-Agent": UA})

    def availability(self, url):
        # url passes verbatim; requests handles transport-level encoding only
        return self._get(API, params={"url": url})


def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _is_http_url(u):
    """Gate-1 scheme check (sec-hardening #4): a documents url must be http(s).
    A non-HTTP scheme (file:, ftp:, data:, javascript:) is refused before it can
    reach the availability API as a query param."""
    return urlparse(u).scheme in ("http", "https")


def _schema_check(js):
    """Kickoff §3 gate: url + archived_snapshots ({} or full closest)."""
    if not isinstance(js, dict):
        return False, "response is not a JSON object"
    if "url" not in js:
        return False, "missing top-level 'url'"
    snaps = js.get("archived_snapshots")
    if not isinstance(snaps, dict):
        return False, "'archived_snapshots' is not a dict"
    if snaps:
        closest = snaps.get("closest")
        if not isinstance(closest, dict):
            return False, "non-empty archived_snapshots without a closest dict"
        missing = {"url", "timestamp", "status", "available"} - set(closest)
        if missing:
            return False, f"closest missing keys: {sorted(missing)}"
    return True, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", type=int, default=0, metavar="N",
                    help="process only N pending rows; all outputs to "
                         "work/tmp_wayback_dryrun* paths")
    args = ap.parse_args()
    if args.dry_run:
        ckpt_path = WORK / "tmp_wayback_dryrun.csv"          # hazard #2 path
        diff_path = WORK / "tmp_wayback_dryrun_diff.csv"
        runlog_path = WORK / "tmp_wayback_dryrun_runlog.txt"
    else:
        ckpt_path = WORK / "wayback_checkpoint.csv"
        diff_path = WORK / "wayback_diff.csv"
        runlog_path = WORK / "wayback_runlog.txt"

    log = [f"Wayback availability sweep — start {_utcnow()}"
           + (f" [DRY-RUN n={args.dry_run}]" if args.dry_run else "")]

    def write_log():
        runlog_path.write_text("\n".join(log) + "\n", encoding="utf-8")
        print("\n".join(log))

    # Gate 1: input identity. sha256 fills the kickoff §3 slot; the row set
    # must be the kickoff's 378 plus exactly the two known post-signing mints.
    sha = hashlib.sha256(DOCUMENTS.read_bytes()).hexdigest()
    log.append(f"documents_v2.csv sha256 pre-run: {sha}")
    docs = pd.read_csv(DOCUMENTS, dtype=str, encoding="utf-8")
    ids = docs["id"].fillna("")
    urls = docs["sourceUrl"].fillna("")
    problems = []
    if len(docs) != EXPECTED_ROWS:
        problems.append(f"row count {len(docs)} != expected {EXPECTED_ROWS}")
    if ids.duplicated().any():
        problems.append(f"duplicate ids: {sorted(ids[ids.duplicated()])}")
    if not POST_SIGNING_IDS <= set(ids):
        problems.append(f"missing expected post-signing ids {sorted(POST_SIGNING_IDS)}")
    no_url = sorted(ids[urls.str.strip() == ""])
    if no_url:
        problems.append(f"rows without url: {no_url}")
    bad_scheme = sorted(ids[(urls.str.strip() != "") & ~urls.map(_is_http_url)])
    if bad_scheme:
        problems.append(f"rows with non-HTTP url scheme: {bad_scheme}")
    if problems:
        log += [f"INPUT GATE FAILED: {p}" for p in problems]
        write_log()
        sys.exit("INPUT GATE FAILED — documents_v2 is not the expected row set "
                 "(concurrent writer?); stop, diagnose, do not sweep.")
    log.append(f"input gate: PASS ({len(docs)} rows, all with url, "
               f"incl. {sorted(POST_SIGNING_IDS)} per kickoff amendment)")

    done = set()
    if ckpt_path.exists():
        done = set(pd.read_csv(ckpt_path, dtype=str)["doc_id"])
        log.append(f"resume: checkpoint already has {len(done)} rows; skipping those")
    pending = [(i, u) for i, u in zip(ids, urls) if i not in done]
    if args.dry_run:
        pending = pending[: args.dry_run]
    log.append(f"pending: {len(pending)} of {len(docs)}")

    import requests  # live driver; tests would inject a fake session instead

    client = WaybackClient()
    gate_remaining = SCHEMA_GATE_N
    gate_pass = 0
    consec_429 = 0
    n_done = 0
    new_file = not ckpt_path.exists()
    with open(ckpt_path, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(CKPT_COLS)
            fh.flush()
        for doc_id, url in pending:
            fetched_at = _utcnow()
            archive_url = snap_ts = snap_status = detail = ""
            try:
                js = client.availability(url)
                if gate_remaining > 0:
                    ok, why = _schema_check(js)
                    if not ok:
                        log.append(f"SCHEMA GATE FAILED on {doc_id}: {why}; "
                                   f"response={js!r:.500}")
                        fh.flush()
                        write_log()
                        sys.exit("SCHEMA GATE FAILED — stop, re-plan; never "
                                 "adapt silently (kickoff §3).")
                    gate_remaining -= 1
                    gate_pass += 1
                snaps = js.get("archived_snapshots") or {}
                closest = snaps.get("closest") or {}
                if closest.get("url"):
                    outcome = "found"
                    archive_url = str(closest.get("url", ""))
                    snap_ts = str(closest.get("timestamp", ""))
                    snap_status = str(closest.get("status", ""))  # verbatim, unadjudicated
                else:
                    outcome = "none"
                consec_429 = 0
            except requests.HTTPError as e:
                outcome = "error"
                code = e.response.status_code if e.response is not None else ""
                detail = f"HTTP {code}"
                consec_429 = consec_429 + 1 if code == 429 else 0
            except ValueError as e:
                # r.json() parse failure: inside the gate window this IS a
                # schema mismatch — stop rather than degrade.
                if gate_remaining > 0:
                    log.append(f"SCHEMA GATE FAILED on {doc_id}: body did not "
                               f"parse as JSON ({e})")
                    fh.flush()
                    write_log()
                    sys.exit("SCHEMA GATE FAILED — stop, re-plan; never adapt "
                             "silently (kickoff §3).")
                outcome = "error"
                detail = f"ValueError: {e}"[:200]
                consec_429 = 0
            except (RuntimeError, requests.RequestException) as e:
                outcome = "error"
                detail = f"{type(e).__name__}: {e}"[:200]
                consec_429 = 0
            w.writerow([doc_id, url, archive_url, snap_ts, snap_status,
                        outcome, fetched_at, detail])
            if detail:
                log.append(f"error row {doc_id}: {detail}")
            n_done += 1
            if n_done % CKPT_EVERY == 0:
                fh.flush()
                if n_done % 100 == 0:
                    log.append(f"progress: {n_done}/{len(pending)} {_utcnow()}")
            if gate_remaining == 0 and gate_pass == SCHEMA_GATE_N:
                log.append(f"schema gate (first {SCHEMA_GATE_N} responses): PASS {_utcnow()}")
                gate_pass = -1  # log once
            if consec_429 >= 10:
                fh.flush()
                log.append(f"429 WALL: {consec_429} consecutive 429-exhausted "
                           f"rows at {doc_id}; stopping per hazard #5. "
                           "Checkpoint preserved; re-run to resume.")
                write_log()
                sys.exit("429 WALL — run stopped, checkpoint written.")
        fh.flush()

    ck = pd.read_csv(ckpt_path, dtype=str).fillna("")
    counts = Counter(ck["outcome"])
    log.append(f"checkpoint totals: {len(ck)} rows, "
               f"found/none/error = {counts.get('found', 0)}/"
               f"{counts.get('none', 0)}/{counts.get('error', 0)}")

    if not args.dry_run and len(ck) < len(docs):
        log.append("INCOMPLETE — not staging a partial diff; re-run to resume.")
        write_log()
        sys.exit(f"checkpoint has {len(ck)}/{len(docs)} rows; diff not staged.")

    # Stage in document order; diff carries exactly the kickoff §1 columns.
    diff = (docs[["id"]].rename(columns={"id": "doc_id"})
            .merge(ck[CKPT_COLS[:6]], on="doc_id",
                   how="left" if args.dry_run else "inner"))
    if args.dry_run:
        diff = diff[diff["outcome"].fillna("") != ""].fillna("")
    diff.to_csv(diff_path, index=False, encoding="utf-8")
    dsha = hashlib.sha256(diff_path.read_bytes()).hexdigest()
    log.append(f"staged {diff_path.name}: {len(diff)} rows")
    log.append(f"diff sha256: {dsha}")
    log.append(f"finished {_utcnow()}")
    log.append("STAGED ONLY — no canonical writes, no Save Page Now, no new "
               "S-id. Diff review is the maintainer's (kickoff §6 step 4).")
    write_log()


if __name__ == "__main__":
    main()
