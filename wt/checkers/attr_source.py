"""wt.checkers.attr_source - a node attribute value written to canon names its source.

A change that fills a node attribute cell, or changes its value, names the Document the value came from in the
same change, in one of three forms:

  - a `[TAG ...]` note the change adds, carrying `src=S###` and a `filled=` list that names the column (the
    drivers' form: `[ENRICHED 2026-06-05: src=S###; LEI=...; filled=leiCode,jurisdiction]`);
  - an `attr_provenance` entry the change adds for the column, carrying `src=S###`;
  - an `id_provenance` entry the change adds for the column.

Only what the change adds counts. A tag already in the row credits the value it arrived with, never a later one.
A cleared cell is not a write, and neither is a merge's fold: the exact value a row the change drops held in the
same column is carried, since it was already in canon. The covered columns are ATTR_COLUMNS, the nine the probe measured;
widening the list is a later job's call.

`tools/commit_canon.py` runs `unsourced_cells` over HEAD's and the staged `data/nodes_v2.csv` and refuses closed
on any hit. The staged gate, `wt/security/gate.py` check #8, runs `unsourced_rows` over HEAD's nodes and the
stage, so a run learns of a missing source when it stages. A merge's fold carries the victim's entries for each
cell it fills (`wt/security/safe_merge.py`). The module also owns the
`attr_provenance` grammar:

    <column>[:<value>] tie=<tie> job=<job> date=<YYYY-MM-DD> [src=S###] [candidates=S###,S###]

entries joined by "; ". A value appears only on a `conflicting` entry, URL-quoted so spaces, colons and
semicolons survive; the credited value lives in its own cell. Ties:

  tagged        a `[TAG]` already in notes names the column and its Document (backfilled from the note)
  sole_source   the node cites one Document, so the value is credited to it by elimination, not by a read
  read          a reader checked the value against the held Document
  unattributed  no Document can be credited yet; `candidates=` lists the node's Documents when it has any
  conflicting   a second, different value from another Document; the curated cell does not change

Pure functions over CSV text; ASCII-only.
"""
import csv
import io
import re
import urllib.parse
from collections import namedtuple

ATTR_COLUMNS = ("incorporationDate", "nationality", "taxNumber", "cikCode", "registrationNumber",
                "jurisdiction", "address", "legalForm", "leiCode")
ATTR_PROVENANCE = "attr_provenance"
ID_PROVENANCE = "id_provenance"
TIES = ("tagged", "sole_source", "read", "unattributed", "conflicting")
SRC_REQUIRED = ("tagged", "sole_source", "read", "conflicting")

_TAG = re.compile(r"\[[^\]]*\]")
_SRC = re.compile(r"(?<![A-Za-z0-9_])src=S\d+(?![A-Za-z0-9_])")
_FILLED = re.compile(r"(?<![A-Za-z0-9_])filled=([A-Za-z0-9_]+(?:,[A-Za-z0-9_]+)*)")
_DOC_ID = re.compile(r"^S\d+$")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FIELDS = ("tie", "job", "date", "src", "candidates")

Entry = namedtuple("Entry", ["column", "value", "tie", "job", "date", "src", "candidates"])


# --- the grammar ---------------------------------------------------------------------------------

def split_entries(cell):
    return [e.strip() for e in (cell or "").split(";") if e.strip()]


def entry_column(entry):
    """The column one entry (an item of split_entries) names: its head, before any ':<value>'."""
    return entry.split()[0].partition(":")[0] if entry.strip() else ""


def parse_attr_provenance(cell):
    """[Entry] from one `attr_provenance` cell; ValueError on any malformed entry."""
    out = []
    for entry in split_entries(cell):
        head, *fields = entry.split()
        column, sep, quoted = head.partition(":")
        if column not in ATTR_COLUMNS:
            raise ValueError("attr_provenance entry %r: %r is not a covered column" % (entry, column))
        if sep and not quoted:
            raise ValueError("attr_provenance entry %r: an empty value after ':'" % entry)
        kv = {}
        for f in fields:
            k, eq, v = f.partition("=")
            if not eq or k not in _FIELDS:
                raise ValueError("attr_provenance entry %r: field %r is not one of %s" % (entry, f, ", ".join(_FIELDS)))
            if k in kv:
                raise ValueError("attr_provenance entry %r: field %r twice" % (entry, k))
            kv[k] = v
        tie = kv.get("tie", "")
        if tie not in TIES:
            raise ValueError("attr_provenance entry %r: tie %r is not one of %s" % (entry, tie, ", ".join(TIES)))
        if not kv.get("job"):
            raise ValueError("attr_provenance entry %r: no job" % entry)
        if not _ISO_DATE.match(kv.get("date", "")):
            raise ValueError("attr_provenance entry %r: date must be YYYY-MM-DD" % entry)
        src = kv.get("src", "")
        if src and not _DOC_ID.match(src):
            raise ValueError("attr_provenance entry %r: src %r is not a Document id" % (entry, src))
        if tie in SRC_REQUIRED and not src:
            raise ValueError("attr_provenance entry %r: tie %s names its Document (src=S###)" % (entry, tie))
        cands = tuple(c for c in kv.get("candidates", "").split(",") if c)
        if any(not _DOC_ID.match(c) for c in cands):
            raise ValueError("attr_provenance entry %r: candidates are Document ids" % entry)
        value = urllib.parse.unquote(quoted) if sep else ""
        if tie == "conflicting" and not value:
            raise ValueError("attr_provenance entry %r: a conflicting entry carries its value" % entry)
        out.append(Entry(column, value, tie, kv["job"], kv["date"], src, cands))
    return out


