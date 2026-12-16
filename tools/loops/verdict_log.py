#!/usr/bin/env python3
"""verdict_log -- the gate verdict ledger (Hermes `maestro`-inspired build, 2026-06-28).

One append-only row per GATE decision (adjudication / canon-write / evidence-batch),
populated from the hard gates we already run -- the Loop-Honesty hard-signal inversion applied to the gate instead of the run.
It is the durable, queryable record BEHIND the post-commit phone digest:
"for this commit, what was claimed, what verified it, who approved, how to reverse."

Design + open questions (backfill? its own ADR?): an earlier draft design note.

Posture (non-negotiable): this RECORDS verdicts; it never MAKES one. It is detection +
audit, never a gate (the autonomy boundary/012/018 unchanged). append_row refuses-closed on an
off-vocab row. No adjudication is ever automated.

API: validate_rows / guard (fail-closed vocab), success_signal_from_verifiers (the
verdict-row -> cycle_log success_signal bridge), append_row (validate-then-write),
print_verdict_block (the loop_check summary line).
"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERDICT_LOG = ROOT / "inputs" / "verdict_log.csv"

VERDICT_HEADER = [
    "ts", "gate_id", "gate_type", "run_id", "claim", "evidence_ref",
    "verifier", "verdict", "reversal_ref", "commit_sha", "note",
    # a judge hold
    # the maintainer overruled as wrong, with his reason. Counted per period by cycle_report so the
    # judge's false-hold rate is measured beside its escaped-error rate. The live
    # ledger keeps its legacy width until `widen()` is run once, explicitly; existing rows
    # are never rewritten (see append_row).
    "overruled", "overruled_why",
]
LEGACY_WIDTH = 11
OVERRULED_VOCAB = {"", "yes"}

# Fail-closed controlled vocabularies (off-vocab -> guard sys.exit(2) / append refuses).
GATE_TYPE_VOCAB = {"adjudication", "canon-write", "evidence-batch"}
VERDICT_VOCAB = {"match", "mismatch", "approved", "rejected", "held"}
# Every verifier in our model is a HARD (deterministic or human) signal; `;`-joined,
# possibly empty.
VERIFIER_VOCAB = {"expected-delta", "state.py", "suite", "neo4j", "refuter", "the maintainer"}
HARD_VERIFIERS = set(VERIFIER_VOCAB)
_PASS_VERDICTS = {"match", "approved"}


# --- pure helpers (no I/O) --------------------------------------------------

def _verifiers(val):
    """A `;`-joined verifier cell -> list of non-empty tokens. Pure."""
    return [t.strip() for t in (val or "").split(";") if t.strip()]


def validate_rows(rows):
    """(row_id, field, value) for every vocab violation; row_id is gate_id. Checks ONLY
    gate_type, verdict, and each verifier token. Free-text fields are never checked. Pure."""
    viol = []
    for r in rows:
        rid = r.get("gate_id", "?")
        if (r.get("gate_type") or "") not in GATE_TYPE_VOCAB:
            viol.append((rid, "gate_type", r.get("gate_type", "")))
        if (r.get("verdict") or "") not in VERDICT_VOCAB:
            viol.append((rid, "verdict", r.get("verdict", "")))
        for tok in _verifiers(r.get("verifier")):
            if tok not in VERIFIER_VOCAB:
                viol.append((rid, "verifier", tok))
        over = (r.get("overruled") or "")
        if over not in OVERRULED_VOCAB:
            viol.append((rid, "overruled", over))
        elif over == "yes" and not (r.get("overruled_why") or "").strip():
            viol.append((rid, "overruled_why", r.get("overruled_why") or ""))
    return viol


def guard(rows):
    """Fail-closed gate: print the offenders and sys.exit(2) on any violation, else None."""
    viol = validate_rows(rows)
    if viol:
        print("VERDICT VOCAB FAIL:", viol)
        sys.exit(2)
    return None


def success_signal_from_verifiers(verifiers, verdict):
    """The verdict-row -> cycle_log `success_signal` bridge (Loop-Honesty 5.2 anchors):
    a PASSING verdict (match/approved) with >=2 hard verifiers -> 5, exactly one -> 4,
    none -> 2 (clean but nothing hard). A non-passing verdict (mismatch/rejected/held)
    carries NO success signal -> 0 (the failure axis is scored separately). Pure."""
    if (verdict or "") not in _PASS_VERDICTS:
        return 0
    h = sum(1 for v in verifiers if v in HARD_VERIFIERS)
    return 5 if h >= 2 else (4 if h == 1 else 2)


# --- I/O --------------------------------------------------------------------

def _ends_with_newline(p):
    """True iff the file's last byte is \\n. Caller guarantees the file exists non-empty."""
    with open(p, "rb") as f:
        f.seek(-1, 2)
        return f.read(1) == b"\n"


