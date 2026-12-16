# FARA foreign-agent layer — operator guide

> **Layout note:** code lives in `wt/sources/<src>/`; canonical CSVs in `data/` (resolved via `wt.paths`, cwd-independent); run-time extracts/diffs/checkpoints write to `work/` — delete-after-dry-run rules now apply to `work/<file>`. Drivers run `python -m wt.sources.<src>.<driver>` from repo root. Unrewritten path mentions below predate the restructure.

Updated after the 2026-06-05 session. This is the entry point for anyone re-running or
extending the FARA work. **Do not trust any count or "current state" written here** —
re-derive with `python state.py`. This file is procedure + gotchas + the decisions we
locked in, not a baseline.

---

## What this does
Two distinct phases — keep them separate:

1. **Retrieval (read-only, scripted).** `run_fara.py` discovers the FARA agent/registrant
   set *from the graph* (not a frozen list), matches each to a live FARA registrant,
   pulls that registrant's foreign principals + short-form lobbyists, and writes three
   **audit CSVs**. It mints **nothing** to canonical.
2. **Adjudication → mutation (gated, in-chat).** The foreign-principal→node mapping
   (the sovereign-fund-vs-embassy trap), edge polarity/tier, and re-targeting the pre-existing
   mis-pointed edges are decided in chat, then applied through small append-only driver
   scripts. The apply drivers are the templates to reuse.

