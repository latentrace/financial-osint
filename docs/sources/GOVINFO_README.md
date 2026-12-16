# Source: GovInfo (Government Publishing Office): operator guide

> Code: `wt/sources/govinfo/`. Catalogue row: `LEGIS-01` in
> `docs/sources/data_catalogue.csv`. Connector stance: the MCP capability
> register's GovInfo row. Tests: `tests/test_govinfo.py` and `tests/test_sources_rawcache.py`
> (offline, frozen fixtures under `tests/fixtures/govinfo/`). Built 2026-09-30.

## What it is

GovInfo is the Government Publishing Office's repository of federal publications: the Federal
Register and the CFR, bill texts by version, committee reports and hearings, the Congressional
Record, public laws, U.S. Courts opinions, GAO reports, the Budget, presidential documents and
the Plum Book. Each package is the record at its custodian, so anything it returns is Tier A
under the source-tiering rule: it enters a deliverable as a quotation or close citation chipped [Primary] with a
ledger row carrying the URL and the date read. It reaches `data/*.csv` only through a kickoff
and the graph-mutation gate. For the graph it is the structured route to three things the
catalogue names: executive orders and Federal Register notices (the annual foreign-gifts list,
advisory-committee meetings, sanctions and FARA rule changes), bill texts by version for the
parked draft-bill trigger, and the Plum Book, which canon reached only through OpenSanctions.

GPO also runs an official remote MCP server over the same store (public preview since January
2026): `https://api.govinfo.gov/mcp`, tools `searchGovInfo` and `describePackageOrGranule`, the
same key in an `x-api-key` header. The client configuration for it is Tier D content: no agent
applies it. A person configures it by hand if they want the in-session route; this driver is
the scripted route and needs nothing but the key.

## Access

REST JSON at `https://api.govinfo.gov`, keyed. Endpoint shapes are prior-knowledge claims from
GPO's documentation (`github.com/usgpo/api`); the parser STOPs on a shape it does not
recognize. A probe on 2026-09-30 exercised `POST /search` live (the body, the
grammar and the result fields held); the other endpoints below are still unexercised live:

- `GET /collections`: the collection list with package and granule counts.
- `GET /collections/{code}/{lastModifiedStartDate}`: packages changed since a time.
- `GET /published/{start}/{end}?collection=A,B`: packages issued in a date window.
- `GET /packages/{packageId}/summary`, `/granules`, `/granules/{granuleId}/summary`.
- `GET /packages/{packageId}/{htm|pdf|xml|mods|premis|zip}`: a rendition, as bytes.
- `POST /search`: `{"query","pageSize","offsetMark","sorts","historical","resultLevel"}`;
  GovInfo's query syntax takes field filters such as `collection:FR` beside quoted phrases.
- `GET /related/{accessId}[/{collection}]`: related packages (a bill's versions, a law's
  Statutes at Large entry).

Key: an api.data.gov key, read as `GOVINFO_API_KEY` (fallback name `DATA_GOV_API_KEY`, since
one api.data.gov key serves many agency APIs) through `wt.graphdb._env`, sent as the
`X-Api-Key` header so it never rides in a URL. A FAC key is an api.data.gov key that
GovInfo accepts, and a SAM.gov key is refused with HTTP 401 (probe 2026-09-30). A refused key is a KEY-STOP (exit 4), the same as a missing
one. Pacing 0.6 s (api.data.gov's default ceiling is 1,000 requests an hour per key),
bounded timeouts, retry on 429 and 5xx, User-Agent reads Latent Trace. Driver:

    python3 -m wt.sources.govinfo.run_govinfo --probe                     # key + egress + known answer
    python3 -m wt.sources.govinfo.run_govinfo --search 'collection:FR "Executive Order 14338"'
    python3 -m wt.sources.govinfo.run_govinfo --package FR-2025-08-26 --rendition pdf
    python3 -m wt.sources.govinfo.run_govinfo --published 2026-09-01 2026-09-30 --collections FR,CPD
    python3 -m wt.sources.govinfo.run_govinfo --search ... --fetch-only   # keep the raw cache
    python3 -m wt.sources.govinfo.run_govinfo --from-raw <dir> --search ...   # replay, no key
    python3 -m wt.sources.govinfo.run_govinfo --resolve-demo              # fixture cache -> PARTIAL stage

On Windows: `py -3.13` in place of `python3`. Run `--fetch-only` where the key and egress are, keep
the raw cache with the job's receipts, and `--from-raw` anywhere; the raw cache carries a sha256 manifest and
the replay checks it. Every query lands in `work/govinfo/<job>/search_log.csv`; a search that
returns nothing is recorded as `empty` beside its query, never as an absence in the world.

**Known-answer probe:** `--probe` searches `"Executive Order 14338"` and reports HIT when a
result's title or package id carries `14338` (the order of August 21, 2025, named on the
catalogue card). A MISS is exit 2 and stops the run: the query syntax, the collection or the
key is wrong, and the gate is never loosened to pass. It passed on 2026-09-30.

