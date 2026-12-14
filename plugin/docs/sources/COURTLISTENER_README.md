# CourtListener litigation hydration — operating guide

> **Layout note:** code lives in `wt/sources/<src>/`; canonical CSVs in `data/` (resolved via `wt.paths`, cwd-independent); run-time extracts/diffs/checkpoints write to `work/` — delete-after-dry-run rules now apply to `work/<file>`. Drivers run `python -m wt.sources.<src>.<driver>` from repo root. Unrewritten path mentions below predate the restructure.

Practical guide. This is the litigation layer of the Latent Trace
graph. It resolves litigation targets to CourtListener
dockets, extracts parties + counsel, and mints them into `nodes_v2 / edges_v2 /
edges_v2_leaf / deals_v2`. **Re-derive all state with `state.py` — never trust a count
written in any doc (this one included).**

---

## 0. First moves for a new session
1. `python -m pytest tests/test_court_parse.py tests/test_court_resolver.py tests/test_apply_court.py -q`
   → expect green. If not, stop and report.
2. Run `state.py` for current graph state. Counts in this README / the retro are stale
   by definition.
3. Confirm the CourtListener MCP connector is live (server id rotates per session;
   look for an `mcp__<uuid>__call_endpoint` / `search` tool). The shipped REST client
   (`court_client.py`) only works for the public `/search` endpoint.

---

## 1. The CourtListener MCP connector — how it actually behaves
- **Auth wall:** `/search` is public, but **`/parties` and `/attorneys` require auth**.
  Use the MCP connector (`call_endpoint` with `endpoint_id` = `parties` / `attorneys`,
  filter `{"docket": <id>}`).
- **Rate limits (free tier): ~50/hour AND ~5/minute burst.** Both bite. Batch ≤4 calls,
  then wait. If the harness blocks foreground `sleep`, use a background sleep and continue
  on its completion notification. Don't retry-loop into the 429.
- **Cross-docket nesting bloat:** `parties`/`attorneys` return each entity's
  `party_types` / `parties_represented` across **every docket it appears in**, even with
  `filter_nested_results: true`. A party in 1000+ dockets (a large contractor, an
  agency head) blows the token limit → the result auto-saves to a file. **Parse the saved
  file locally, filtering `pt['docket_id'] == <docket>`.** Don't try to read it inline.
- **Attorney records are references inside `/parties`.** `/parties` nests attorneys as
  `{attorney_id, role}` only — no name/firm. Get name + firm from `/attorneys?docket=`:
  `name`, and **firm = first line of `contact_raw`** (`normalize_attorney` already does
  this). `parties_represented[].party` (a `/parties/<id>/` URL) links attorney→party.
- **Mega-MDLs:** a mega-MDL can have thousands of individual plaintiffs; the `name` party-filter returns
  `[]`. Record the lead docket, do **not** bulk-extract parties.

## 2. The resolver + the bug that's fixed
- `court_resolver.match_docket` scores on **distinctive proper-noun token overlap**;
  auto-matches only on a unique best, else surfaces candidate docket ids. It **false-
  positives on a single common token** (a surname can match an unrelated case). **Always verify a `matched` docket against its party list
  before extracting.** Don't force a match.
- **FIXED in `court_parse.py`:** `nk_get` used to grab the first dict key containing any
  substring, so `("docketid","id")` matched `assigned_to_id` first → `docket_id=""` for
  real results and garbage (judge/atty ids) otherwise. Now matches **sub-priority order,
  exact key first**. Side effect: `court` returns the `court_id` code (e.g. `deb`), not
  the long name — consistent with the test fixture.
- Real RECAP `docket_id`s are 8-digit. A 4-digit "match" is the bug re-appearing.
- `/search` 500s/400s on queries containing `/` (e.g. "9/11", "X / Y"). The hardened
  `run_court.py` driver catches per-target errors (status `search_error`) instead of
  aborting; it also writes UTF-8 (a cp1252 em-dash byte broke a default pandas read).

## 3. End-to-end data flow
```
run_court.py --validate     # gate: confirm /search live + /parties shape
run_court.py --dry-run      # offline wiring (0 matched)
                            # WARNING: --dry-run REWRITES the 3 extract CSVs with empties.
                            #          Never run it after hand-building extracts.
[connector] search -> resolve docket -> /parties -> /attorneys
_assemble_court_extracts.py # -> court_nodes_diff / court_parties_extract / court_counsel_extract
build_court_mint.py         # stage node/edge diffs (counsel layer)
apply_court_mint.py         # backup + append-only apply + [COURTLISTENER] note addendum
wire_court_cases.py         # party<->case edges
add_agency_heads.py         # official-capacity defendant persons
merge_deal_event.py         # Deal/Event dedup
fix_party_schema.py         # Person->Org reschema
mint_amici.py               # amicus counsel
```
Every apply backs up to `*.pre_<step>.bak` and writes a `CHANGELOG_v1_to_v2.md` entry.

## 4. Graph-mutation conventions (what the skills enforce)
- **ID pointer spaces:** `P`=Person, `O`=Organization/Security, `D`=Deal (deals_v2),
  `S`=Security?, `E`=edge. Compute next-free id against the **union of canonical + your
  diff**; for edges against **core ∪ leaf** (`edges_v2` + `edges_v2_leaf`).
  **Schema is encoded by the id space — decide schema BEFORE allocating an id.**