def append_row(fields, path=VERDICT_LOG):
    """Validate-then-write one verdict row (refuse-closed: an off-vocab row raises
    ValueError and writes nothing). Writes the header on first use. The ONLY writer.
    Heals a missing trailing newline before appending, else the new row glues onto the
    last line."""
    row = {c: str(fields.get(c, "")) for c in VERDICT_HEADER}
    viol = validate_rows([row])
    if viol:
        raise ValueError(f"verdict_log: refusing off-vocab row: {viol}")
    path = Path(path)
    new = not path.exists() or path.stat().st_size == 0
    path.parent.mkdir(parents=True, exist_ok=True)
    # Width-aware: a legacy 11-column file takes legacy-width rows; a row
    # CARRYING an overrule refuses against it rather than dropping the observation. widen()
    # is the one-time, explicit migration; existing rows are never rewritten by an append.
    fieldnames = VERDICT_HEADER
    if not new and _is_legacy(path):
        if row["overruled"] or row["overruled_why"]:
            raise ValueError("verdict_log: %s still has the legacy %d-column header but the row "
                             "carries an overrule; run verdict_log.widen(path) once first "
                             "(adds the two columns, pads existing rows, changes no value)"
                             % (path, LEGACY_WIDTH))
        fieldnames = VERDICT_HEADER[:LEGACY_WIDTH]
        row = {c: row[c] for c in fieldnames}
    if not new and not _ends_with_newline(path):
        with open(path, "ab") as f:
            f.write(b"\n")
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow(row)


def _is_legacy(path):
    with open(path, encoding="utf-8", newline="") as f:
        header = next(csv.reader(f), [])
    return "overruled" not in header


def widen(path=VERDICT_LOG):
    """One-time migration: add the overrule columns to a legacy file and pad every existing
    row with two empty cells. Values are never changed; a file already at full width is
    returned untouched. Returns the number of rows padded."""
    path = Path(path)
    if not path.exists() or not _is_legacy(path):
        return 0
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return 0
    rows[0] = VERDICT_HEADER[:]
    for r in rows[1:]:
        r += [""] * (len(VERDICT_HEADER) - len(r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    return len(rows) - 1


def load(path=VERDICT_LOG):
    p = Path(path)
    return list(csv.DictReader(open(p, newline="", encoding="utf-8"))) if p.exists() else []


def print_verdict_block(rows):
    """The loop_check summary line: gate verdicts by type + verdict. Read-only."""
    if not rows:
        print("  gate verdicts: (none logged yet -- verdict_log is fresh)")
        return
    by_verdict = Counter(r.get("verdict", "") for r in rows)
    by_type = Counter(r.get("gate_type", "") for r in rows)
    print(f"  gate verdicts: {len(rows)} rows  by-verdict {dict(by_verdict)}  by-type {dict(by_type)}")


def main():
    rows = load()
    guard(rows)  # fail-closed; safe because the ledger starts fresh (no backfill)
    print(f"verdict-log: {len(rows)} rows  ({VERDICT_LOG.name})")
    print_verdict_block(rows)


if __name__ == "__main__":
    main()
