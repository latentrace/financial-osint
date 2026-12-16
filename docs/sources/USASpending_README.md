# wt_usa — USASpending DoW/DoD enrichment (operator guide, rev. 2026-06-05)

> **Layout note:** code lives in `wt/sources/<src>/`; canonical CSVs in `data/` (resolved via `wt.paths`, cwd-independent); run-time extracts/diffs/checkpoints write to `work/` — delete-after-dry-run rules now apply to `work/<file>`. Drivers run `python -m wt.sources.<src>.<driver>` from repo root. Unrewritten path mentions below predate the restructure.

Resolve the graph's contractor orgs to USASpending recipients, fill UEIs, quantify
DoW/DoD obligations, and (when the gate is opened) hydrate canonical: UEI field-fills,
subsidiary nodes, recipient→agency edges. Read the **GOTCHAS** before touching anything.

> Counts are intentionally absent from this file. Re-derive state with `state.py`; the
> canonical CSVs move between sessions (other ingestions write too). This is a how-to,
> not a baseline.

---

## 0. The two-phase shape of this work
1. **Retrieval (no canonical writes):** `run_usa.py` → `usaspending_extract.csv` +
   `usa_nodes_diff.csv`. Safe, resumable, idempotent.
2. **Apply (canonical, gated):** only after the operator opens the gate. Each batch is a
   dedicated `apply_run_*` script with its own `.bak`, its own provenance Document, and
   pre/post invariant asserts. **Never** re-run an apply script (see GOTCHAS).

---

## 1. Files
- `usa_client.py` — v2 client. `recipients_by_name` uses **`/api/v2/recipient/`** (the
  recipient-profile search), NOT the autocomplete endpoint. `dod_awards` paginates
  `spending_by_award` across both `AGENCY_NAMES`.
- `usa_resolver.py` — recipient gate (UEI authoritative; else name parent/sub trap). **Tested. Do not edit logic.**
- `usa_parse.py` — award normalize + aggregate. **Tested. Do not edit logic.**
- `apply_usa.py` — append-only field-fill: UEI→`registrationNumber` (**union**, conflict-aware) + `[USASPENDING]` note. **Tested. Do not edit logic.**
- `run_usa.py` — resumable driver.
- `usa_geo.py` / `run_geo.py` — obligations by state, county, congressional district or country from `spending_by_geography`. Retrieval only.
- `apply_run_usa.py` — UEI-fill batch for the matched rows. The adjudicated-ambiguous and web-verified batches were one-off drivers, kept in the maintainers' records. Each batch mints a Document, backs up, asserts invariants.
- The recipient→DoW-agency `CONTRACTED_WITH` edges were built by a one-off driver, kept in the maintainers' records.
- `test_*.py` — 15 USA tests (68 repo-wide). `test_apply_usa.py` reads a **frozen fixture** (`test_fixture_usa_nodes.csv`), not live `nodes_v2.csv`.

---

> **Cohort flags:** `run_usa` takes `--ids` (a comma list or `@file`, optionally a CSV with a `usa_query` column) to run a worklist cohort regardless of classification, reading the UEI canon holds in `uniqueEntityId` as well as the `UEI:` token; `--out` scopes the extract, its done-set and the nodes diff beside it (the default `work/usaspending_extract.csv` untouched); cohort mode writes the DoD-only total BESIDE an all-agency total through the additive `usa_client.awards(name, agencies=None, codes, max_pages)` (the `dod_awards` body with the agency filter optional and the award-type codes a parameter; `GRANT_CODES` 02/03/04/05 proven live 2026-09-08), `--max-pages` caps every query (a capped total is a top-N FLOOR and the `capped` column says which), `--grants-for` names the ids that also get a grants total, and an `ambiguous` recipient still gets name-text totals flagged as an identity HOLD.

## 2. Run order (retrieval)
```bash
pip install pandas requests pytest          # put nodes_v2.csv in this folder
python -m pytest -q                         # USA subset = 15; whole repo green
python -m wt.sources.usa.run_usa --validate                # prints the 2 POSTs to run by hand; makes NO request, exits 2
python -m wt.sources.usa.run_usa --dry-run --limit 10      # offline wiring; THEN delete its checkpoint artifacts
python -m wt.sources.usa.run_usa --limit 10                # live pilot — eyeball $ and status mix
python -m wt.sources.usa.run_usa                           # full, resumable
```
After `--dry-run`, **delete `usaspending_extract.csv` + `usa_nodes_diff.csv`** before the
live run — the dry-run writes 10 no_match rows into the live checkpoint and the real run
will skip those orgs otherwise.

