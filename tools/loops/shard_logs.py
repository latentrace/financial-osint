"""shard_logs.py - an earlier job (spec: an earlier design note,
Recommendation A): per-session sharded bookkeeping files, merged/rendered at orient, so
concurrent close-outs stop racing the three shared read-modify-write files
(inputs/deltas_log.csv, work/RUNNING.md, the day's Session_Handoff_<date>.md) and a
scoped commit can never sweep another session's just-appended rows (each job commits
its OWN shard).

Shard homes (start-forward migration; history stays in the legacy files):
  inputs/deltas/<job>.csv                    one headered CSV per job (deviation from the
                                             spec's header-less rows: a headered shard is
                                             self-describing and DictReader-friendly; the
                                             readers merge either way)
  running/<job>.md under work                one launch-echo block per job (gitignored,
                                             like the legacy work/RUNNING.md)
  docs/session-handoffs/stanzas/<date>/<job>.md
                                             one handoff stanza per session; merge_handoff_stanzas
                                             folds each ONCE (idempotent marker) into the single
                                             dated Session_Handoff_<date>.md, so the orienting
                                             lane still reads ONE file. Orient writes
                                             that merge to the gitignored work/handoff_view/ in
                                             every lane, so the tree starts clean (cloud lane
                                             an earlier job; local checkout
                                             an earlier job.

Readers taught to merge: orient.py (stanza merge + RUNNING render), tools/loops/loop_mine.py,
tools/loops/deltas_lint.py, tools/punchlist.py. Writer integration: tools/closeout.py
(--deltas-shard, shard-aware --running-status).

All appends heal a missing trailing newline before writing, in every writer of the family.
Stdlib-only; loaded
by path (tools/loops is not a package). Unit-tested in tests/test_shard_logs.py.
"""
import importlib.util as _ilu
import io
import re
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _receipt_writers():
    spec = _ilu.spec_from_file_location("receipt_writers", _HERE / "receipt_writers.py")
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_rw = _receipt_writers()


def slug(job_id):
    """Filesystem-safe shard name from a job id. Pure."""
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", (job_id or "").strip()).strip("-.")
    if not s:
        raise ValueError("job_id %r yields an empty shard name" % (job_id,))
    return s


# ------------------------------------------------------------ deltas shards ----
def deltas_shard_dir(root):
    return Path(root) / "inputs" / "deltas"


def deltas_shard_path(job_id, root):
    return deltas_shard_dir(root) / (slug(job_id) + ".csv")


