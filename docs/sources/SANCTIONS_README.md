# Source: OFAC sanctions lists and the Consolidated Screening List: operator guide

> Code: `wt/sources/sanctions/`. Catalogue rows: `LEGAL-04` (OFAC) and `LEGAL-05` (the
> Consolidated Screening List) in `docs/sources/data_catalogue.csv`. Tests: `tests/test_sanctions.py`
> (offline, frozen synthetic files under `tests/fixtures/sanctions/`). Built 2026-09-30.

## What it is

Two custodians publish the sanctions and screening lists the graph needs as primary records.
Treasury's Office of Foreign Assets Control publishes the Specially Designated Nationals list
(SDN) and a consolidated list of non-SDN designations (sectoral, correspondent-account and
other programs), each as three flat files: the entries, their addresses and their alternate
names. Commerce's International Trade Administration publishes the Consolidated Screening
List (CSL), one CSV that folds the OFAC lists together with the BIS Entity List, Denied
Persons, Unverified and Military End User lists, State's debarred parties and nonproliferation
sanctions. Both are Tier A at their custodian. Their job in the graph is the check underneath
an OpenSanctions hit (LEGAL-03, Tier C): OpenSanctions matches more names across more lists,
and this driver confirms a hit at the list entry, with its program, before it is stated.
Canon cites these lists through documents already; this driver holds the files with hashes and
screens names against them without a model in the loop.

## Access

Keyless downloads. A moved file is a STOP, never an empty list. All three URLs below served
live on 2026-09-30:

- OFAC's files from the Sanctions List Service, the client's default base:
  `https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/` with `SDN.CSV`,
  `ADD.CSV`, `ALT.CSV` (SDN) and `CONS_PRIM.CSV`, `CONS_ADD.CSV`, `CONS_ALT.CSV` (consolidated
  non-SDN). No header row; `-0-` marks a null; the entries file has 12 fields, addresses 6,
  alternate names 5; every file ends with a DOS end-of-file byte (0x1A) after its last CRLF,
  which the parser skips. The treasury.gov legacy base (`https://www.treasury.gov/ofac/downloads/`,
  lower-case names) served the SDN set and returned 404 for `cons_prim.csv`; `--ofac-base legacy`
  selects it.
- The CSL static file at
  `https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv`, a
  CSV with a header row (`source`, `name`, `type`, `programs`, `entity_number`, `alt_names`,
  `addresses`, `ids`, `source_list_url` among the columns this parser reads). The search API
  behind it takes a subscription key; the driver does not use it.

Pacing 1.0 s, bounded timeouts, retry on 429 and 5xx, User-Agent reads Latent Trace. Driver:

    python3 -m wt.sources.sanctions.run_sanctions --probe                  # egress + shape + known answer
    python3 -m wt.sources.sanctions.run_sanctions --pull                   # hold sdn, cons and csl under work/sanctions/<date>/
    python3 -m wt.sources.sanctions.run_sanctions --screen names.csv       # pull, then screen (columns: label, name)
    python3 -m wt.sources.sanctions.run_sanctions --pull --fetch-only      # keep the raw cache for a replay
    python3 -m wt.sources.sanctions.run_sanctions --pull --ofac-base legacy   # the treasury.gov path (404s on cons)
    python3 -m wt.sources.sanctions.run_sanctions --from-raw <dir> --screen names.csv
    python3 -m wt.sources.sanctions.run_sanctions --resolve-demo           # fixture cache -> PARTIAL stage

On Windows: `py -3.13` in place of `python3`. Each pull writes a listing (`listing_<date>.csv`:
name, URL, bytes, sha256; method M2), `counts.json` (entries by type and program) and
`RUN_DIGEST.md`; a screen writes `screen_results.csv` and one search-log row per name.

**Known-answer probe:** `--probe` downloads the SDN entries file, checks its shape (12 fields
per row, entries present) and looks for `ISLAMIC REVOLUTIONARY GUARD CORPS`, an SDN entry since
2007 under several programs (`--probe-name` overrides). A miss is exit 2.