## Files
- `fara_parse.py` — pure parse + runtime target discovery (network-free, unit-tested). **Logic frozen, drive don't edit** — *except* the discovery anchor set, which was widened on purpose (see Gotcha #4).
- `fara_resolver.py` — pure registrant/person name gate (LP/LLC/role/numeral trap; ALL-CAPS form-token normalization). **Frozen, tested.** Conservative by design → false negatives are expected, not bugs (Gotcha #5).
- `fara_client.py` — FARA eFile JSON I/O. Endpoint paths are **constants to confirm at `--validate`**; if they moved, change them *here and nowhere else*. 5 req/10s limiter, 429 backoff, flaky-404 retry.
- `run_fara.py` — retrieval driver → `fara_nodes_diff.csv`, `fara_extract.csv`, `fara_person_edges.csv`. **Mints no edges.**
- `apply_fara.py` — append-only registrant field-fill (address + FARA#). **No edges.** Functions only — driven by `apply_run_fara.py`.
- Edge builds, re-targets and operator-override fills were one-off drivers. They stay in the maintainers' records.
- Tests: `test_fara_core.py` (19) + `test_apply_fara.py` (5). Full `pytest -q` collects **more** (GLEIF + EDGAR tests share this folder) — that's expected, not a failure.

## Run order
```bash
pip install pandas requests pytest
python -m pytest -q tests/test_fara_core.py tests/test_apply_fara.py   # the 24 FARA tests
python -m wt.sources.fara.run_fara --validate     # prints the endpoints to GET by hand; makes NO request, exits 2
python -m wt.sources.fara.run_fara --dry-run      # offline: proves discovery + wiring, writes the 3 audit CSVs
python -m wt.sources.fara.run_fara                # live pull (needs efile.fara.gov egress)
python -m wt.sources.fara.run_fara --extra-ids <id>,<id>   # add agents the rules miss
python -m wt.sources.fara.run_fara_fp_cache --regs-from work/<job>/registrants_active.json --fp-cache work/<job>/fp_cache --csv work/<job>/fp_active_all.csv   # whole-set foreign-principal cache (one <reg>.json per registrant, resumable, tries recorded; the other polarity: is OUR name a principal of SOME registrant)
```

---

## GOTCHAS (these bit us — read before running)

1. **Endpoints moved and are mid-transition.** `Registrants` is a whole-dataset pull;
   `ForeignPrincipals` and `ShortFormRegistrants` are **per registration number** —
   `{reg}` is required, the bare path 404s. Always check the paths `--validate` prints first (it makes no
   request: GET them by hand, or one paged `FaraClient._get`); fix paths in
   `fara_client.py` constants only.

2. **The FP/short-form endpoints flake ~50% under load** — they intermittently return
   HTTP 404 (`{Success:false}`) even when rows exist, alternating 200/404. The client
   retries; **a single 404 is NOT "no foreign principals."** Only a 404 that persists
   across all retries is a genuine empty.

3. **Rate limit 5 req/10s.** FP + short-forms are fetched **only for matched firms**, not
   all targets, to stay under it. Don't fan out FP pulls across unmatched candidates.

4. **The discovery anchors are load-bearing — and we widened them.** `discover_targets`
   finds FARA agents as the source-side of FARA-verb edges into a foreign-principal set.
   That set *was* hardwired to four placeholder nodes. **Re-targeting an edge off a
   placeholder silently removes the firm from discovery.** Fix applied: `fara_parse._fp_targets()` now returns
   `FP_NODES ∪ {nodes with classification==foreign_gov_entity}`, and tolerates fixtures
   with no `classification` column. **Lesson: before re-targeting/deleting any edge into
   a placeholder, grep tooling for the target id.**

5. **The name gate is conservative; false negatives are expected.** It rejects matches on
   legal-name extra tokens — e.g. it would not auto-match a short firm name against the same
   firm's longer legal name. **Do not loosen the
   gate to raise the hit rate.** Resolve these by operator override against the live Active
   list.

6. **FARA foreign principals are NOT all governments.** Principals can include
   a **company** (`classification=corporate_other`) and an **individual**
   (`schema=Person`, *not* Organization). Set schema/classification per
   entity; never blanket-tag every FP `foreign_gov_entity`.

7. **"Embassy of X" ≠ that country's sovereign wealth fund.** A sovereign fund is capital; an
   embassy lobbies, and each is its own node. Don't merge embassy↔SWF by country.

8. **Running the full pytest suite clobbers the staged audit CSVs.** A driver-catch test
   re-runs `run_fara` dry-run, overwriting `fara_nodes_diff.csv` / `fara_extract.csv` /
   `fara_person_edges.csv`. Back them up before `pytest` and restore after (we did
   `cp … _k* ; pytest ; mv -f _k* …` every run).

---

## Enumerating a registrant's filings (settled 2026-09-21)

**The route.** One TLS-verified GET, keyless, no login, no ToS gate, no APEX session id:

```
https://efile.fara.gov/ords/fara/f?p=1381:201:::::P201_REG_NUMBER:<reg>
```

App 1381 page 201 server-renders the registrant's COMPLETE filing history as ordinary
`<a href>` links to `/docs/`. Parse it with `fara_docs.doc_refs_from_text()` -- no new
code, no new dependency. Measured over the 25 registrations canon holds filings for:
**1,620 filings listed against 43 then held**, back to 1999-02-24, all 25 enumerated
including the 8 terminated ones the Active-only API cannot see by construction.

**No bulk artifact turned up.** `fara_client.py:9-10` calls bulk "the right future path",
and two skills used to list "FARA bulk XML" as an available scripted source. None turned
up on 2026-09-21: `efile.fara.gov/` and the app home both return ZERO occurrences of
the word "bulk" and no download/.zip/.csv hrefs. The app's own surfaces are "Browse
Filings" (app 1381) and "Search Filings" (a DIFFERENT app, `f?p=1235:10`), both
interactive. Do not go looking again without new
evidence.

**Never guess a document URL.** All filings match
`/docs/<reg>-<Doc-Type>-<YYYYMMDD>-<seq>.pdf`, but date and sequence are per filing, so a
404 from a constructed URL proves nothing. The index above is the only thing that LISTS
them.

**Seven filing types, not five.** The enumeration returned `Registration-Statement` and
`Exhibit-C` alongside the five `DOC_TYPES` already named; both were added 2026-09-21.
`Registration-Statement` is deliberately NOT in `MONEY_TYPES` -- Form NSD-1 registers the
agent, while the six-month receipts (items 14/15) live only on the supplemental, NSD-2.

**A filing's text layer is not evidence you can read it.** Measured over the 16 most
recent supplementals: 8 native, 7 OCR, 1 with no text layer at all -- and the native/OCR
split is itself unreliable. pypdf
returning characters means characters came back, nothing more; the 2026-09-11 job's
CID-encoded Exhibit-AB still passes a pypdf test because the boilerplate extracts while
the filled-in form values are silently dropped. **Read money off the rendered page.**
No rasterizer is installed here, but each page of these filings is a single embedded
scan, so `page.images` IS the rendered page. JBIG2-compressed scans need the `jbig2dec` binary,
which is not installed here -- that is a new dependency, surface-and-ask, never job-installed.

Three false zeros this caught in 16 documents: `See attachment.` with a blank Total,
a `$.01` nominal entry a comma-group regex skips, and two genuinely empty
tables that are only credible because they were looked at.

---

## Join keys

Our key /
their key / match class, deterministic IDs first. Everything below deterministic
routes through **lt-entity-resolution** — nothing auto-merges on name.

| Peer / surface | Ours | Theirs | Match class |
|---|---|---|---|
| Registrant identity | FARA# token unioned into `registrationNumber` (apply_fara `_add_fara`; a different FARA# is a conflict, never overwritten) | FARA registration number | deterministic ID |
| Foreign principals | the curated FP node-reuse map; new FP nodes `classification=foreign_gov_entity`, ISO-2 `jurisdiction` | FP entity names | human-adjudicated; `REGISTERED_FARA_FOR` edges tier=corroborated |
| Senate LDA (candidate peer) | registrant identity | LDA registrant ID | ER — many firms dual-file; see `docs/sources/SENATE-LDA_README.md` |
| Person → firm | `HELD_POSITION_AT` via the firm's short-form | short-form lobbyist names | conservative name gate (`fara_resolver`; false negatives expected, operator override resolves) |