def append_deltas_shard(job_id, row, root):
    """Append one vocab-validated deltas row to the job's OWN shard (zero contention;
    the shard rides the job's own commit pathspec). Row shape/validation identical to
    the legacy path: build it with receipt_writers.deltas_row (fail-closed vocab)."""
    p = deltas_shard_path(job_id, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    _rw.append_deltas(p, row)
    return p


def _read_csv_rows(p):
    import csv
    if not Path(p).exists():
        return []
    with io.open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def read_deltas_rows(root, signatures=True):
    """Legacy inputs/deltas_log.csv rows + every shard's rows (shards sorted by
    filename, deterministic). The merged view the miners/linters read. With
    signatures (the default) the sidecar inputs/deltas_signature.csv types `other` and
    off-vocabulary rows and adds caught_by (apply_signatures)."""
    rows = _read_csv_rows(Path(root) / "inputs" / "deltas_log.csv")
    d = deltas_shard_dir(root)
    if d.is_dir():
        for p in sorted(d.glob("*.csv")):
            rows.extend(_read_csv_rows(p))
    return apply_signatures(rows, read_signatures(root)) if signatures else rows


# ---------------------------------------------------------- deltas signatures ----
# which mechanism a lesson is about and which check caught
# the failure, kept beside the deltas rather than in them, so the shards keep their seven
# columns and their append-only history. A row is keyed by its date, its job and the sha12 of
# its lesson text. A signature types an `other` row, or one whose label is off the vocabulary,
# and never retypes a typed one; caught_by applies to any row.
SIGNATURE_HEADER = ["date", "job", "delta_sha12", "lesson_type", "caught_by", "basis"]
CAUGHT_BY = ("suite", "ci", "gate-tool", "judge", "jkr", "reviewer-bot", "self-probe",
             "external", "downstream", "unknown")


def signature_path(root):
    return Path(root) / "inputs" / "deltas_signature.csv"


def delta_sha12(text):
    """sha12 of a lesson's text, line endings and edge whitespace normalized. Pure."""
    import hashlib
    norm = (text or "").replace("\r\n", "\n").strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


def signature_key(row):
    return (row.get("date", ""), row.get("job", ""), delta_sha12(row.get("delta", "")))


def read_signatures(root):
    """{(date, job, sha12): signature row}; a later row for the same key wins."""
    out = {}
    for r in _read_csv_rows(signature_path(root)):
        out[(r.get("date", ""), r.get("job", ""), r.get("delta_sha12", ""))] = r
    return out


def untyped(lesson_type):
    """True for a row the vocabulary does not type: `other`, or a label off the closed
    vocabulary (a hand-written label off the vocabulary would split the
    miner's counts). Pure."""
    lt = lesson_type or ""
    return lt == "other" or (bool(lt) and lt not in _rw.LESSON_TYPE_VOCAB)


def apply_signatures(rows, sigs):
    """New row dicts with the sidecar applied: lesson_type only where the row is untyped
    (`other` or off the vocabulary, the original kept as lesson_type_orig), caught_by wherever
    a signature carries one. Pure; the input rows are not mutated."""
    out = []
    for r in rows:
        s = sigs.get(signature_key(r)) if sigs else None
        if not s:
            out.append(r)
            continue
        n = dict(r)
        if s.get("lesson_type") and untyped(r.get("lesson_type")):
            n["lesson_type_orig"] = r.get("lesson_type") or ""
            n["lesson_type"] = s["lesson_type"]
        if s.get("caught_by"):
            n["caught_by"] = s["caught_by"]
        if s.get("basis"):
            n["signature_basis"] = s["basis"]
        out.append(n)
    return out


def append_signature(root, row):
    """Append one sidecar row, refused on a lesson_type outside the closed vocabulary, a
    caught_by outside CAUGHT_BY, or a field with a line break; the header is written only when
    the file is new. .gitattributes merges the file as a union, line by line, which keeps whole records only while each record is one line."""
    import csv
    lt, cb = row.get("lesson_type", ""), row.get("caught_by", "")
    if lt and lt not in _rw.LESSON_TYPE_VOCAB:
        raise ValueError("lesson_type %r not in the controlled vocab" % lt)
    if cb and cb not in CAUGHT_BY:
        raise ValueError("caught_by %r not in %s" % (cb, CAUGHT_BY))
    broken = [k for k in SIGNATURE_HEADER if re.search(r"[\r\n]", str(row.get(k, "")))]
    if broken:
        raise ValueError("%s carries a line break; the union merge keeps one record per line" % broken)
    p = signature_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = p.read_bytes() if p.exists() else b""
    with io.open(p, "a", encoding="utf-8", newline="") as f:
        if raw and not raw.endswith(b"\n"):
            f.write("\n")
        w = csv.DictWriter(f, fieldnames=SIGNATURE_HEADER, lineterminator="\n")
        if not raw:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in SIGNATURE_HEADER})
    return p


def dedupe_signatures(root):
    """Rewrite the sidecar keeping its header and the LAST copy of each record, every other line in its
    order and its bytes as they were; returns the number of copies removed (0 for an absent file).
    The union merge in .gitattributes keeps both sides' lines, so a branch that already holds a row
    and merges a main holding the same row elsewhere ends with the record twice. Only exact repeats go: two rows of one key that differ stay. The last copy, not the
    first, is kept because read_signatures lets a key's later row win: each key's final row stays its
    final row, so the reading cannot move. Idempotent."""
    p = signature_path(root)
    if not p.exists():
        return 0
    lines = p.read_bytes().decode("utf-8").splitlines(keepends=True)
    last = {}
    for i, line in enumerate(lines):
        rec = line.rstrip("\r\n")
        if rec.strip():
            last[rec] = i
    kept = [line for i, line in enumerate(lines)
            if not line.rstrip("\r\n").strip() or last[line.rstrip("\r\n")] == i]
    removed = len(lines) - len(kept)
    if removed:
        p.write_bytes("".join(kept).encode("utf-8"))
    return removed


