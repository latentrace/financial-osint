"""Validate and render the Latent Trace data catalogue.

One catalogue of every data source Latent Trace uses or
could use, grouped, sorted and prioritized. The rows live in docs/sources/data_catalogue.csv, one
source per row; this tool checks each row against the ranking rules and writes
docs/sources/Data_Catalogue.md from them, so the readable catalogue cannot drift from the table.

    python3 tools/data_catalogue.py            # validate, then write the Markdown
    python3 tools/data_catalogue.py --check    # validate and confirm the Markdown is current
    python3 tools/data_catalogue.py --claim-check [--fetch] [--days N]
                                               # an id two open branches added for different sources

Exit 1 on a rule violation, or under --check when the Markdown differs from a fresh render. To add
or change a source, edit the CSV and run the tool; never edit the Markdown by hand.

Branches that open in parallel each append a row under the next
free id, so a duplicate id shows only once one has merged and the other is rebased (LEGAL-47 and
NET-28 on 2026-10-21, renumbered by hand). --claim-check reads each recent origin/claude/* branch's
catalogue, takes the ids it added over its own merge-base, adds this checkout's working copy, and
reports any id claimed for two different sources, among the branches or against the base. Run it
before numbering a row and again before the push; --fetch refreshes the refs first. It reads refs
and prints: nothing is merged, pushed or renumbered. Exit 1 on a collision, 2 when git cannot read
the refs. It catches an id taken twice, not one source entered under two ids.

Two branches that each add rows and re-render can merge clean
into a stale Markdown: a pair of earlier jobs changed different lines of it, and the
one line both changed (the total) came out the same, so main kept a render one source short and two
tests went red until #313. The render now carries a digest of its own body on one line under the
header comment. Two branches that render different catalogues write different digests there, so
the second merge stops on a conflict (GitHub's merge button refuses it) instead of landing stale.
Resolve the CSV, then run the tool; the write mode never reads the Markdown, so conflict markers in
it do no harm.

The public export carries fifteen of the twenty-one columns: the six
that rank a private build queue stay home. The mode follows the header the tool reads, and only those
fifteen columns, exactly, choose it: validate then checks what the fifteen can show, and render orders
by group, coverage, tier and id. A private table that lost a column is still refused. The private output does not
move.

Three columns answer what a reader asks first: cost, api_key and
coverage, each from a closed list (COSTS, API_KEYS, PLACES and US_STATES). The page opens with how to
read a row and three ways in (by focus area, by country, by cost and key); inside a focus area the rows
run global, United States, single states, then other countries. The ranking sections close the private
page. The existing keys column is unchanged: it names the identifiers a source joins on.

A row's known answer is a public example, never a case's. A probe read for a
case (a subject's company number, a surname, a bond code, a register entry) tells every reader of the row
who the case is about, so take a record the custodian or a published guide already shows, and write it in
the evidence column, which the public table drops. The export stops on a public cell that says "known
answer", and the export lint's case-token class reads what the
case folders carry.
"""
import argparse
import csv
import datetime
import hashlib
import io
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wt.mcp_catalogue.table import (API_KEYS, COSTS, CSV_PATH, GROUP_TITLES, GROUPS, PUBLIC_FIELDS,  # noqa
                                    STATUSES, TIERS, US, coverage_places, load)
from wt.paths import ROOT  # noqa

CSV_REL = CSV_PATH.relative_to(ROOT).as_posix()
MD_PATH = ROOT / "docs" / "sources" / "Data_Catalogue.md"

FIELDS = ["id", "group", "source", "custodian", "url", "answers", "keys", "access", "cost", "api_key",
          "coverage", "licence", "tier", "status", "value", "effort", "priority", "queue", "next_step",
          "evidence", "reviewed"]
RANKING = ("value", "effort", "priority", "queue", "next_step", "evidence")

GROUP_ORDER = {g: i for i, (g, _) in enumerate(GROUPS)}

LIVE = {"tested-client", "per-job", "connector", "manual"}
PARKED = {"watch", "dropped", "closed"}

PRIORITIES = {
    "P1": "Core. Live now and high value. Keep the client, key and probe healthy.",
    "P2": "Build next. High value, access in hand or keyless, small or medium effort; "
          "worked in queue order.",
    "P3": "On demand. Medium value, a large or gated next step, or parked until a story "
          "needs it.",
    "P4": "Watch or closed. Low value today, dropped, on a watchlist, or no public source.",
}
VALUES = {"H": "high", "M": "medium", "L": "low"}
EFFORTS = {"S": "small", "M": "medium", "L": "large"}
US_STATES = (
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas",
    "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming")