def format_entry(column, tie, job, date, src="", value="", candidates=()):
    """One `attr_provenance` entry, validated by parsing it back."""
    head = column + (":" + urllib.parse.quote(value, safe="") if value else "")
    parts = [head, "tie=" + tie, "job=" + job, "date=" + date]
    if src:
        parts.append("src=" + src)
    if candidates:
        parts.append("candidates=" + ",".join(candidates))
    entry = " ".join(parts)
    parse_attr_provenance(entry)
    return entry


# --- the check -----------------------------------------------------------------------------------

def _rows_by_id(text):
    if not (text or "").strip():
        return {}
    return {r.get("id", ""): r for r in csv.DictReader(io.StringIO(text))}


def _added(before, after):
    """What a change appended to an append-only cell; the whole cell when the prefix did not survive."""
    before, after = before or "", after or ""
    return after[len(before):] if after.startswith(before) else after


def _tag_names(tag, column):
    if not _SRC.search(tag):
        return False
    return any(column in m.group(1).split(",") for m in _FILLED.finditer(tag))


def _entry_names(cell_text, column, need_src):
    for entry in split_entries(cell_text):
        if entry_column(entry) != column:
            continue
        if not need_src or _SRC.search(entry):
            return True
    return False


def credited(column, added_notes, added_attr="", added_id=""):
    """True iff what the change added names a Document for `column`."""
    if any(_tag_names(t, column) for t in _TAG.findall(added_notes or "")):
        return True
    if _entry_names(added_attr, column, need_src=True):
        return True
    return _entry_names(added_id, column, need_src=False)


def unsourced_cells(before_text, after_text, columns=ATTR_COLUMNS):
    """[(node_id, column)] for every covered cell the change fills or changes without naming its source.

    before_text and after_text are nodes_v2.csv as text (HEAD's and the staged one); a missing before is empty."""
    return unsourced_rows(_rows_by_id(before_text), _rows_by_id(after_text), columns)


def unsourced_rows(before, after, columns=ATTR_COLUMNS):
    """unsourced_cells over {node id: row dict} maps: the staged gate's form (wt.security.gate check #8), whose
    rows come from its loaded frames. A cell a row lacks reads as empty."""
    # a merge's fold (wt.security.safe_merge) drops the victim and copies its value into an empty survivor
    # cell: the value is already in canon, so the exact value a dropped row held in that column is carried,
    # not written. A normalized value is a new write and names its source like any other.
    carried = {(col, (r.get(col) or "").strip()) for nid, r in before.items() if nid not in after
               for col in columns if (r.get(col) or "").strip()}
    hits = []
    for nid, row in after.items():
        old = before.get(nid) or {}
        for col in columns:
            new_val = (row.get(col) or "").strip()
            if not new_val or new_val == (old.get(col) or "").strip() or (col, new_val) in carried:
                continue
            if credited(col,
                        _added(old.get("notes"), row.get("notes")),
                        _added(old.get(ATTR_PROVENANCE), row.get(ATTR_PROVENANCE)),
                        _added(old.get(ID_PROVENANCE), row.get(ID_PROVENANCE))):
                continue
            hits.append((nid, col))
    return sorted(hits)


def refusal_lines(hits, limit=12):
    """The commit boundary's refusal text: the cells, then the forms that would credit them."""
    shown = ", ".join("%s %s" % h for h in hits[:limit])
    more = "" if len(hits) <= limit else " (and %d more)" % (len(hits) - limit)
    return [
        "%d node attribute cell(s) filled or changed without naming a source: %s%s" % (len(hits), shown, more),
        "  -> add a [TAG <date>: src=S###; filled=<column>,...] note with the write, or an %s entry"
        " '<column> tie=read job=<JOB> date=<date> src=S###'" % ATTR_PROVENANCE,
    ]
