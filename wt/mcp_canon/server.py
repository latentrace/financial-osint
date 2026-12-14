"""The Latent Trace canon MCP server: five read-only tools over work/canon.db, stdlib only.

card M8, built on the maintainer's "build these dont card them". The
question from the Computation + Journalism Symposium was whether a desk should write its own MCP
as the intermediary between the model and a large record set, as one newsroom's document desk
did. This is that intermediary for canon, written so that the two guarantees the house wants are
server properties no prompt can bypass: the connection is read-only (`mode=ro`, `query_only`),
and every query lands in a search log before its rows are returned.

    python3 -m wt.mcp_canon.server [--db work/canon.db] [--log work/mcp_canon/search_log.csv]
    py -3.13 <repo>\\wt\\mcp_canon\\server.py --db <repo>\\work\\canon.db      (Claude Desktop, Windows)

Transport: JSON-RPC 2.0, one message per line, UTF-8, requests on stdin and responses on stdout
(the MCP stdio transport); diagnostics go to stderr. Methods: `initialize`, `ping`,
`tools/list`, `tools/call`; notifications are accepted and unanswered; anything else is
-32601. No SDK is used because the server needs four methods and five tools, and a dependency
is surface-and-ask in this house (the injection gate) while the standard library is already
here.

Tools:
  schema   the table map (rows and columns), the build log with each CSV's SHA-256, and the
           canon fingerprint, so a query result can be tied to the exact canon bytes it ran on.
  query    one SELECT or WITH statement; `limit` rows (default 50, at most 500); a 5-second
           budget; the response says when it was truncated. The call is logged to the search
           log with its row count (ok or empty) or its error, and a repeated question is marked
           REPEAT by the log itself. A write, a second statement or a PRAGMA is refused before
           the connection is touched, and the connection would refuse it anyway. A statement that
           matches a name in raw SQL carries a `text_matching` note on what that match cannot see
           (this SQLite folds ASCII only); the way across is `name_keys` joined on
           `reading = fold(<term>)`, where `fold()` is the one fold (wt.sources._base.fold) as a SQL
           function on this connection, or, for a term in another script, `reading IN (SELECT value
           FROM json_each(folds(<term>)))`, where `folds()` gives every reading the fold gives the
           term (B10, 2026-10-05).
  cite     an id to its record: S### to the document row with its sourceUrl and archive_url;
           E##### to the edge (either layer) with every document it cites and any CL: docket;
           P###, O### or D### to the node or deal with its edge counts.
  path_grade  a chain of hops to its floor tier and its weakest hops (wt.graph.path_grade): each edge's tier capped by its basis, and an identity
           hop that rests on a name alone capping the chain at lead. Ids, relations, tiers and
           bases only, so it carries no identity data. Logged like a query.

Two limits on what an answer carries (after Sri Chandrasekar's
"Connector sprawl shows up before the bill does", 2026-10-01 [Secondary]: a connector built for
code hands back whole records and a model reads all of it). A character ceiling (`max_chars`,
default 20,000, between 1,000 and 100,000) stops `query` rows and `cite` lists, and the answer
says how many it held back; a row cap alone let fifty wide rows through whole. And the identity
columns on a Person row (IDENTITY_COLUMNS) come back only when the SQL names the column or the call
passes `identity: true`; otherwise each value reads WITHHELD and the answer lists the columns.
Identity work is Tier 3 and stays in session, so a subagent never needs them, and the
session asks by name. `id_provenance` is among them because each of its entries repeats the
identifier value it records, and `attr_provenance` because each `conflicting` entry carries a second
value for an attribute, a Person's address among them.

The identity rule is held by value as well as by column. Live canon's
`id_provenance` repeats the number it records and `innCode` values recur inside `notes`, so a
column rule alone still put the number in a default answer. Every Person's identifier values are
replaced with WITHHELD wherever they appear in an answer, in any column of any table; its addresses
of MIN_ADDRESS_CHARS or more are replaced inside rows that are or may be a Person (a Person `cite`;
a query row whose one `schema` column reads Person, or, with no schema column, whose one `id` is a
Person's; and, failing closed, any row with neither), because an Organization often shares the
address and its own address is public and is evidence. Neither applies when the call passes
`identity: true`, and an identity column the SQL names is returned as stored. The guard covers
reading by default. A query written to defeat it (a CAST, a replace() over the digits) can, and the
search log records that query.

What this is not: a write path (none exists), a chat over canon for anyone outside the house
(parked), or a substitute for the gate (canon changes still run CSV -> kickoff -> rebuild). The
projection is rebuilt after every canon commit (`python3 -m wt.sqlite_export.build`); the server
reads whatever file is at `--db` and reports its fingerprint on every call.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:          # so `py -3.13 path\to\server.py` works from Claude Desktop
    sys.path.insert(0, str(_ROOT))

from wt.graph import path_grade  # noqa
from wt.screens.registry import is_read_only_select, strip_comments  # noqa
from wt.screens.run import canon_fingerprint  # noqa  (one definition: the five canon CSVs)
from wt.sources._base.searchlog import SearchLog, search_log_path  # noqa
from wt.sqlite_export.build import DEFAULT_OUT, connect_ro, fold_query, raw_name_match, schema  # noqa
from wt.sqlite_export.build import search as fts_search  # noqa

PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
LATEST = PROTOCOL_VERSIONS[-1]
SERVER_INFO = {"name": "lt-canon", "version": "0.4.0"}
INSTRUCTIONS = (
    "Read-only SQL over the Latent Trace canon projection (nodes, edges_core, edges_leaf, "
    "documents, deals, edge_sources, node_aliases, name_keys, dated_facts, FTS tables). Call schema first. "
    "Every query is logged. Join on ids, never on names: a name match is never identity. To find a name, use "
    "the search tool: it reads Turkish, Cyrillic, Greek and accented spellings to Latin through one fold. "
    "Inside SQL, LIKE, lower() and upper() fold ASCII only and a raw MATCH reads one script, so a name "
    "matched there can return a false zero or a short list: an ASCII spelling misses a Turkish letter, an "
    "accent, an en or em dash, a curly apostrophe or another script. To match a name in SQL, join name_keys "
    "(one row per reading of each node name, node alias and document name; columns tbl, id, kind, name, "
    "reading) on reading = fold(<term>), or reading LIKE '%' || fold(<term>) || '%'; fold() reads the term "
    "through the same fold and gives its primary reading, so for a term in another script (Cyrillic, Greek) use "
    "reading IN (SELECT value FROM json_each(folds(<term>))), where folds() gives every reading the fold "
    "gives the term. A zero is a "
    "hypothesis until a known-answer probe hits. Cite with the cite tool before stating a record. "
    "Ask for a count or a group-by before rows, and name the columns you need: answers stop at a "
    "character ceiling (max_chars, default 20000) and say how many rows were held back. A Person's "
    "identity data (address, address_normalized, idNumber, innCode, ogrnCode, taxNumber, "
    "nationality, id_provenance, attr_provenance) reads <withheld> in every column of every table unless the SQL "
    "names the column or the call passes identity: true."
)
DEFAULT_ROWS, MAX_ROWS, TIME_LIMIT_S = 50, 500, 5.0
MIN_CHARS, DEFAULT_CHARS, MAX_CHARS = 1000, 20000, 100000
# id_provenance repeats each identifier it records (`idNumber:TR:<value> tie=...`, the format in
# docs/ER_Anchor_Taxonomy.md), so it is withheld whole: a mask on the value alone would fail open
# on the first entry written in another shape.
# attr_provenance is withheld whole for the same reason: a `conflicting` entry carries its value,
# URL-quoted, so a mask on the plain value would miss it.
IDENTITY_COLUMNS = ("address", "address_normalized", "idNumber", "innCode", "ogrnCode",
                    "taxNumber", "nationality", "id_provenance", "attr_provenance")
WITHHELD = "<withheld>"
# Values scrubbed from every cell of a default answer: unique identifiers, and addresses long enough
# not to match ordinary text. nationality (a two-letter code) is held by column only.
_SCRUB_ID_COLUMNS = ("idNumber", "innCode", "ogrnCode", "taxNumber")
_SCRUB_ADDRESS_COLUMNS = ("address", "address_normalized")
MIN_ID_CHARS, MIN_ADDRESS_CHARS = 6, 10
_IDENTITY_PROP = {"type": "boolean",
                  "description": "return a Person's identity data as stored (default false)"}
_IDENTITY = {c.lower(): c for c in IDENTITY_COLUMNS}
_MAX_CHARS_PROP = {"type": "integer", "minimum": MIN_CHARS, "maximum": MAX_CHARS,
                   "description": "character ceiling on the rows or lists returned (default 20000)"}
LOG_SOURCE = "canon.db"

TOOLS = [
    {"name": "schema",
     "description": "The projection's table map (rows and columns), its build log with each canonical "
                    "CSV's SHA-256, and the canon fingerprint. Call this first.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "query",
     "description": "Run one read-only SQL statement (SELECT or WITH) against the projection. Returns "
                    "columns and rows, at most `limit` rows (default 50, max 500) and at most "
                    "`max_chars` characters of rows, and says how many were held back. Ask for a count "
                    "first. To match a name join name_keys on reading = fold(<term>) (or, for a term in another "
                    "script, reading IN (SELECT value FROM json_each(folds(<term>)))) rather than LIKE or = on "
                    "name, which fold ASCII only. A Person's identity data reads <withheld> unless the SQL "
                    "names the column or identity is true. Every call is written to the search log.",
     "inputSchema": {"type": "object",
                     "properties": {"sql": {"type": "string", "description": "one SELECT or WITH statement"},
                                    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_ROWS,
                                              "description": "rows to return (default 50)"},
                                    "identity": _IDENTITY_PROP,
                                    "max_chars": _MAX_CHARS_PROP},
                     "required": ["sql"], "additionalProperties": False}},
    {"name": "search",
     "description": "Find nodes or documents by name in any script the fold reads: the term and the stored "
                    "names, aliases and notes are both read to Latin (Turkish, Cyrillic, Greek, accented "
                    "letters), so a Cyrillic query meets a Latin spelling and the reverse. Returns ids with "
                    "names and the query it ran. A hit is a candidate, never an identity. Use this in place "
                    "of LIKE or MATCH on a name. Every call is written to the search log.",
     "inputSchema": {"type": "object",
                     "properties": {"term": {"type": "string", "description": "a name or phrase, in any script"},
                                    "table": {"type": "string", "enum": ["nodes", "documents"],
                                              "description": "where to search (default nodes)"},
                                    "limit": {"type": "integer", "minimum": 1, "maximum": MAX_ROWS,
                                              "description": "rows to return (default 50)"}},
                     "required": ["term"], "additionalProperties": False}},
    {"name": "cite",
     "description": "Resolve a canon id to its record: S### (document, with sourceUrl), E##### (edge, "
                    "with the documents it cites), P###/O###/D### (node or deal, with edge counts). "
                    "A Person's identity data reads <withheld> unless identity is true.",
     "inputSchema": {"type": "object",
                     "properties": {"id": {"type": "string", "description": "a canon id: a letter and digits"},
                                    "identity": _IDENTITY_PROP,
                                    "max_chars": _MAX_CHARS_PROP},
                     "required": ["id"], "additionalProperties": False}},
    {"name": "path_grade",
     "description": "Grade a chain of hops by its weakest hop: each canon edge's tier, capped by its "
                    "basis (an edge citing no record caps at lead, a derived edge at corroborated). "
                    "A hop is an edge id (E#####) or an identity hop between two nodes the chain treats "
                    "as one, same:<id>=<id>:name or same:<id>=<id>:identifier; a hop resting on a name "
                    "alone caps the chain at lead and belongs to entity resolution first. Consecutive "
                    "hops must share an endpoint. Returns ids, relations, tiers and bases, never names. "
                    "A grade is a reading aid, never a merge.",
     "inputSchema": {"type": "object",
                     "properties": {"hops": {"type": "array", "items": {"type": "string"},
                                             "description": "the chain in order, as a list of edge ids"}},
                     "required": ["hops"], "additionalProperties": False}},
]


SEARCH_TABLES = {"nodes": ("id", "name", "schema"), "documents": ("id", "name", "doc_type")}


def text_matching_notes(sql, n):
    """What a reader of the result must know about how SQLite matched text. Storage
    is exact for every character; matching is where SQL is brittle: this build has no ICU, so LIKE,
    lower() and upper() fold ASCII only, and a raw MATCH tokenizes one script. A statement that matches a
    name raw (wt.sqlite_export.build.raw_name_match) says so, with no rows and with rows: the zero may be
    an absence of the spelling only, and the rows are not every row the name could meet. [] when none applies."""
    body = strip_comments(sql)
    notes = []
    if any(ord(ch) > 127 for ch in body):
        notes.append("the SQL holds non-ASCII text: in this SQLite, LIKE, lower() and upper() fold ASCII only "
                     "and a raw MATCH reads one script; match a name with the search tool")
    if raw_name_match(sql):
        if n == 0:
            notes.append("zero rows on a name match: canon may hold the name in another script or with marks "
                         "(a dotless i, a Cyrillic spelling); run the search tool on it before reading this as an absence")
        else:
            notes.append("this query matched a name with raw SQL, which folds ASCII only: a row whose name differs "
                         "from the term by a mark, a dash, an apostrophe or a script is not in this result; to include "
                         "them join name_keys on reading = fold(<term>), or on reading IN (SELECT value FROM "
                         "json_each(folds(<term>))) when the term is in another script, or use the search tool")
    return notes


class ToolError(Exception):
    """A tool refused or failed; reported to the client as isError, never as a protocol error."""


def char_ceiling(max_chars=None) -> int:
    """The ceiling a call asked for, clamped to [MIN_CHARS, MAX_CHARS]; DEFAULT_CHARS when unset."""
    return DEFAULT_CHARS if max_chars is None else max(MIN_CHARS, min(int(max_chars), MAX_CHARS))


def dumps(data) -> str:
    """The wire encoding: compact JSON, so indentation never spends a reader's context and the
    ceiling measures exactly what is sent."""
    return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))


def fit(items, ceiling):
    """``(kept, held_back)``: the leading items whose encoding fits under ``ceiling`` characters, and
    how many items were left out. An item wider than the ceiling on its own is left out too."""
    kept, used = [], 0
    for item in items:
        size = len(dumps(item)) + 1
        if used + size > ceiling:
            break
        kept.append(item)
        used += size
    return kept, len(items) - len(kept)


def _named(column, sql) -> bool:
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(column) + r"(?![A-Za-z0-9_])", sql, re.I) is not None


def withhold_identity(columns, rows, sql):
    """``(rows, columns_withheld, rows_withheld)``. A non-empty identity value becomes WITHHELD on
    every Person row, unless the SQL names that column. With exactly one ``schema`` column the
    Person test reads it; with none or several (a self-join) every row counts as a Person, since the
    server cannot tell which identity column belongs to which node."""
    idx = [i for i, c in enumerate(columns)
           if str(c).lower() in _IDENTITY and not _named(str(c), sql)]
    if not idx:
        return rows, [], 0
    schema_idx = [i for i, c in enumerate(columns) if str(c).lower() == "schema"]
    out, hit_cols, hit_rows = [], set(), 0
    for row in rows:
        row = list(row)
        person = row[schema_idx[0]] == "Person" if len(schema_idx) == 1 else True
        hit = False
        for i in idx if person else ():
            if row[i] not in (None, ""):
                row[i] = WITHHELD
                hit_cols.add(_IDENTITY[str(columns[i]).lower()])
                hit = True
        hit_rows += hit
        out.append(row)
    return out, [c for c in IDENTITY_COLUMNS if c in hit_cols], hit_rows


def identity_values(con):
    """``(identifiers, addresses)``, the Person values the scrub replaces, each longest first so a
    longer value goes whole: every identifier part of MIN_ID_CHARS or more, with the part after its
    last ':' (an ID stored as "TR:<number>" recurs bare in prose), and every address of
    MIN_ADDRESS_CHARS or more."""
    have = {r[1] for r in con.execute("PRAGMA table_info(nodes)")}
    cols = [c for c in _SCRUB_ID_COLUMNS + _SCRUB_ADDRESS_COLUMNS if c in have]
    if not cols or "schema" not in have:
        return [], []
    found, addresses = set(), set()
    sel = ", ".join(f'"{c}"' for c in cols)
    for row in con.execute(f"SELECT {sel} FROM nodes WHERE schema = 'Person'"):
        for col, value in zip(cols, row):
            value = str(value or "").strip()
            if col in _SCRUB_ADDRESS_COLUMNS:
                if len(value) >= MIN_ADDRESS_CHARS:
                    addresses.add(value)
                continue
            for part in re.split(r"[;|,\s]+", value):
                for piece in (part, part.rsplit(":", 1)[-1]):
                    if len(piece) >= MIN_ID_CHARS:
                        found.add(piece)
    longest_first = lambda vals: sorted(vals, key=lambda v: (-len(v), v))  # noqa
    return longest_first(found), longest_first(addresses)


def _alternation(values):
    return re.compile("|".join(re.escape(v) for v in values)) if values else None


def scrub(value, pattern):
    """``(value, replacements)``: every string inside ``value`` (a str, or a list or dict of them,
    nested) with each match of ``pattern`` replaced by WITHHELD. Keys and non-strings are left alone."""
    if pattern is None:
        return value, 0
    if isinstance(value, str):
        return pattern.subn(WITHHELD, value)
    if isinstance(value, (list, tuple)):
        out, total = [], 0
        for item in value:
            item, n = scrub(item, pattern)
            out.append(item)
            total += n
        return out, total
    if isinstance(value, dict):
        out, total = {}, 0
        for key, item in value.items():
            out[key], n = scrub(item, pattern)
            total += n
        return out, total
    return value, 0


class Canon:
    """The server's context: the projection path and the search log it writes."""

    def __init__(self, db_path=DEFAULT_OUT, log_path=None):
        self.db_path = Path(db_path)
        self.log = SearchLog(log_path or search_log_path("mcp_canon"))
        self._scrub = (None, (None, None), frozenset())  # (fingerprint, (id, address) patterns, Person ids)

    def scrub_patterns(self, con, fingerprint):
        """``(identifiers, addresses)`` patterns for this projection, rebuilt when the fingerprint
        changes; either is None when canon holds no such value. The Person ids are cached beside them."""
        if self._scrub[0] != fingerprint:
            ids, addresses = identity_values(con)
            have = {r[1] for r in con.execute("PRAGMA table_info(nodes)")}
            persons = frozenset(r[0] for r in con.execute("SELECT id FROM nodes WHERE schema = 'Person'")) \
                if {"id", "schema"} <= have else frozenset()
            self._scrub = (fingerprint, (_alternation(ids), _alternation(addresses)), persons)
        return self._scrub[1]

    def connect(self):
        if not self.db_path.exists():
            raise ToolError(f"{self.db_path} is missing; build it: python3 -m wt.sqlite_export.build")
        con = connect_ro(self.db_path)
        con.execute("PRAGMA query_only = 1")
        return con

    def schema(self):
        con = self.connect()
        try:
            tables = schema(con)
            log = [dict(zip(("table", "source_file", "sha256", "rows", "built_at"), r))
                   for r in con.execute('SELECT "table", source_file, sha256, rows, built_at FROM build_log')]
            return {"canon_fingerprint": canon_fingerprint(con), "tables": tables, "build_log": log,
                    "notes": ["ids: P persons, O organizations and other nodes, D deals, S documents, E edges",
                              "edge_sources explodes source_ids: a citation is a join, not a string search",
                              "CL:<n> in source_ids is a CourtListener docket, a primary record with no document row",
                              "status = redirect with canonical_node_id points at the surviving node",
                              "both edge tables are swept for any relationship question",
                              "name_keys: one row per reading of each node name, alias and document name; match a "
                              "name with reading = fold(<term>), since LIKE and = on name fold ASCII only; for a term "
                              "in another script use reading IN (SELECT value FROM json_each(folds(<term>)))"]}
        finally:
            con.close()

    def query(self, sql, limit=None, max_chars=None, identity=False):
        sql = (sql or "").strip()
        limit = DEFAULT_ROWS if limit is None else max(1, min(int(limit), MAX_ROWS))
        ceiling = char_ceiling(max_chars)
        if not is_read_only_select(sql):
            self.log.record(LOG_SOURCE, sql, verdict="error", note="refused: not one read-only SELECT or WITH")
            raise ToolError("refused: one read-only SELECT or WITH statement, no second statement")
        con = self.connect()
        deadline = time.monotonic() + TIME_LIMIT_S
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 20000)
        try:
            cur = con.execute(sql)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchmany(limit + 1)
            fingerprint = canon_fingerprint(con)
            id_pat, addr_pat = (None, None) if identity else self.scrub_patterns(con, fingerprint)
        except sqlite3.Error as e:
            self.log.record(LOG_SOURCE, sql, verdict="error", note=f"{type(e).__name__}: {e}"[:200])
            raise ToolError(f"{type(e).__name__}: {e}")
        finally:
            con.close()
        truncated = len(rows) > limit
        rows = rows[:limit]
        matched = len(rows)
        rows = [list(r) for r in rows]
        withheld_cols, withheld_rows, values = [], 0, 0
        if not identity:
            rows, withheld_cols, withheld_rows = withhold_identity(cols, rows, sql)
            named = {i for i, c in enumerate(cols) if str(c).lower() in _IDENTITY and _named(str(c), sql)}
            schema_idx = [i for i, c in enumerate(cols) if str(c).lower() == "schema"]
            id_idx = [i for i, c in enumerate(cols) if str(c).lower() == "id"]
            person_ids = self._scrub[2]
            for row in rows:
                if len(schema_idx) == 1:
                    person = row[schema_idx[0]] == "Person"
                elif len(id_idx) == 1:
                    person = row[id_idx[0]] in person_ids
                else:
                    person = True    # cannot tell which node the row is: fail closed, as withhold_identity does
                for i, cell in enumerate(row):
                    if i in named:
                        continue
                    cell, n = scrub(cell, id_pat)
                    values += n
                    if person:
                        cell, n = scrub(cell, addr_pat)
                        values += n
                    row[i] = cell
        rows, cut = fit(rows, ceiling)
        notes = [f"truncated at {limit}"] if truncated else []
        if cut:
            notes.append(f"{cut} rows held back at the {ceiling}-character ceiling")
        if withheld_rows:
            notes.append(f"identity withheld on {withheld_rows} rows")
        if values:
            notes.append(f"{values} identity values withheld")
        # n_results counts what the query matched within the limit: a ceiling is never an empty result.
        self.log.record(LOG_SOURCE, sql, n_results=matched, note="; ".join(notes))
        result = {"columns": cols, "rows": rows, "n": len(rows), "truncated": truncated or bool(cut),
                  "limit": limit, "char_ceiling": ceiling, "withheld_by_ceiling": cut,
                  "canon_fingerprint": fingerprint}
        if withheld_rows or values:
            result["withheld"] = {"columns": withheld_cols, "rows": withheld_rows, "values": values,
                                  "how": "name the column in the SQL to return it, or pass identity: true"}
        matching = text_matching_notes(sql, matched)
        if matching:
            result["text_matching"] = matching
        return result

    def search(self, term, table=None, limit=None):
        """Names by the one fold (wt.sqlite_export.build.search): the query it ran, the ids it hit with
        their names, and a log row carrying both, so a zero can be stated with the exact search behind it."""
        table = table or "nodes"
        if table not in SEARCH_TABLES:
            raise ToolError("search covers nodes or documents, not %r" % table)
        limit = DEFAULT_ROWS if limit is None else max(1, min(int(limit), MAX_ROWS))
        try:
            ran = fold_query(term or "")
        except ValueError:
            raise ToolError("refused: the search term is empty")
        con = self.connect()
        try:
            ids = fts_search(con, term, table)
            cols = SEARCH_TABLES[table]
            by_id = {}
            if ids:
                marks = ", ".join("?" * len(ids[:limit]))
                for r in con.execute(f"SELECT {', '.join(cols)} FROM {table} WHERE id IN ({marks})", ids[:limit]):
                    by_id[r[0]] = dict(zip(cols, r))
            fingerprint = canon_fingerprint(con)
        except sqlite3.Error as e:
            self.log.record(LOG_SOURCE, f"search {table}: {ran}", verdict="error", note=f"{type(e).__name__}: {e}"[:200])
            raise ToolError(f"{type(e).__name__}: {e}; a projection built before 2026-10-05 has no folded column: "
                            "rebuild it with python3 -m wt.sqlite_export.build")
        finally:
            con.close()
        self.log.record(LOG_SOURCE, f"search {table}: {ran}", n_results=len(ids))
        notes = ["a hit is a candidate, never an identity: resolve by identifier"]
        if not ids:
            notes.append("zero hits: test the search on a row that must be found before reading this as an absence; "
                         "Chinese, Japanese and Korean names match only as written, so cross to those by register number")
        return {"query_ran": ran, "table": table, "n": len(ids), "rows": [by_id[i] for i in ids[:limit] if i in by_id],
                "truncated": len(ids) > limit, "limit": limit, "notes": notes, "canon_fingerprint": fingerprint}

    def _scrubbed(self, out, patterns, person=False):
        """A cite answer with every Person identifier replaced, and on a Person's own record its
        addresses too; the count is added to the answer's report."""
        id_pat, addr_pat = patterns
        out, n = scrub(out, id_pat)
        if person:
            out, m = scrub(out, addr_pat)
            n += m
        if n:
            report = out.setdefault("withheld", {"columns": []})
            report["values"] = n
            report["how"] = "call cite with identity: true"
        return out

    def cite(self, canon_id, identity=False, max_chars=None):
        cid = (canon_id or "").strip()
        ceiling = char_ceiling(max_chars)
        if not cid:
            raise ToolError("cite needs an id")
        con = self.connect()
        con.row_factory = sqlite3.Row
        try:
            fp = canon_fingerprint(con)
            patterns = (None, None) if identity else self.scrub_patterns(con, fp)
            if cid.startswith("S"):
                row = con.execute("SELECT * FROM documents WHERE id = ?", (cid,)).fetchone()
                if row:
                    cited_by = con.execute("SELECT edge_id, layer FROM edge_sources WHERE source_id = ?", (cid,)).fetchall()
                    kept, cut = fit([dict(r) for r in cited_by], ceiling)
                    return self._scrubbed({"kind": "document", "record": dict(row), "cited_by": kept,
                                           "cited_by_total": len(cited_by), "cited_by_withheld": cut,
                                           "canon_fingerprint": fp}, patterns)
            elif cid.startswith("E"):
                for table, layer in (("edges_core", "core"), ("edges_leaf", "leaf")):
                    row = con.execute(f"SELECT * FROM {table} WHERE edge_id = ?", (cid,)).fetchone()
                    if row:
                        docs = con.execute(
                            "SELECT es.source_id, d.name, d.doc_type, d.tier, d.sourceUrl, d.archive_url "
                            "FROM edge_sources es LEFT JOIN documents d ON d.id = es.source_id "
                            "WHERE es.edge_id = ?", (cid,)).fetchall()
                        kept, cut = fit([dict(r) for r in docs], ceiling)
                        return self._scrubbed({"kind": "edge", "layer": layer, "record": dict(row),
                                               "cites": kept, "cites_total": len(docs), "cites_withheld": cut,
                                               "dockets": [r["source_id"] for r in docs
                                                           if str(r["source_id"]).startswith("CL:")],
                                               "canon_fingerprint": fp}, patterns)
            elif cid.startswith("D"):
                row = con.execute("SELECT * FROM deals WHERE id = ?", (cid,)).fetchone()
                if row:
                    return self._scrubbed({"kind": "deal", "record": dict(row), "canon_fingerprint": fp}, patterns)
            else:
                row = con.execute("SELECT * FROM nodes WHERE id = ?", (cid,)).fetchone()
                if row:
                    counts = {}
                    for table in ("edges_core", "edges_leaf"):
                        counts[table] = {
                            "as_source": con.execute(f"SELECT count(*) FROM {table} WHERE source = ?", (cid,)).fetchone()[0],
                            "as_target": con.execute(f"SELECT count(*) FROM {table} WHERE target = ?", (cid,)).fetchone()[0]}
                    record = dict(row)
                    out = {"kind": "node", "record": record, "edges": counts, "canon_fingerprint": fp}
                    if record.get("schema") == "Person" and not identity:
                        held = [c for c in IDENTITY_COLUMNS if record.get(c) not in (None, "")]
                        for c in held:
                            record[c] = WITHHELD
                        if held:
                            out["withheld"] = {"columns": held, "how": "call cite with identity: true"}
                    return self._scrubbed(out, patterns, person=record.get("schema") == "Person")
        finally:
            con.close()
        raise ToolError(f"{cid} is not in nodes, deals, documents or either edge table")

    def path_grade(self, hops):
        """The chain's floor and weakest hops (wt.graph.path_grade), read from both edge tables."""
        if hops is not None and not isinstance(hops, list):
            raise ToolError("hops is a list of hop tokens, such as edge ids")
        tokens = [str(t).strip() for t in (hops or []) if str(t).strip()]
        con = self.connect()
        con.row_factory = sqlite3.Row
        try:
            fp = canon_fingerprint(con)
            edges, layers = {}, {}
            for tok in tokens:
                if tok.startswith("same:"):
                    continue
                for table, layer in (("edges_core", "core"), ("edges_leaf", "leaf")):
                    row = con.execute(f"SELECT * FROM {table} WHERE edge_id = ?", (tok,)).fetchone()
                    if row:
                        edges[tok], layers[tok] = dict(row), layer
                        break
        finally:
            con.close()
        try:
            graded = path_grade.grade_path(path_grade.hops_from_tokens(tokens, edges))
        except ValueError as e:
            self.log.record(LOG_SOURCE, "path_grade " + " ".join(tokens), verdict="error", note=str(e)[:200])
            raise ToolError(str(e))
        for h in graded["hops"]:
            h["layer"] = layers.get(h["hop"], "identity")
        self.log.record(LOG_SOURCE, "path_grade " + " ".join(tokens), n_results=len(tokens),
                        note="floor " + graded["floor"])
        graded["canon_fingerprint"] = fp
        return graded