# Countries by their short English names, and the few regions a row covers as one. A row for a place not
# listed here adds the place in the same change.
PLACES = (
    "Albania", "Australia", "Bahamas", "Belgium", "Bulgaria", "Canada", "Cayman Islands", "Cyprus", "Czechia", "Eastern Caribbean",
    "Estonia", "European Union", "France", "Germany", "Hong Kong", "Hungary", "India", "Kazakhstan", "Luxembourg",
    "Middle East and Africa", "Mongolia", "Netherlands", "Nigeria", "Romania", "Russia", "Serbia", "Singapore", "Slovakia",
    "South Africa", "Southern Africa", "Sweden", "Switzerland", "Türkiye", "Ukraine", "United Arab Emirates",
    "United Kingdom", US)
COVERAGE_HEADS = ("Global", US, "United States, by state", "Other countries and regions",
                  "Coverage not yet verified")
ORDER_P = {p: i for i, p in enumerate(PRIORITIES)}
ORDER_V = {v: i for i, v in enumerate(VALUES)}
ORDER_T = {t: i for i, t in enumerate(TIERS)}
ID_RE = re.compile(r"^([A-Z]+)-(\d{2})$")
REQUIRED = ("id", "group", "source", "answers", "access", "cost", "api_key", "coverage", "status", "value",
            "effort", "priority", "next_step", "reviewed")
PUBLIC_REQUIRED = ("id", "group", "source", "answers", "access", "cost", "api_key", "coverage", "tier",
                   "status", "reviewed")
FINDING_NEW_SOURCES = (
    "An official site that answers questions through an AI assistant (America.gov since "
    "2026-09-29, and the agency assistants that follow it) is a reconnaissance layer over "
    "the custodian's machine routes. The assistant cites the pages it answered from, and "
    "the page it runs on calls APIs, data services or MCP servers in turn; each of those is "
    "a candidate source to instrument, graded on its own once confirmed at the custodian. "
    "A person runs the reconnaissance within the site's robots file (the NET-18 row), lists "
    "the upstream endpoints, and adds each as a row here. GovInfo's MCP server (LEGIS-01) "
    "surfaced this way. The answers themselves stay leads.")


def coverage_problem(text):
    """Why a coverage cell is outside its list, or None: `global`, `unverified`, or places joined by `; `,
    each a name in PLACES or `United States: <state>[, <state>]`."""
    if text in ("global", "unverified"):
        return None
    for part in text.split("; "):
        if part.startswith(US + ": "):
            bad = [s for s in part[len(US) + 2:].split(", ") if s not in US_STATES]
            if bad:
                return f"{', '.join(bad)} is not a U.S. state"
        elif part not in PLACES:
            return f"{part!r} is not global, unverified or a place in PLACES"
    return None


def fact_problems(rid, r):
    """The breaches of the three reader facts on one row, shared by the private and the public rules."""
    problems = []
    for field, vocab in (("cost", COSTS), ("api_key", API_KEYS)):
        if r[field] not in vocab:
            problems.append(f"{rid}: {field} {r[field]!r} not in {list(vocab)}")
    why = coverage_problem(r["coverage"] or "")
    if why:
        problems.append(f"{rid}: coverage: {why}")
    if (r["status"] == "closed") != (r["cost"] == "closed"):
        problems.append(f"{rid}: cost closed and status closed go together")
    return problems