## 2b. Geography: where the money lands
```bash
python3 -m wt.sources.usa.run_geo --fy 2024 --layer state --plan          # print the request, make none
python3 -m wt.sources.usa.run_geo --fy 2024 --probe                       # the live gate (first run owed)
python3 -m wt.sources.usa.run_geo --fy 2024 --layer county --state VA,MD  # counties of two states
python3 -m wt.sources.usa.run_geo --fy 2024 --layer district --kind grants
python3 -m wt.sources.usa.run_geo --fy 2024 --recipient "Example Contractor Inc" --agency "Department of Defense"
```
`UsaClient.geography(...)` posts `/api/v2/search/spending_by_geography/` once (the endpoint does not page, so
there is no page cap and no floor to flag) and returns a `GeoSet`: rows, the scope, layer and spending level
the API echoed, the API's own `messages`, and the request body. `run_geo` writes the table to
`work/usa_geo/<layer>_<scope>_fy<year>_<kind>[_<states>].csv` and a `.json` sidecar with the request, the
messages, the fetch date and the row count, so a figure traces to the call that made it.

- **What the numbers are.** Obligations, which go negative after de-obligations; the table keeps the sign.
  `--spending-level` is passed through only when given, and the sidecar records the level the API echoed
  (the contract's default is `transactions`; `awards` also returns `total_outlays`). Read both before
  comparing a total with one from another tool.
- **Domestic only below the country layer.** The state, county and district layers count domestic place of
  performance (the contract's `place_of_performance_scope` defaults to domestic); use `--layer country` for
  foreign work. `--scope recipient_location` counts where the recipient sits, which is not where the work
  happens; do not mix the two in one claim.
- **A county or district total is a place-of-performance fact, not a recipient fact.** Some awards list only a
  state or none, and a very large award can land on a default location. Check an outlier against the
  `spending_by_award` rows for that place before a sentence uses it.
- **The Department of Defense posts with a 90-day delay.** That is Coffermap's stated limit (GOVM-19) and was
  not confirmed on USAspending's own pages; confirm there before citing a recent-period aggregate.
- **Shape codes by layer** (state codes, county FIPS, district labels) were not observed live. Read them off the
  first table and fix any join to canon in `lt-entity-resolution`, never by guessing a format.
- **Live gate owed.** `--probe` runs the unfiltered state / place-of-performance / contract table and checks it
  against the floors in `usa_geo` (50 or more shapes, VA, DC, TX and CA present, a positive total over
  $300B, VA over $20B). The floors are PRIOR KNOWLEDGE, loose on purpose: a miss means a wrong call or
  endpoint, not a quiet year, and the gate is never loosened to pass.

**One award, and its OCDS and FtM names (2026-12-15).** `UsaClient().award_detail("CONT_AWD_...")` reads one award's
full record by its generated id, keyless: competition code, count of offers, NAICS, PSC, agencies, dates and both
amounts. `usa_ocds.map_award(record)` names its fields in OCDS 1.1.5 and FollowTheMoney, and `usa_ocds.single_bid`
answers one question from them. The table and its limits are in `docs/Procurement_Crosswalk.md`.
- Pass the generated id, not the PIID, which can repeat under different parent awards. The id is the last part of the
  award page's address.
- An order carries its parent contract's competition fields, and a record can print 999 offers. Neither is a count of
  bids on that order.
- Run live on 2026-12-15 on a local machine through the client with TLS verification on, for one award. The
  certificate failure in the gotchas did not occur that day.

---

## 3. GOTCHAS

**API**
- **Autocomplete returns `uei: null`.** `/api/v2/autocomplete/recipient/` is useless for
  the UEI gate. Use `/api/v2/recipient/` (keyword search) — it carries the real UEI.
  Already wired; re-confirm with a live recipient search (`--validate` only prints the call).
- **"Department of War" is not yet a USASpending toptier.** Only `Department of Defense`
  (code 097) exists in reference data. Querying both names is forward-compatible; DoW
  returns 0 rows gracefully. Re-check `references/toptier_agencies/` each session.
- **Graph UEIs ≠ USASpending UEIs.** Graph-held UEIs are often the corporate parent
  (a parent's UEI); USASpending registers awards under per-sub UEIs. A
  held-UEI org legitimately resolves `no_match` — that's the gate working, do not loosen.
- **On some networks `api.usaspending.gov` fails TLS verification** (a self-signed certificate in the chain). Never
  turn verification off; run from another network. The recipient overview total is windowed, not all-time, and the
  per-year series needs the POST `spending_by_award`.

**"Ambiguous" = one company, not two**
- USASpending fragments a company into a parent (`recipient_level=P`) rollup UEI + many
  child (`C`) per-location UEIs sharing the legal name. The dedup-by-UEI gate sees N
  candidates and flags ambiguous. Resolution: pick the **P** UEI for identity.
- **But the award dollars often sit on a child `C` UEI, not the P you stamp.** Decide your
  grain up front: P-for-identity vs C-for-award-bearing.
- Two traps the name gate won't catch for you: **namesake collisions** (the graph entity
  isn't in USASpending at all — e.g. a brand-new carve-out; leave unresolved, don't stamp
  a predecessor's UEI) and **holding-vs-operating** (holding UEI = $0, DoD $ on
  differently-named subs that fail the name gate — model the subs).

**Aggregating DoW/DoD $ (do NOT paginate mega-primes: one name search ≈ 675k contracts)**
- Total: `/api/v2/search/spending_by_category/recipient/` — exact per-UEI obligation sums,
  one call/page. Sum over the **full recipient_search family**, NOT a strict name-token
  filter (a strict filter dropped a prime's *Systems* subsidiary and undercounted
  it by orders of magnitude). Scrub obvious fuzzy noise (unrelated names
  the search drags in) before trusting the sum.
- Count: `/api/v2/search/spending_by_award_count/` (exact, one call).
- Top award: `spending_by_award` sort `Award Amount` desc, limit 1.
- FY range: `spending_by_award` sort `Start Date` asc/desc, limit 1 each.
- **Add a sanity floor:** a top-5 prime showing single-digit millions is wrong. Don't rely
  on eyeballing.

**Apply mechanics**
- `apply_usa` **unions** UEI into `registrationNumber` (preserves CIK/CAGE). The invariant
  guard must assert **"no prior `;`-token dropped"**, NOT `before==after` (the FARA/GLEIF
  fill-empty guard is wrong here and will false-fire on any org holding a CIK).
- **Never re-run an apply script.** Step-1 backup would clobber the good `.bak` with the
  already-hydrated state, and the union would double-annotate (`already_present` second
  line). They are one-shot. To redo, restore from `.bak` first.
- **Hydrating a node breaks any test that reads it from live `nodes_v2.csv`.** Apply-tests
  must use frozen fixtures (mirror `test_apply_gleif.py` / `test_fixture_usa_nodes.csv`).

**Graph-mutation hygiene (when wiring nodes/edges)**
- Next O-ID vs canonical; next E-ID vs **core ∪ leaf** (`edges_v2.csv` + `edges_v2_leaf.csv`).
- "Dangling edge" false alarms: edges legitimately point at `D###` deal nodes in
  `deals_v2.csv` and `P###`/`S###` — union the ID spaces before flagging.
- Canonical vocab: subsidiary→parent = **`SUBSIDIARY_OF`**
  (orig `PARENT_OF`, role `subsidiary`); contractor→agency = **`CONTRACTED_WITH`**
  (orig `CONTRACTS`, role `contracted_party`). Program-specific awards use a
  separate `AWARDED_TO` — don't conflate with the aggregate
  `CONTRACTED_WITH`.

---

## 4. Apply pattern (every canonical batch)
1. Load nodes/edges/docs. **Pre-checks:** ID-collision (vs canonical / core∪leaf),
   UEI conflict on target, cross-node UEI collision, dedup token-set scan for ADD nodes.
2. `shutil.copy` each target file → `*.pre_<batch>.bak`.
3. Mint one Document (next `S###`); reference it as `src=`/`source_ids=` on every row.
4. Apply via the tested `apply_usa.apply_diff` (fills) or build ADD rows directly.
5. **Invariants:** row-count delta exact; changed-set == expected; union guard
   (no token dropped); no self-loop; no duplicate `(src,tgt,rel)` triple; originals
   byte-identical for pure-ADD.
6. Write canonical in place (`encoding="utf-8"`).
7. CHANGELOG entry. Run the suite.

---

## Join keys

Our key /
their key / match class, deterministic IDs first. Everything below deterministic
routes through **lt-entity-resolution** — nothing auto-merges on name.

| Peer / surface | Ours | Theirs | Match class |
|---|---|---|---|
| UEI identity | UEI token unioned into `registrationNumber` (apply_usa `_add_uei`, append-only, preserves existing CIK/CAGE tokens; the first-class `uniqueEntityId` column exists but this apply does not write it) | UEI, at `recipient_level` P (parent rollup) or C (child per-location) | deterministic — but the graph-held UEI is often the corporate parent, so a held-UEI org can legitimately `no_match` an award row |
| Legacy identifiers | `registrationNumber` tokens (`dunsCode`/`cageCode` columns exist, unused by this apply) | DUNS / CAGE | deterministic where held |
| Geography (state, county, district) | none in canon yet | `shape_code` and `display_name` from `spending_by_geography` | curated map; format by layer unobserved, read it from the first live table |
| Awarding agency | the agency's canon node | toptier agency code 097 | curated map |
| Parent/child recovery | pick the P-UEI for identity (award dollars often sit on C) | recipient hierarchy | human-adjudicated (holding-vs-operating and namesake traps) |