def compact_deltas(root):
    """Optional periodic compaction (quiet-moment tool, never auto-run): fold every
    shard's rows into the historical deltas_log.csv, then remove the folded shard.
    Returns (rows_folded, shards_removed)."""
    legacy = Path(root) / "inputs" / "deltas_log.csv"
    d = deltas_shard_dir(root)
    folded, removed = 0, 0
    if not d.is_dir():
        return folded, removed
    for p in sorted(d.glob("*.csv")):
        rows = _read_csv_rows(p)
        for r in rows:
            _rw.append_deltas(legacy, r)
            folded += 1
        p.unlink()
        removed += 1
    return folded, removed


# ----------------------------------------------------------- RUNNING shards ----
def running_dir(root):
    return Path(root) / "work" / "running"


def running_shard_path(job_id, root):
    return running_dir(root) / (slug(job_id) + ".md")


def render_running(root):
    """One merged registry string: the legacy work/RUNNING.md (if present) then each
    running shard (sorted by filename), each labeled with its source path.
    Empty string when neither exists -- the caller prints nothing."""
    parts = []
    legacy = Path(root) / "work" / "RUNNING.md"
    if legacy.exists():
        parts.append(legacy.read_text(encoding="utf-8", errors="replace").rstrip())
    d = running_dir(root)
    if d.is_dir():
        for p in sorted(d.glob("*.md")):
            body = p.read_text(encoding="utf-8", errors="replace").rstrip()
            parts.append("<!-- running/%s -->\n%s" % (p.name, body))
    return "\n\n---\n\n".join(parts)