def validate(header, rows):
    """Every rule breach as one line; an empty list means the catalogue is consistent."""
    if header == PUBLIC_FIELDS:
        return validate_public(rows)
    problems = []
    if header != FIELDS:
        problems.append(f"header: expected {FIELDS}, found {header}")
        return problems
    seen, queues = set(), {}
    for n, r in enumerate(rows, start=2):
        rid = r["id"] or f"line {n}"
        problems += fact_problems(rid, r)
        for f in REQUIRED:
            if not (r.get(f) or "").strip():
                problems.append(f"{rid}: {f} is empty")
        m = ID_RE.match(r["id"])
        if not m:
            problems.append(f"{rid}: id must look like GROUP-NN")
        elif m.group(1) != r["group"]:
            problems.append(f"{rid}: id prefix does not match group {r['group']}")
        if r["id"] in seen:
            problems.append(f"{rid}: duplicate id")
        seen.add(r["id"])
        if r["group"] not in GROUP_TITLES:
            problems.append(f"{rid}: unknown group {r['group']}")
        for field, vocab in (("status", STATUSES), ("value", VALUES), ("effort", EFFORTS),
                             ("priority", PRIORITIES), ("tier", TIERS)):
            if r[field] not in vocab:
                problems.append(f"{rid}: {field} {r[field]!r} not in {sorted(vocab)}")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["reviewed"] or ""):
            problems.append(f"{rid}: reviewed must be YYYY-MM-DD")
        p, s, v, e, q = r["priority"], r["status"], r["value"], r["effort"], r["queue"].strip()
        if p == "P1" and not (s in LIVE and v == "H"):
            problems.append(f"{rid}: P1 needs a live status and value H")
        if p == "P2":
            if v != "H" or e not in ("S", "M") or s in PARKED | {"requested", "on-trigger"}:
                problems.append(f"{rid}: P2 needs value H, effort S or M, and access in hand")
            if not q.isdigit() or int(q) < 1:
                problems.append(f"{rid}: P2 needs a queue position")
        if q and p != "P2":
            problems.append(f"{rid}: only P2 rows carry a queue position")
        if q.isdigit():
            if q in queues:
                problems.append(f"{rid}: queue {q} already used by {queues[q]}")
            queues[q] = r["id"]
        if s in PARKED and p != "P4":
            problems.append(f"{rid}: status {s} belongs in P4")
        if s in ("on-trigger", "requested") and p not in ("P3", "P4"):
            problems.append(f"{rid}: status {s} belongs in P3 or P4")
        if v == "L" and p != "P4":
            problems.append(f"{rid}: value L belongs in P4")
    return problems


def validate_public(rows):
    """The rules the public columns can show: an empty required cell, an id out of its group or
    used twice, a word outside the status and tier lists, a review date in another form."""
    problems, seen = [], set()
    for n, r in enumerate(rows, start=2):
        rid = r["id"] or f"line {n}"
        problems += fact_problems(rid, r)
        for f in PUBLIC_REQUIRED:
            if not (r.get(f) or "").strip():
                problems.append(f"{rid}: {f} is empty")
        m = ID_RE.match(r["id"])
        if not m:
            problems.append(f"{rid}: id must look like GROUP-NN")
        elif m.group(1) != r["group"]:
            problems.append(f"{rid}: id prefix does not match group {r['group']}")
        if r["id"] in seen:
            problems.append(f"{rid}: duplicate id")
        seen.add(r["id"])
        if r["group"] not in GROUP_TITLES:
            problems.append(f"{rid}: unknown group {r['group']}")
        for field, vocab in (("status", STATUSES), ("tier", TIERS)):
            if r[field] not in vocab:
                problems.append(f"{rid}: {field} {r[field]!r} not in {sorted(vocab)}")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["reviewed"] or ""):
            problems.append(f"{rid}: reviewed must be YYYY-MM-DD")
    return problems


def sort_key(r):
    q = int(r["queue"]) if r["queue"].strip().isdigit() else 999
    return (ORDER_P[r["priority"]], q, ORDER_V[r["value"]], r["source"].lower())


def cell(text):
    return " ".join((text or "").split()).replace("|", "/")


def source_cell(r):
    name = cell(r["source"])
    name = f"[{name}]({r['url'].strip()})" if r["url"].strip() else name
    return f"{name} · {cell(r['custodian'])}" if r["custodian"].strip() else name


def priority_cell(r):
    q = f" #{r['queue']}" if r["queue"].strip() else ""
    return f"{r['priority']}{q} · {r['value']}/{r['effort']}"


def with_digest(out, digest_at):
    digest = hashlib.sha256("\n".join(out).encode("utf-8")).hexdigest()[:12]
    out.insert(digest_at, f"<!-- Render digest {digest}. Two branches that change the catalogue conflict "
               "on this line; resolve the CSV, then run python3 tools/data_catalogue.py rather than "
               "merging this file by hand. -->")
    return "\n".join(out)


# --- the reader's page: three facts on every row, sections by focus area ------------------------

def anchor(title):
    """The fragment a Markdown host gives a heading: lower case, punctuation gone, spaces to hyphens."""
    return re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")


def coverage_class(text):
    """Where a row sits inside its section: 0 global, 1 United States, 2 a state, 3 elsewhere, 4 unverified."""
    if text == "global":
        return 0
    if text == US:
        return 1
    if text.startswith(US + ": "):
        return 2
    return 4 if text == "unverified" else 3


def reader_key(r):
    return (coverage_class(r["coverage"]), r["coverage"] if coverage_class(r["coverage"]) > 1 else "",
            ORDER_T[r["tier"]], r["id"])