# ----------------------------------------------------------------- JSON-RPC ----

def _error(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def _result(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _text(data, is_error=False):
    text = data if isinstance(data, str) else dumps(data)
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(canon: Canon, name, args):
    args = args or {}
    if name == "schema":
        return canon.schema()
    if name == "query":
        return canon.query(args.get("sql", ""), args.get("limit"), args.get("max_chars"),
                           args.get("identity") is True)
    if name == "search":
        return canon.search(args.get("term", ""), args.get("table"), args.get("limit"))
    if name == "cite":
        return canon.cite(args.get("id", ""), args.get("identity") is True, args.get("max_chars"))
    if name == "path_grade":
        return canon.path_grade(args.get("hops"))
    raise ToolError(f"unknown tool {name!r}; the tools are schema, query, search, cite, path_grade")


def handle(msg, canon: Canon):
    """One JSON-RPC message in, one response dict out, or None for a notification. Pure apart
    from the tool calls themselves."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request")
    method, mid = msg.get("method"), msg.get("id")
    if method is None:
        return None                                   # a response or an unknown shape: ignored
    if str(method).startswith("notifications/"):
        return None
    params = msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        return _result(mid, {"protocolVersion": asked if asked in PROTOCOL_VERSIONS else LATEST,
                             "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS})
    if method == "ping":
        return _result(mid, {})
    if method == "tools/list":
        return _result(mid, {"tools": TOOLS})
    if method == "tools/call":
        try:
            return _result(mid, _text(call_tool(canon, params.get("name"), params.get("arguments"))))
        except ToolError as e:
            return _result(mid, _text(str(e), is_error=True))
    return _error(mid, -32601, f"method not found: {method}")


def serve(canon: Canon, stdin=None, stdout=None, stderr=None):
    """Read messages line by line until EOF. Each response is one line."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            resp = _error(None, -32700, f"parse error: {e}")
        else:
            try:
                resp = handle(msg, canon)
            except Exception as e:  # noqa: BLE001 - a crashed tool is reported, never fatal to the server
                print(f"lt-canon: {type(e).__name__}: {e}", file=stderr, flush=True)
                resp = _error(msg.get("id") if isinstance(msg, dict) else None, -32603, f"internal error: {type(e).__name__}")
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False, default=str) + "\n")
            stdout.flush()


def _utf8_stdio():
    """UTF-8 and bare line feeds, whatever the code page. A pipe on Windows defaults to the code page, where a row's
    letters raise an encoding error. A lone surrogate in a request leaves as its JSON escape, and a bad byte in one reads
    as a replacement character and answers a parse error."""
    sys.stdin.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", default=str(DEFAULT_OUT), help="the projection (default work/canon.db)")
    ap.add_argument("--log", default=None, help="the search log (default work/mcp_canon/search_log.csv)")
    a = ap.parse_args(argv)
    db = Path(a.db)
    if not db.exists():
        print(f"lt-canon: {db} is missing; build it first: python3 -m wt.sqlite_export.build",
              file=sys.stderr)
        return 3
    canon = Canon(db, a.log)
    _utf8_stdio()
    print(f"lt-canon: serving {db} read-only; log {canon.log.path}", file=sys.stderr, flush=True)
    serve(canon)
    return 0


if __name__ == "__main__":
    sys.exit(main())