**Catalogue presets.** `--preset foreign-gifts` runs
`collection:FR "Gifts to Federal Employees From Foreign Government Sources"`, the State
Department Protocol Office's annual list (catalogue OFFL-06). `--preset plum-book [--edition
2024]` stages the Plum Book package `GPO-PLUMBOOK-<edition>` with its granules (OFFL-08): the
Plum Book is collection `GPO`, not `PLUMBOOK`, and a search there returns granules, so the preset
reads the edition's package. The Federal Register (LEGIS-03) is reached with any
`--search 'collection:FR ...'`. **GovInfo's GAO collection ends in 2008:** `collection:GAOREPORTS`
sorted newest first returns 2008-09-18, so current GAO reports (LEGAL-13) are at gao.gov only.

## Schema (what we take)

| GovInfo field | Lands in |
|---|---|
| `packageId`, `granuleId` | `documents_candidates.csv` columns `package_id`, `granule_id`; the `src=` of the provenance tag |
| `title` | `name`, and the note delimited via `wrap_external` (untrusted data) |
| `collectionCode` | `doc_type` through `COLLECTION_DOC_TYPE` (FR and CFR to `regulatory`, CPD to `executive_order`, BILLS, CRPT, CHRG and CREC to `congressional_record`, USCOURTS to `court_opinion`, the rest to `official_record`); an unknown code lands as `official_record` and is visible in the `collection` column |
| `dateIssued` | `date` |
| `download.pdfLink` (else `detailsLink`, else the app details URL) | `sourceUrl` |
| a fetched rendition's sha256 | `contentHash`, and a listing row (`listing_<date>.csv`, method M2) |
| `governmentAuthor` | `government_author` (staged column, not a canon field) |

`outlet` is the custodian, `tier` is `A`, `type` is `Document`, and `id` is blank: minted at
apply, never here. Nothing in this driver writes a node or an edge; an executive order or a
notice that names a canon entity earns its edge in the kickoff that reads it.

## Coverage

Federal publications from the 1990s forward for most collections, with the Federal Register
from 1994 and older material added as GPO digitizes it; updated daily. We pull per job: a
search, one package, or a date window of one or two collections. No bulk mirror.

## Join keys

| Peer | Our key | Their key | Class |
|---|---|---|---|
| canon `documents_v2.csv` | `sourceUrl` (the rendition or details URL) and `contentHash` | `packageId` / `granuleId`, the rendition's bytes | deterministic (a held rendition is the artifact; the hash is its identity) |
| Federal Register API | FR document number | granule id of the FR package (the FR document-number form; Executive Order 14338 is granule `2025-16396` of `FR-2025-08-26`) | the form is confirmed (probe 2026-09-30); equality with the FR API's number is UNVERIFIED until one lookup compares them |
| canon nodes (an order or notice naming an entity) | none direct | free text of the title and body | model-adjudicated in the kickoff, never here |
| Congress.gov / bills | `packageId` of a BILLS package | `/related/{accessId}` | deterministic, on demand |

GovInfo carries no LEI, CIK, EIN or UEI in the fields we take, so a package never resolves an
entity on its own; it is the record that a kickoff cites for an edge whose endpoints already
have identity.

## Quality caveats

- The search grammar (`collection:FR` beside a quoted phrase) held at the 2026-09-30 probe; the
  other collection codes are prior knowledge until a query uses them, and a query that returns
  zero is a hypothesis about the syntax before it is a fact about the record.
- Search results carry a granule per hit, so one Federal Register issue appears once per
  matching document; the parser dedups on (package, granule).
- `count` is the custodian's total; `results.csv` holds only the pages fetched, and a run at
  `--max-pages` is marked TRUNCATED in the digest and the search log.
- A rendition can be large (a full Federal Register issue PDF runs to tens of megabytes); fetch
  the granule's rendition, not the package's, when one document is wanted.
- The MCP server and the REST API share the key's rate limit.

## Legal / licensing

U.S. government works, public domain. GPO's API terms ask for a key per user and a reasonable
rate; the User-Agent names Latent Trace. No ToS constraint on quoting or holding renditions.