def _counted(rows, column, vocab):
    """`21 free, 3 free with limits`: a column's values in the vocabulary's order, zeros left out."""
    counts = [(sum(1 for r in rows if r[column] == v), v) for v in vocab]
    return ", ".join(f"{n} {v}" for n, v in counts if n)


def _ids(rows):
    return ", ".join(r["id"] for r in sorted(rows, key=lambda r: (GROUP_ORDER[r["group"]], r["id"])))


def _how_to_read(add, rows):
    add("## How to read a row")
    add("")
    add("Three columns answer the first questions about any source.")
    add("")
    add("**Coverage** is the country whose records the source holds. `global` means it is not tied to one "
        "country. A source for one U.S. state reads `United States: Delaware`, and a source for a few "
        "countries lists them.")
    add("")
    add("**Cost** is what the record costs to reach.")
    add("")
    add("| Cost | Meaning | Sources |")
    add("|---|---|---|")
    for c, meaning in COSTS.items():
        add(f"| {c} | {meaning} | {sum(1 for r in rows if r['cost'] == c)} |")
    add("")
    add("**API key** is what you need in hand before the first request.")
    add("")
    add("| API key | Meaning | Sources |")
    add("|---|---|---|")
    for k, meaning in API_KEYS.items():
        add(f"| {k} | {meaning} | {sum(1 for r in rows if r['api_key'] == k)} |")
    add("")
    add("The cost and key columns give the least a reader needs to get the record. Where a source has a "
        "keyless page and a keyed API, the row says `none` and the access column describes the API. The "
        "words after `Keys:` in a row are a different thing: the identifiers the source joins on, such as "
        "a company number.")
    add("")
    add("**Status** says how far this toolkit has gone with the source.")
    add("")
    add("| Status | Meaning |")
    add("|---|---|")
    for s, meaning in STATUSES.items():
        add(f"| {s} | {meaning} |")
    add("")
    add("**Tier** grades how close a source stands to the original record.")
    add("")
    add("| Tier | Meaning |")
    add("|---|---|")
    for t, meaning in TIERS.items():
        add(f"| {t} | {meaning} |")
    add("")


def _at_a_glance(add, rows, by_group, ranked):
    add("## At a glance")
    add("")
    add("Sources are grouped by the question they answer, and each name links to its section. A row's ID "
        "starts with its section's letters, so `CORP-03` sits under corporate identity. Free counts the "
        "sources with no cap, no condition and no paid tier. Needs a key counts free and paid keys "
        "together.")
    add("")
    extra = "".join(f" {p} |" for p in PRIORITIES) if ranked else ""
    add("| Focus area | IDs | Sources | Free | Paid only | Needs a key | Needs an account |" + extra)
    add("|---|---|---|---|---|---|---|" + ("---|" * len(PRIORITIES) if ranked else ""))

    def counts(rs):
        out = [len(rs), sum(1 for r in rs if r["cost"] == "free"), sum(1 for r in rs if r["cost"] == "paid"),
               sum(1 for r in rs if r["api_key"] in ("free key", "paid key")),
               sum(1 for r in rs if r["api_key"] == "account")]
        return out + ([sum(1 for r in rs if r["priority"] == p) for p in PRIORITIES] if ranked else [])
    for g, title in GROUPS:
        add(f"| [{title}](#{anchor(title)}) | `{g}` | " + " | ".join(str(c) for c in counts(by_group[g])) + " |")
    add("| **All** | | " + " | ".join(f"**{c}**" for c in counts(rows)) + " |")
    add("")


def _by_country(add, rows):
    add("## Find a source by country")
    add("")
    add("Inside each section the rows run in this order: global sources, the United States, single U.S. "
        "states, then other countries by name. Search this page for an ID to jump to its row. A source that "
        "covers several places is counted under each of them.")
    add("")
    held = {}
    for r in rows:
        for place in coverage_places(r["coverage"]):
            held.setdefault(place, []).append(r)
    add("| Coverage | Sources | Where |")
    add("|---|---|---|")
    for place in sorted(held, key=lambda p: (coverage_class(p), p)):
        rs = held[place]
        where = _ids(rs) if len(rs) <= 15 else "in every section, under " + (
            "Global" if place == "global" else "United States")
        add(f"| {place} | {len(rs)} | {where} |")
    add("")