- **Relationships used here:**
  - `REPRESENTED_BY` (this project's own term): party → attorney(Person).
  - `HELD_POSITION_AT` (existing): attorney → firm(Org). Also Person→employer generally.
  - `PLAINTIFF` / `DEFENDANT` (existing): party ↔ **Event** node (litigation modeled as
    an Event). Direction is inconsistent in canonical; we standardize party→Event.
  - `PARTICIPATED_IN` (existing): party → **Deal** node (litigation modeled as a
    `legal_disposition` deal). Use for D-id cases.
  - `NAMED_IN` (existing): amici/movants/interested → case.
  - `NODE_REDIRECT_OF` (existing): victim → survivor, for merges.
- **Litigation is modeled two ways** (standing inconsistency): some matters are **Event**
  nodes (O-id, nodes_v2), some are **`legal_disposition` Deals** (D-id, deals_v2). A few
  had both → merged. Expect joins on "the case" to need both id-spaces.
- **Redirect/merge convention (don't hand-merge):** survivor = highest edge-degree (tie
  → lowest id). Victim gets `status=redirect`, `canonical_node_id=<survivor>`, a
  `[MERGED …]` note; add a `NODE_REDIRECT_OF` edge; **rewire all victim edges → survivor**
  (core+leaf; drop self-loops / dup pairs); fold alias+notes. The victim ROW stays as a
  tombstone (46+ existing redirects do this) — do **not** delete it.
- **Schema/security trap:** never merge across schema. A public company (Organization)
  and its **stock (Security)** are distinct. Fix schema
  first via graph-mutation, then resolve.
- **Provenance + tier:** every new node/edge carries a `[COURTLISTENER YYYY-MM-DD: …;
  docket_id=…]` note; edges set `source_ids=CL:<docket>`. Court records = `ground_truth`
  for "appeared as party/counsel". **Downgrade inferred edges** (e.g. `HELD_POSITION_AT`
  derived from a `contact_raw` line, or firm-inferred `REPRESENTED_BY`) to `corroborated`.

## 5. Entity-resolution gotchas specific to this data (hard-won)
- **Decide schema from a POSITIVE signal, never a keyword miss.** A keyword `is_org()`
  regex defaulted orgs/states/collectives to Person (trade groups, unions, states,
  amicus collectives). They had to be re-homed
  P→O. Default-to-Person is backwards: make an entity *earn* Person (personal-name shape).
- **Token-set dup scan misses acronyms.** `{usa}` never collided with `{united,states,
  america}` → `USA` was minted as a fresh Person duplicate of the government's node. Expand acronyms
  (USA, IRS, SEC, DOJ, AG) before deciding "net-new".
- **Token-set dup scan also FALSE-collides on stopwords/common tokens.** A parent's name collapses to
  a namesake child's via the `jr` stopword, and an official's name hits a *campaign committee*. Route hits to
  review; never auto-merge.
- **Agency heads: use a CURATED name→node map, never surname-match.** Surname matching
  false-hits unrelated people who share a surname. Many cabinet officials already exist under a
  cleaner name variant.
- **Run the dup scan INTRA-DIFF, not only vs canonical.** Firm-name variants (`&` vs
  `and`, "He**i**sler"/"Hen**s**ler" typo, AG-office variants) split into multiple nodes
  and had to be re-merged post-apply. Consolidate firm keys: strip `& and et al llp llc
  pllc pc pa`, plus explicit aliases for known same-firm variants.
- **Firm-is-party:** advocacy orgs litigate via their own staff. Their counsel's `HELD_POSITION_AT` should
  point to the **existing party-org node**, not a new firm node.

## 8. File map
- Clients/parse/resolve (don't change logic): `court_client.py`, `court_parse.py`
  (normalizer FIXED), `court_resolver.py`, `run_court.py` (driver, hardened), `apply_court.py`.
- Extract builders: `_assemble_court_extracts.py` → `court_{nodes_diff, parties_extract,
  counsel_extract}.csv`.
- Mint/mutate (one-offs, kept for provenance): `build_court_mint.py`, `apply_court_mint.py`,
  `wire_court_cases.py`, `add_agency_heads.py`, `merge_deal_event.py`, `fix_party_schema.py`,
  `mint_amici.py`. Their diffs: `court_mint_*`, `court_wire_*`, `court_agency_head_*`,
  `court_amici_*`, `court_mint_reconcile.csv`.
- Tests: `test_court_parse.py`, `test_court_resolver.py`, `test_apply_court.py` (13).
- Provenance log: `CHANGELOG_v1_to_v2.md`. Backups: `*.pre_<step>.bak`.

## 9. Verification gate (run fresh, paste output)
After any mutation: node & edge ids unique; **your** new-edge endpoints all resolve; 0 duplicate pairs introduced; for merges, **residual live refs to collapsed
ids = 0** (only `NODE_REDIRECT_OF` + tombstone rows may remain); schema conformance
per-entity; 13/13 court tests pass. Then `state.py`.

---

## Join keys

Our key /
their key / match class, deterministic IDs first. Everything below deterministic
routes through **lt-entity-resolution** — nothing auto-merges on name.

| Peer / surface | Ours | Theirs | Match class |
|---|---|---|---|
| Docket identity | edges carry `source_ids=CL:<docket>` and every minted node/edge a `[COURTLISTENER … docket_id=…]` provenance note (documents_v2 has no docket column) | `docket_id` — 8-digit RECAP (a 4-digit "match" is the known parse bug) | deterministic per docket |
| Parties / counsel | minted P/O nodes | party ids; `attorney_id` + `parties_represented[].party` | deterministic per CL record; identity vs existing canon is ER, never auto-merge |
| Attorney → firm | `HELD_POSITION_AT` edges | firm = first line of `contact_raw` | name-grade; human-verified |
| Canon resolve (the gate) | `court_resolver.match_docket` distinctive-token scoring | docket/party names | fuzzy (false-positives on single common tokens); human-verified against the party list |
| MDL anchors | — | MDL docket numbers | deterministic |