## Schema (what we take)

| Field | Lands in |
|---|---|
| OFAC `ent_num` | the screen row's `entry` as `ofac:sdn:<ent_num>` or `ofac:cons:<ent_num>`; the deterministic key for a later `external_ids` stamp |
| OFAC `SDN_Name`, `alt_name` (a.k.a., f.k.a., n.k.a.) | the match index (primary names and aliases) |
| OFAC `SDN_Type` (individual, vessel, aircraft, blank for an entity) | `sdn_type` |
| OFAC `Program` (bracketed list) | `programs`, `;`-joined |
| OFAC address rows | held in the parsed entry; not staged |
| CSL `source`, `entity_number`, `_id`, `alt_names`, `programs`, `type` | the screen row's `source` and `entry` (`csl:<source>:<entity_number or _id>`) |

Nothing here writes a node or an edge. A screen hit becomes a canon fact only in a kickoff that
cites the list entry (its `source_list_url` or the OFAC entry page) as a document and stamps
the `ent_num` on the node the reviewer has identified.

## Coverage

Every current OFAC designation (SDN and the consolidated non-SDN programs) and every list the
CSL folds. The files are the current state only: a delisted party drops out, so a `none` today
says nothing about last year. OFAC publishes changes most business days; the CSL updates on
each source's cadence. We pull per job and hold the dated files; a diff between two pulls is
`python3 -m wt.sources._base.listing diff <prior> <current>`.

## Join keys

| Peer | Our key | Their key | Class |
|---|---|---|---|
| OpenSanctions (`wt/checkers/opensanctions.py`) | the OFAC `ent_num` (OpenSanctions carries the SDN entry number in its identifiers for OFAC-sourced entities; the property name is confirmed at the first joint run) | `ent_num` | deterministic once confirmed; until then the name and program pair |
| canon `nodes_v2.csv` | `external_ids` token `ofac:<ent_num>` after a reviewed hit | `ent_num` | deterministic ID (only after a reviewed match) |
| canon nodes (first contact) | `name` + `alias` core tokens | `SDN_Name`, `alt_name` | fuzzy: `exact` and `alias` are string-equal after normalization, `joined` is the same letters with other word breaks (Ali Reza and Alireza), `tokens` is a subset match on two or more tokens; every class is a lead and routes through `wt.graph.near_miss` and the ER procedure, never auto-merge |
| BIS Entity List, State debarred parties | none direct | CSL `source` and `entity_number` | the CSL row is the record; cite its `source_list_url` |
| OFAC lists (this driver) | CSL `entity_number` on a row whose `source` is the SDN list | OFAC `ent_num` | deterministic: IRGC is 10391 on both, and the CSL's SDN source holds 19,452 rows, the SDN entry count (pull 2026-09-30) |

A single-token query never token-matches (a surname alone against a list of thousands is the
namesake trap), and a `tokens` hit on a common core ("international trading") is a hypothesis
to read at the entry, not a screen result to state.

## Quality caveats

- The legacy OFAC files cap field lengths (a long remarks field is cut in the CSV form; prior
  knowledge, check at the probe); the SLS XML carries the full record. A row with the wrong
  field count is a STOP, never a guess.
- Transliterated names (Arabic, Cyrillic, Chinese) carry many aliases; a query spelled
  differently from every alias misses. Search by identifier (passport, tax number, IMO) in
  the entry's remarks before treating a miss as a clearance.
- The CSL repeats the OFAC entries under its own `source` labels, so one name can hit twice;
  `screen_results.csv` carries one row per list hit and the reviewer reads both.
- File encoding: the OFAC files are Latin-1; the CSL is UTF-8. The client decodes each
  accordingly and holds the original bytes.

## Legal / licensing

U.S. government works, public domain. No key, no rate stated; the driver paces at one request
a second and holds the files rather than re-fetching per name.