def _cost_and_keys(add, rows):
    add("## What costs money and what needs a key")
    add("")
    free = sum(1 for r in rows if r["cost"] == "free")
    add(f"{free} of the {len(rows)} sources are free with no condition. The rest, by ID:")
    add("")
    add("| What to expect | Sources |")
    add("|---|---|")
    for label, column, value in (("Paid, with no free route", "cost", "paid"),
                                 ("Free route, with more for sale", "cost", "free and paid tiers"),
                                 ("Free, with a cap or condition", "cost", "free with limits"),
                                 ("Needs a paid API key", "api_key", "paid key"),
                                 ("Needs a free API key", "api_key", "free key"),
                                 ("Needs an account or an approved application", "api_key", "account"),
                                 ("Cost not yet verified", "cost", "unverified"),
                                 ("Key not yet verified", "api_key", "unverified")):
        rs = [r for r in rows if r[column] == value]
        if rs:
            add(f"| {label} | {_ids(rs)} |")
    add("")


def _sections(add, by_group, head, line, order=reader_key):
    """One section per focus area; inside it one table per coverage class, each under its own heading."""
    for g, title in GROUPS:
        rs = sorted(by_group[g], key=order)
        add(f"## {title}")
        add("")
        if not rs:
            add("No source yet.")
            add("")
            continue
        keyed = _counted(rs, "api_key", [k for k in API_KEYS if k != "none"])
        add(f"{len(rs)} sources. Cost: {_counted(rs, 'cost', COSTS)}. "
            + (f"Key or account needed: {keyed}." if keyed else "None needs a key or an account."))
        add("")
        classes = sorted({coverage_class(r["coverage"]) for r in rs})
        for c in classes:
            if len(classes) > 1:
                add(f"### {title}: {COVERAGE_HEADS[c]}")
                add("")
            add(head)
            add("|" + "---|" * (head.count("|") - 1))
            for r in rs:
                if coverage_class(r["coverage"]) == c:
                    add(line(r))
            add("")


def _closed_and_new(add, rows):
    add("## Closed doors")
    add("")
    add("Records with no public route, kept here so nobody searches for them again.")
    add("")
    add("| ID | Source | Why it is closed |")
    add("|---|---|---|")
    for r in (r for r in rows if r["status"] == "closed"):
        add(f"| {r['id']} | {source_cell(r)} | {cell(r['access'])} |")
    add("")
    add("## Finding new sources")
    add("")
    add(FINDING_NEW_SOURCES)
    add("")


def _answers(r):
    keys = cell(r["keys"]).rstrip(".")
    return cell(r["answers"]) + (f" Keys: {keys}." if keys else "")


def _access(r):
    licence = cell(r["licence"]).rstrip(".")
    return cell(r["access"]) + (f" Licence: {licence}." if licence else "")


def _facts(r):
    return f"{cell(r['coverage'])} | {r['cost']} | {r['api_key']}"


def _reviewed(rows):
    reviewed = sorted(r["reviewed"] for r in rows)
    return (f"on {reviewed[0]}" if reviewed[0] == reviewed[-1]
            else f"between {reviewed[0]} and {reviewed[-1]}")