def flip_running_any(job_id, new_status, root):
    """Flip the job's status row in its OWN shard when one exists, else fall back to
    the legacy work/RUNNING.md (receipt_writers.flip_running_file semantics: own-block
    match, refuse-closed on 0/multi match inside a file). Returns 'shard', 'legacy',
    or None (neither file present)."""
    shard = running_shard_path(job_id, root)
    if shard.exists():
        with io.open(shard, encoding="utf-8", newline="") as fh:
            raw = fh.read()
        new = _rw.flip_running_status(raw, job_id, new_status)
        with io.open(shard, "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
        return "shard"
    if _rw.flip_running_file(Path(root) / "work" / "RUNNING.md", job_id, new_status):
        return "legacy"
    return None


# ----------------------------------------------------- handoff stanza shards ----
def stanzas_dir(root, date_str):
    return Path(root) / "docs" / "session-handoffs" / "stanzas" / date_str


def handoff_stanza_path(date_str, job_id, root):
    return stanzas_dir(root, date_str) / (slug(job_id) + ".md")


def _marker(date_str, shard_name):
    return "<!-- stanza-shard: %s/%s -->" % (date_str, shard_name)


def _sha(body):
    import hashlib
    return hashlib.sha256(body.strip().encode("utf-8")).hexdigest()[:12]


def _end_marker(date_str, shard_name, body):
    """Closes a folded block and records a hash of the body it folded, so a later merge can tell whether the shard or the handoff's copy changed."""
    return "<!-- /stanza-shard: %s/%s sha=%s -->" % (date_str, shard_name, _sha(body))


def _folded_block(text, date_str, shard_name):
    """(start, stop, folded body, recorded sha) for a shard's fold in ``text``, or None when the
    shard has no fold, or a fold from before end markers (which is never refolded: nothing says
    which side was edited). ``stop`` is just past the end marker and its newline."""
    mk = _marker(date_str, shard_name)
    start = text.find(mk)
    if start < 0:
        return None
    em = re.compile(r"<!-- /stanza-shard: %s/%s sha=([0-9a-f]{12}) -->\n?"
                    % (re.escape(date_str), re.escape(shard_name)))
    m = em.search(text, start)
    if not m:
        return (start, None, None, None)
    return start, m.end(), text[start + len(mk):m.start()].strip(), m.group(1)


def _read_utf8(p):
    with io.open(p, encoding="utf-8", newline="") as fh:
        return fh.read()


def merge_handoff_stanzas(root, date_str=None, out_dir=None):
    """Fold stanza shards into the dated Session_Handoff_<date>.md, idempotently
    (each shard is appended once, between an HTML-comment marker and an end marker
    that records a hash of the folded body; re-runs are no-ops). A shard changed after
    its fold replaces its block when the handoff's copy still matches the hash; a copy
    edited in the handoff is kept, and both changed is a conflict that
    ``fold_conflicts`` reports and nothing overwrites. Creates the dated file with the house header when shards exist for a
    date with no handoff yet. Shards stay in place (they are the per-session record
    and ride each job's own commit). Returns [(date, shard_name), ...] merged.

    ``out_dir`` (the cloud lane's orient): write the merged
    view there instead of into the tracked tree. The view is the committed day file
    (or the house header) plus every shard it lacks, rebuilt on each call so a pull
    that grows the committed file reaches it; it is written only when it changes, and
    only shards absent from the previous view are reported."""
    base = Path(root) / "docs" / "session-handoffs"
    stanzas_root = base / "stanzas"
    if not stanzas_root.is_dir():
        return []
    dates = [date_str] if date_str else sorted(
        p.name for p in stanzas_root.iterdir() if p.is_dir())
    merged = []
    for d in dates:
        ddir = stanzas_root / d
        shards = sorted(ddir.glob("*.md")) if ddir.is_dir() else []
        if not shards:
            continue
        name = "Session_Handoff_%s.md" % d
        tracked = base / name
        text = _read_utf8(tracked) if tracked.exists() else "# Session Handoff — %s\n" % d
        if out_dir is None:
            handoff, prev = tracked, text
        else:
            handoff = Path(out_dir) / name
            prev = _read_utf8(handoff) if handoff.exists() else text
        new = text
        for p in shards:
            mk = _marker(d, p.name)
            body = p.read_text(encoding="utf-8", errors="replace").strip()
            fold = "%s\n\n%s\n%s\n" % (mk, body, _end_marker(d, p.name, body))
            blk = _folded_block(new, d, p.name)
            if blk is None:
                if new and not new.endswith("\n"):   # heal-then-append (lesson)
                    new += "\n"
                new += "\n" + fold
                if mk not in prev:
                    merged.append((d, p.name))
                continue
            start, stop, folded, recorded = blk
            if recorded is None or _sha(body) == recorded or _sha(folded) != recorded:
                continue        # no hash; shard unchanged; or the handoff's copy was edited (kept)
            new = new[:start] + fold + new[stop:]
            if fold not in prev:
                merged.append((d, p.name))
        if new != prev:
            handoff.parent.mkdir(parents=True, exist_ok=True)
            with io.open(handoff, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
    return merged


def fold_conflicts(root, date_str=None):
    """[(date, shard)] where the shard and the handoff's folded copy have both changed since the
    fold: the merge leaves these alone, and orient names them for a person to reconcile."""
    base = Path(root) / "docs" / "session-handoffs"
    stanzas_root = base / "stanzas"
    if not stanzas_root.is_dir():
        return []
    dates = [date_str] if date_str else sorted(p.name for p in stanzas_root.iterdir() if p.is_dir())
    out = []
    for d in dates:
        tracked = base / ("Session_Handoff_%s.md" % d)
        if not tracked.exists():
            continue
        text = _read_utf8(tracked)
        for p in sorted((stanzas_root / d).glob("*.md")):
            blk = _folded_block(text, d, p.name)
            if not blk or blk[3] is None:
                continue
            body = p.read_text(encoding="utf-8", errors="replace").strip()
            if _sha(body) != blk[3] and _sha(blk[2]) != blk[3]:
                out.append((d, p.name))
    return out


# ------------------------------------------------------------- cycle shards ----
# Close-outs that all append to one inputs/cycle_log.csv
# collide when they run in parallel, and two branches take the same next R-number.
# So a job writes inputs/cycle_log/<job>.csv, its run id
# is derived from the job and the date (cycle_run_id), and the readers take the merged view
# below. The legacy file stays as it is, read first; nothing appends to it any more.
#
# Two repairs happen in the view only, never in the file: a legacy record repeated byte for
# byte (lines 234-242 repeat 225-233, a merge that kept both sides) is read once, and a legacy
# run id that two different records carry keeps its
# id on the first record and becomes <id>.<job> on the next. cycle_view_report counts both.
CYCLE_LEGACY = ("inputs", "cycle_log.csv")
CYCLE_VIEW = ("work", "cycle_log_view.csv")


def cycle_legacy_path(root):
    return Path(root).joinpath(*CYCLE_LEGACY)


def cycle_shard_dir(root):
    return Path(root) / "inputs" / "cycle_log"


def cycle_shard_path(job_id, root):
    return cycle_shard_dir(root) / (slug(job_id) + ".csv")


def cycle_run_id(job_id, date_str, taken=()):
    """``<job>.<date>``, then ``<job>.<date>.2`` and up while ``taken`` holds the id. Two branches
    cannot pick the same id unless they close out the same job on the same day, and then they
    write the same shard file, which git shows as a conflict rather than a silent duplicate. Pure."""
    base = "%s.%s" % (slug(job_id), date_str)
    rid, n = base, 1
    taken = set(taken)
    while rid in taken:
        n += 1
        rid = "%s.%d" % (base, n)
    return rid


def _legacy_cycle_rows(p, report):
    import csv
    if not Path(p).exists():
        return []
    with io.open(p, newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if not header:
            return []
        rows, seen_records, seen_ids = [], set(), set()
        for rec in reader:
            if not rec:
                continue
            key = tuple(rec)
            if key in seen_records:
                report["repeated_records_dropped"] += 1
                continue
            seen_records.add(key)
            row = dict(zip(header, rec + [""] * (len(header) - len(rec))))
            rid = (row.get("run_id") or "").strip()
            if rid in seen_ids:
                new = "%s.%s" % (rid, slug(row.get("job") or "row"))
                n = 1
                while new in seen_ids:
                    n += 1
                    new = "%s.%s.%d" % (rid, slug(row.get("job") or "row"), n)
                report["ids_qualified"].append((rid, new))
                row["run_id"] = rid = new
            seen_ids.add(rid)
            rows.append(row)
        return rows


def read_cycle_rows(root, report=None):
    """The merged cycle view: the legacy log (repeats read once, colliding ids qualified) then
    every inputs/cycle_log/*.csv shard, sorted by filename. ``report``, when a dict, receives
    repeated_records_dropped, ids_qualified [(old, new)] and shards. Deterministic."""
    rep = {"repeated_records_dropped": 0, "ids_qualified": [], "shards": 0}
    rows = _legacy_cycle_rows(cycle_legacy_path(root), rep)
    d = cycle_shard_dir(root)
    if d.is_dir():
        for p in sorted(d.glob("*.csv")):
            rows.extend(_read_csv_rows(p))
            rep["shards"] += 1
    if isinstance(report, dict):
        report.update(rep)
    return rows


def view_header(rows):
    """Every column the rows carry, first-seen order (the legacy 21, then the derived ones)."""
    out = []
    for r in rows:
        for k in r:
            if k not in out and k is not None:
                out.append(k)
    return out


def write_cycle_view(root, out=None):
    """Write the merged view to work/cycle_log_view.csv (gitignored) for anything that wants a
    file; the readers call read_cycle_rows directly, so the view can never be stale for them.
    Written only when it changes. Returns (path, rows, report)."""
    import csv
    rep = {}
    rows = read_cycle_rows(root, report=rep)
    p = Path(out) if out else Path(root).joinpath(*CYCLE_VIEW)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=view_header(rows), lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in w.fieldnames})
    text = buf.getvalue()
    if not p.exists() or _read_utf8(p) != text:
        p.parent.mkdir(parents=True, exist_ok=True)
        with io.open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    return p, rows, rep
