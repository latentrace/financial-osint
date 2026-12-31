# Source: county and parish parcel layers on ArcGIS REST: operator guide

> Code: `wt/sources/esri/`. Catalogue row: `ASSET-12` (this client); `NET-51` (the ezesri service
> directory, a discovery step); `ASSET-09` (county and parish land records, the recorder's side, still
> manual). Tests: `tests/test_esri.py` over a synthetic fixture under `tests/fixtures/esri/`. Built
> 2026-10-29 after ezesri
> (github.com/stiles/ezesri at `07b7276`, read as data, not run or installed).

## What it is

Many counties and parishes publish their parcel map as an ArcGIS REST layer, and the layer usually
carries the assessor's owner of record, the parcel number and the site address. That answers a question
the desks keep asking (which parcels in this county does a named LLC or trust hold) without a records
request, at the custodian's own service (Tier A). The owner of record is the assessor's mailing record,
not the deed: a sale, a trust or a nominee shows as the assessor holds it, and the recorder's index
(ASSET-09) is the source for the deed itself.

## Access

Keyless HTTPS, one service per county or parish, each its own host. The driver reaches only hosts a
person pinned in `wt/sources/esri/layers.json`, after the CKAN driver's pinning. The workflow:

    python3 -m wt.sources.esri.run_esri --inspect <layer URL>          # metadata only -> work/esri/inspect/<slug>/
    # review entry.draft.json: id, custodian, owner_fields, parcel_field, situs_fields;
    # build its probe from a record you hold (a parcel the county itself owns works);
    # add it to layers.json under its id
    python3 -m wt.sources.esri.run_esri --layer <id> --probe           # the known-answer probe; a miss is a STOP
    python3 -m wt.sources.esri.run_esri --layer <id> --owners names.csv   # columns label,name
    python3 -m wt.sources.esri.run_esri --layer <id> --query --where "PARCEL_ID = '...'"
    python3 -m wt.sources.esri.run_esri --resolve-demo                 # the synthetic fixture, no egress

On Windows: `py -3.13` in place of `python3`. Any mode takes `--fetch-only` (keep the raw answers under the
run's `raw/` with a sha256 manifest) and `--from-raw <dir>` (replay them with no egress), so a run made
where the county's host is reachable can be checked anywhere.

**Finding a layer.** The county's own GIS or property-appraiser site names its REST service; NET-51's
directory lists 983 parcel services and misses many counties, so the county's site is usually the route. Most layer pages show the REST URL under "Service URL" or "View in: ArcGIS REST Services".

**Registry entry** (`layers.json`, under `"layers"`): `custodian`, `url` (an https layer URL ending in
`/FeatureServer/<n>` or `/MapServer/<n>`), `catalogue` (`ASSET-12`), `owner_fields`, `parcel_field`,
`situs_fields`, `probe` (`where`, `field`, `contains`), `read` (the date inspected). An entry without all
three probe parts is refused.

## Schema (what we take)

| From the layer | Lands in |
|---|---|
| the object-id field | `object_id`, `_object_id` |
| the entry's `parcel_field` | `parcel` |
| the entry's `owner_fields` | `owners` (joined with `; `); the screen's classes |
| the entry's `situs_fields` | `situs` |
| every field | `records.csv`, with dates as ISO and coded values as their labels |
| derived | `record_url`: the custodian's own view of the record (`query?objectIds=<id>&outFields=*&f=html`) |
| layer metadata | `editingInfo.lastEditDate` as the custodian's own last-edit date (in the inspect draft) |

`hits.csv` holds one row per kept hit and one row per name with `none` or `held`. Nothing writes a node
or an edge: an owner enters canon through a kickoff that cites the custodian's record URL.

## Coverage

Only the counties a person has pinned, and only what each layer publishes: some counties omit owner names,
withhold them for protected persons, or publish them in a separate table. A layer's last-edit date says
how current its owner roll is; it is not the date of any sale. A table with no last-edit
date dates a hit by the day it was read.

## Join keys

| Peer | Our key | Their key | Class |
|---|---|---|---|
| canon Organization and Person nodes (the owner) | `name` and `alias` core tokens | the owner fields | fuzzy: `exact`, `joined` (the same letters with other word breaks) and `tokens` are leads for `wt.graph.near_miss` and the ER procedure, never a merge |
| state business registries (CORP-04, CORP-05) | the owner's name and the county's state | the entity's filing | the resolution path for an LLC or a trust owner |
| the recorder's index (ASSET-09) | parcel number, owner, situs | the recorded instrument | the deed and its date, which the assessor's roll does not carry |

## Quality caveats

- **The screen asks the server for every core token of two or more letters, in one owner field, then
  keeps only `exact` (a shared normalized name), `joined` (the same letters with other word breaks) and
  `tokens` (the name's tokens all inside the owner's).** The server compares each token as it is written, so a
  search for FERN VALE returns FERNVALE and a search for FERNVALE does not return FERN VALE.
  A server hit that only contains a token as a substring ("JUNIPERS" for "JUNIPER") is dropped and counted.
  A one-token name is held, as in the FAA owner screen: a surname against a county roll is the namesake
  trap.
- **A query reconciles.** The layer's count must equal its id list, and every id must come back as a
  record; anything short is a COUNT-STOP, never a smaller result. A layer that caps its id list is a STOP:
  narrow the WHERE clause.
- **No quote from a name reaches the county's SQL.** Tokens are letters and digits only (non-Latin names
  are folded first), and field names are checked as plain identifiers.
- Owner text is layer data: it goes to the CSVs and never into `RUN_DIGEST.md`.
- The fixture is synthetic. ASSET-12 moved to `tested-client` on 2026-10-29, when a pinned layer's probe hit on
  live bytes.
- **`--inspect` drafts street fields only.** Its draft proposes the site-address field and never a municipality
  or city field, so a person adds that by hand. A mailing-city field is not the site's
  city.

## Legal / licensing

Public records published by each county; each layer's own terms apply, and some portals state them on the
service page. Read them at `--inspect` time and note them in the entry's `custodian` line when they limit
reuse.