def render(rows):
    if rows and "priority" not in rows[0]:
        return render_public(rows)
    rows = sorted(rows, key=sort_key)
    by_group = {g: [r for r in rows if r["group"] == g] for g, _ in GROUPS}
    in_group_order = sorted(rows, key=lambda r: (GROUP_ORDER[r["group"]], r["source"].lower()))
    out = []
    add = out.append
    add("# Latent Trace source guide")
    add("")
    add("<!-- Generated by tools/data_catalogue.py from docs/sources/data_catalogue.csv. "
        "Edit the CSV, then run the tool; do not edit this file by hand. -->")
    digest_at = len(out)  # the digest line goes here once the body is known
    add("")
    add(f"Find where a public record lives and what it takes to reach it. This is the data catalogue: "
        f"every data source Latent Trace uses or could use, {len(rows)} in all, grouped by the "
        f"question each one answers. Every row says which country the source covers, what it costs and "
        f"whether it needs a key. Rows were last reviewed "
        f"{_reviewed(rows)}. Keys and accounts are recorded in "
        "a private register; this file indexes every source, held or not, and "
        "ranks them at the end. Counts of canon documents in the Evidence column come from "
        "`data/documents_v2.csv` on the review date; re-derive them before citing one.")
    add("")
    _how_to_read(add, rows)
    _at_a_glance(add, rows, by_group, ranked=True)
    _by_country(add, rows)
    _cost_and_keys(add, rows)
    _sections(add, by_group,
              "| ID | Source | What it answers | Coverage | Cost | API key | Access | Status | Priority | "
              "Next step | Evidence |",
              lambda r: (f"| {r['id']} | {source_cell(r)} | {_answers(r)} | {_facts(r)} | "
                         f"{_access(r)} Tier {r['tier']}. | {r['status']} | {priority_cell(r)} | "
                         f"{cell(r['next_step'])} | {cell(r['evidence'])} |"),
              order=lambda r: reader_key(r)[:2] + sort_key(r))
    _closed_and_new(add, in_group_order)
    add("## How the ranking works")
    add("")
    add("The build queue. A reader looking for a source can stop here.")
    add("")
    add("| Priority | Meaning |")
    add("|---|---|")
    for p, meaning in PRIORITIES.items():
        add(f"| {p} | {meaning} |")
    add("")
    add("Value is mission fit: H answers a question on the beat "
        "or has carried evidence on a live front, M helps a front or supplies "
        "identity, L is off-mission today. Effort is the size of the next step, not of the whole "
        "build. The Priority column reads `P2 #4 · H/S`: priority, queue position, value, effort. "
        "Tier grades what a source yields under the source-tiering rule.")
    add("")
    add("## Build next")
    add("")
    add("The P2 queue in working order. Each item still runs through its own kickoff before any "
        "canon write.")
    add("")
    add("| # | ID | Source | Group | Effort | Next step |")
    add("|---|---|---|---|---|---|")
    for r in (r for r in rows if r["priority"] == "P2"):
        add(f"| {r['queue']} | {r['id']} | {source_cell(r)} | {GROUP_TITLES[r['group']]} | "
            f"{EFFORTS[r['effort']]} | {cell(r['next_step'])} |")
    add("")
    add("## Core")
    add("")
    add("The P1 sources the work stands on now.")
    add("")
    add("| ID | Source | Status | Next step |")
    add("|---|---|---|---|")
    for r in (r for r in in_group_order if r["priority"] == "P1"):
        add(f"| {r['id']} | {source_cell(r)} | {r['status']} | {cell(r['next_step'])} |")
    add("")
    return with_digest(out, digest_at)


def render_public(rows):
    """The public page: every row's public columns, by focus area and coverage, with no ranking."""
    rows = sorted(rows, key=lambda r: (GROUP_ORDER[r["group"]], ORDER_T[r["tier"]], r["id"]))
    by_group = {g: [r for r in rows if r["group"] == g] for g, _ in GROUPS}
    out = []
    add = out.append
    add("# Latent Trace source guide")
    add("")
    add("<!-- Generated by tools/data_catalogue.py from docs/sources/data_catalogue.csv. "
        "Edit the CSV, then run the tool; do not edit this file by hand. -->")
    digest_at = len(out)
    add("")
    add(f"Find where a public record lives and what it takes to reach it. The guide lists {len(rows)} "
        "data sources, grouped by the question each one answers. Every row says which country the "
        "source covers, what it costs and whether it needs a key, then how to reach it and on what "
        f"terms. Rows were last reviewed {_reviewed(rows)}. A route or a term can change, so "
        "read the source before relying on a row.")
    add("")
    _how_to_read(add, rows)
    _at_a_glance(add, rows, by_group, ranked=False)
    _by_country(add, rows)
    _cost_and_keys(add, rows)
    _sections(add, by_group,
              "| ID | Source | What it answers | Coverage | Cost | API key | How to reach it | Status | Tier |",
              lambda r: (f"| {r['id']} | {source_cell(r)} | {_answers(r)} | {_facts(r)} | {_access(r)} | "
                         f"{r['status']} | {r['tier']} |"))
    _closed_and_new(add, rows)
    return with_digest(out, digest_at)


# --- claim check: an id two open branches added for different sources ----------------------------

def rows_from_text(text):
    """The rows of a catalogue held as text (`git show <ref>:<csv>`, a fixture). ValueError when it has
    no id and source columns, as a file left with merge-conflict markers has not."""
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not {"id", "source"} <= set(reader.fieldnames or []):
        raise ValueError("no id and source columns")
    return [r for r in reader if (r.get("id") or "").strip()]


def id_sources(rows):
    return {r["id"].strip(): r.get("source") or "" for r in rows}


def added_rows(base_rows, branch_rows):
    """{id: source} for the ids a branch has that its base does not: the rows it claims. A row it only
    edits keeps its id and claims nothing."""
    have = {r["id"].strip() for r in base_rows}
    return {i: s for i, s in id_sources(branch_rows).items() if i not in have}


def _same_source(source):
    return " ".join(source.split()).casefold()


def pending_claims(claims, base):
    """`claims` without the rows that have landed: one whose source the base already holds under any id,
    since a merge may have renumbered it (a squash-merged branch is never deleted, and its tip keeps the
    id it first took). A branch left with no row drops out."""
    landed = {_same_source(s) for s in (base or {}).values()}
    kept = {label: {i: s for i, s in ids.items() if _same_source(s) not in landed}
            for label, ids in claims.items()}
    return {label: ids for label, ids in kept.items() if ids}


def claim_conflicts(claims, base=None, base_label="base"):
    """Every id taken for two different sources, in id order. `claims` is {label: {id: source}}, one per
    branch; `base` is {id: source} for the rows now on the base. A claim that has landed (see
    pending_claims) is not one. The base counts only for an id some branch claims; a branch row stacked
    on another's, under one source, agrees with it. Each conflict is
    {"id": ..., "claimants": [(label, source), ...]}."""
    base = base or {}
    claims = pending_claims(claims, base)
    found = []
    for rid in sorted({i for ids in claims.values() for i in ids}):
        who = [(label, ids[rid]) for label, ids in sorted(claims.items()) if rid in ids]
        if rid in base:
            who.insert(0, (base_label, base[rid]))
        if len({_same_source(s) for _, s in who}) > 1:
            found.append({"id": rid, "claimants": who})
    return found


def next_free(base, claims):
    """{group: id}: one above the highest number any group has on the base or in any claim. Numbers
    below it are never reused; the sequences have gaps that older rows and notes may still name."""
    top = {g: 0 for g, _ in GROUPS}
    for ids in (base, *claims.values()):
        for rid in ids:
            m = ID_RE.match(rid)
            if m and m.group(1) in top:
                top[m.group(1)] = max(top[m.group(1)], int(m.group(2)))
    return {g: f"{g}-{n + 1:02d}" for g, n in top.items()}


def claim_report(claims, base, base_label, considered, notes=()):
    """The report as printed lines (ASCII only): who claims what, each collision with every source, the
    next free ids. `considered` is how many recent branches were read; a zero there is said, not passed."""
    claims = pending_claims(claims, base)
    conflicts = claim_conflicts(claims, base, base_label)
    out = [f"claim-check against {base_label}: READ {considered} recent claude/* branch(es); "
           f"{len(claims)} claimant(s) add catalogue ids (refs as last fetched; --fetch reads fresh)"]
    if not considered:
        out.append("WARN no branch inside the window, so a clean result says nothing about the open "
                   "pull requests: --fetch refreshes the refs, --days widens the window")
    out += [f"  {label}: " + " ".join(sorted(ids)) for label, ids in sorted(claims.items())]
    out += [f"UNREAD {n}" for n in notes]
    for c in conflicts:
        out.append(f"COLLISION {c['id']} is claimed for {len(c['claimants'])} sources:")
        out += [f"    {label}: {source}" for label, source in c["claimants"]]
    if conflicts:
        out.append(f"{len(conflicts)} collision(s). An id belongs to one source: settle which claimant "
                   "keeps each, and give the others ids from the next line.")
    else:
        out.append(f"no collision among {len({i for ids in claims.values() for i in ids})} claimed id(s)")
    nxt = next_free(base, claims)
    out.append(f"next id above {base_label} and every open claim: " + " ".join(nxt[g] for g, _ in GROUPS))
    return [ln.encode("ascii", "replace").decode("ascii") for ln in out]


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _catalogue_at(repo, rev):
    r = _git(repo, "show", f"{rev}:{CSV_REL}")
    return r.stdout if r.returncode == 0 else None


def open_claims(remote="origin", base="origin/main", repo=ROOT, since=None):
    """(base {id: source}, claims {label: {id: source}}, notes, considered). One claim set per pushed
    claude/* branch last committed on or after `since` (YYYY-MM-DD) whose catalogue differs from its
    merge-base with the base, plus this checkout's working copy, which stands in for its own pushed
    ref (a job that renumbered a row has a stale remote copy). A branch whose catalogue cannot be
    read is a note, not a silent skip. RuntimeError when git cannot read the base or the refs."""
    text = _catalogue_at(repo, base)
    if text is None:
        raise RuntimeError(f"git could not read {CSV_REL} at {base}")
    try:
        base_ids = id_sources(rows_from_text(text))
    except ValueError as e:
        raise RuntimeError(f"{base}:{CSV_REL}: {e}")
    r = _git(repo, "for-each-ref", f"refs/remotes/{remote}/claude",
             "--format=%(refname:short)|%(committerdate:short)")
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"no {remote}/claude/* refs to read; run git fetch {remote}, or pass --fetch")
    mine = _git(repo, "branch", "--show-current").stdout.strip()
    claims, notes, considered = {}, [], 0
    for line in sorted(r.stdout.splitlines()):
        ref, day = line.split("|")
        name = ref[len(remote) + 1:]
        if name == mine or (since and day < since):
            continue
        considered += 1
        diff = _git(repo, "diff", "--name-only", f"{base}...{ref}", "--", CSV_REL)
        if diff.returncode != 0:
            notes.append(f"{name}: git could not diff it against {base}")
            continue
        if not diff.stdout.strip():
            continue
        mb = _git(repo, "merge-base", base, ref).stdout.strip()
        before, after = _catalogue_at(repo, mb), _catalogue_at(repo, ref)
        try:
            added = added_rows(rows_from_text(before or ""), rows_from_text(after or ""))
        except ValueError as e:
            notes.append(f"{name}: {e}")
            continue
        if added:
            claims[name] = added
    working = Path(repo) / CSV_REL
    mb = _git(repo, "merge-base", base, "HEAD").stdout.strip()
    if working.exists() and mb:
        try:
            added = added_rows(rows_from_text(_catalogue_at(repo, mb) or ""),
                               rows_from_text(working.read_text(encoding="utf-8")))
        except ValueError as e:
            notes.append(f"this checkout: {e}")
        else:
            if added:
                claims["this checkout" + (f" ({mine})" if mine else "")] = added
    return base_ids, claims, notes, considered


def claim_check(remote="origin", base="origin/main", repo=ROOT, since=None, fetch=False):
    """(report lines, collisions): the open branches' catalogue claims checked against each other and the
    base. `fetch` first refreshes origin/claude/* and the base ref. RuntimeError when git cannot read."""
    if fetch:
        specs = [f"+refs/heads/claude/*:refs/remotes/{remote}/claude/*"]
        if base.startswith(remote + "/"):
            head = base[len(remote) + 1:]
            specs.append(f"+refs/heads/{head}:refs/remotes/{remote}/{head}")
        if _git(repo, "fetch", "--prune", remote, *specs).returncode != 0:
            raise RuntimeError(f"git fetch {remote} failed")
    base_ids, claims, notes, considered = open_claims(remote, base, repo, since)
    return (claim_report(claims, base_ids, base, considered, notes),
            claim_conflicts(claims, base_ids, base))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="validate and confirm the Markdown is current; write nothing")
    ap.add_argument("--claim-check", action="store_true",
                    help="report an id that two open claude/* branches added for different sources; "
                         "writes nothing")
    claim = ap.add_argument_group("with --claim-check")
    claim.add_argument("--fetch", action="store_true", help="git fetch origin/claude/* and the base first")
    claim.add_argument("--days", type=int, default=7,
                       help="read branches last committed within this many days (default 7)")
    claim.add_argument("--date", default=datetime.date.today().isoformat(), help="today, YYYY-MM-DD")
    claim.add_argument("--remote", default="origin")
    claim.add_argument("--base", default="origin/main")
    claim.add_argument("--repo", default=str(ROOT), help="the checkout to read (a test passes a throwaway)")
    args = ap.parse_args(argv)
    if args.claim_check:
        if args.check:
            ap.error("--check and --claim-check are separate modes")
        since = (datetime.date.fromisoformat(args.date) - datetime.timedelta(days=args.days)).isoformat()
        try:
            lines, conflicts = claim_check(args.remote, args.base, args.repo, since, args.fetch)
        except RuntimeError as e:
            print(f"claim-check: {e}")
            return 2
        print("\n".join(lines))
        return 1 if conflicts else 0
    if args.fetch:
        ap.error("--fetch needs --claim-check")
    header, rows = load()
    problems = validate(header, rows)
    for p in problems:
        print(f"RULE {p}")
    if problems:
        return 1
    text = render(rows)
    if args.check:
        current = MD_PATH.read_text(encoding="utf-8") if MD_PATH.exists() else ""
        if current != text:
            print(f"STALE {MD_PATH.relative_to(ROOT)}: run python3 tools/data_catalogue.py")
            return 1
        print(f"OK {len(rows)} sources; {MD_PATH.relative_to(ROOT)} is current")
        return 0
    with open(MD_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"WROTE {MD_PATH.relative_to(ROOT)} ({len(rows)} sources)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
