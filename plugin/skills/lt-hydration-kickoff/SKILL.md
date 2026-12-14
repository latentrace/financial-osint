---
name: lt-hydration-kickoff
description: "Use before any hydration/ingestion run — a new source or a new pass over an already-hydrated source — BEFORE the first live fetch and before any canonical write. Produces the kickoff doc that gates the run. Triggered by: 'hydrate', 'ingest', 'new source', 'run the GLEIF/FEC/FARA/etc. batch', or any plan that ends in run_*.py / apply_*.py touching the canonical CSVs."
---

# Latent Trace hydration kickoff

The kickoff is the gate between "let's hydrate X" and the first canonical write. It exists
because the expensive failures (an 893-edge deletion, a clobbered checkpoint, a mid-run
encoding crash) were all knowable before the run. The kickoff puts that knowledge in one
reviewable doc while changing course is still cheap.

The worked examples use the fictional Harbor Street case (`demo/CASE.md`).

This skill owns the kickoff only. Write mechanics belong to lt-graph-mutation, merges
to lt-entity-resolution, web calls to lt-research-triage, and source-specific
hazards to the `docs/sources/` README and `docs/retros/`.

## When

- A new source hydration: always.
- A new pass over a hydrated source (re-run, scope extension, backfill): always.
- Not for single surgical fixes, dedup passes (entity-resolution owns those), or research
  enrichment that writes no canonical rows.

## Pre-reads, in order, before drafting

0. The source's row in `docs/sources/Data_Catalogue.md` (rendered from `data_catalogue.csv`): its
   ID, status, tier, access and next step. The kickoff cites the ID; a source with no row gets one
   in the same commit as its README (edit the CSV, run `tools/data_catalogue.py`), and the
   close-out updates the row's status and evidence so the catalogue stays the register the other
   skills choose from. A row marked `closed` ends the plan here.
1. The source README in `docs/sources/`, which must carry a **Join keys** section: what the
   source joins against, on which keys, deterministic IDs first. A source whose join surface is unstated does not onboard,
   because a node without IDs cannot connect automatically later; the kickoff names the join
   keys before the first fetch.
2. The source's latest retro in `docs/retros/`, where the hazards live.
3. `lt-graph-mutation`, the write mechanics the run will be gated by.
4. For a brand-new source with no README, draft the README skeleton first, on the shape of the READMEs
   beside it, Join keys included. A kickoff does not
   replace an operator guide.

## The kickoff doc

Location: `docs/kickoffs/Kickoff_<source>_<YYYY-MM-DD>.md`. The investigator signs off on the doc before
the live run, and nothing applies to canonical until it is signed. Required sections:

1. **Goal.** The investigative goal and the mechanical task, stated separately. The run's
   Expected, Actual and Delta capture grades against both, and stating them up front makes
   drift visible.
2. **Dataset identity.** Endpoint, URL or bulk file; as-of or snapshot date; query scope
   (which entities, which filters); expected row count, to an order of magnitude.
3. **Checksum and schema gate.** After fetch and before extraction, record the sha256 of the
   fetched dataset, check the observed columns and types against the expected ones, and record
   both in the doc. A mismatch stops the run for re-planning; the run never adapts silently.
4. **Hazards, copied in.** Paste the relevant gotchas from the README and retro into the
   kickoff verbatim. The copy is deliberate: a hazard helps only if it sits in front of the
   operator during the run. Two stand for every source: dry runs write to a throwaway path,
   never the live resume checkpoint; and all file I/O is explicit UTF-8.
5. **Mutation surface.** Which canonical CSVs; the ADD and UPDATE split (estimated); the ID
   prefixes to be minted; the tier plan per edge and document type; the vocabulary mapping
   (incoming terms to canonical relationship terms); the one batch Document node.
   **Pre-flight classification.** Settle the per-row stamp, ADD or HOLD split and the
   normalized match or join key here, at kickoff, rather than rediscovering them mid-run; one
   run took four passes because the form-aware matcher and the classification were not pinned
   up front. Name the container the match runs against. A zero or a false match on the key
   stops the run (research-triage's "a zero is a hypothesis"). Two corollaries:
   (a) **the live gate's corroborating attribute must be one the source actually returns.** A brief
   once gated a company on its LEI, which Companies House never returns, and corroboration
   fell back to the registered office mid-gate. Probe the source's profile schema and pick a
   registry-native corroborator before tee-up.
   (b) **Sample the analogous populated canon rows for the storage format of any new
   identifier** (graph-mutation's field-format rule). Canon stores `registrationNumber` as
   `SCHEME:VALUE` (`CRO:`, `KvK:`, `RCS:`, `CH:`, and the demo adviser's `CRD:9900001`), and the FtM projector strips the prefix on
   export, so "bare" is the export form; a bare stamp would add a third style and an anomaly.
   **Identity-field format table.** `[compensation:encoding-incomplete]` The kickoff lists every
   identity field the run will write (CIK, EIN, LEI, UEI, CUSIP, registrationNumber, and so on)
   with its canonical storage convention (CIK padding, the `SCHEME:VALUE` prefix, case,
   separators), each sampled from populated canon rows rather than assumed from the source's
   format. One table, before the first fetch; a field missing from the table is not written.
   Corollary (b) is this rule for one field, and the CIK padded-versus-unpadded split is the
   standing debt it keeps from growing.
   The profiling leg of this pre-flight (grain, null rates, uniqueness of the primary and join
   keys on a new source extract or a staged diff in `work/`) may use the `data:explore-data`
   skill as the profiler. Its output guides the stamp, ADD and HOLD split and the join-key
   choice and is never a citation; `state.py` stays the only count authority.
6. **Batch plan.** Batches with sizes (pilot first; about 50 has worked) and what the machine
   gate asserts per batch. **One approval covers the run.** The signed
   kickoff, or one in-session "go", pre-authorizes apply and the scoped commit for every batch
   under an unchanged contract, executed through safe_apply (receipt) and
   `tools/commit_canon.py --receipt`. A batch re-stops only for a new unsettled adjudication,
   an expected-delta MISMATCH or hazard, or a contract change. Leave per-batch "stop and wait
   for approval" lines out of the plan; the stops budget never required them, and the investigator has
   overridden them in session. **Once the go is given, the next move is to build**, not to ask
   in chat whether to. `[compensation:stop-not-required]` A goal-level instruction that names
   the outcome ("hydrate the graph with X") is the go. Asking "shall I apply, or stop at
   staged?" spends an approval the budget already covered, the same defect as a written stop
   line one turn earlier. When a real re-stop condition appears, name that condition rather than
   asking permission in general. The written half has a tested predicate (`wt/security/stops_budget.py::check`); no code holds the chat half, so this paragraph is its only home.
   The investigator reviews batches asynchronously
   through the post-commit digest, and `.bak` plus git revert is the rollback.
7. **Expected-delta assertions.** Per batch, the exact row and edge-count deltas the apply must
   produce, asserted before the write. An edge-count change that is not exactly the predicted
   delta stops the run; it is never a note.
8. **Verification and rollback plan.** The pytest baseline (`-m "not live_graph"`) before and
   after; `state.py` before and after; a `.bak` per mutation plus a per-mutation diff CSV; and
   the named restore path if a batch goes wrong.

## Brief-quality pre-flight (Loop-Honesty B1)

`[compensation]` Before the investigator signs, score the kickoff on three co-equal signals. The
under-specified brief is the documented first cause of failed runs, and the bet is that a sharper brief buys more verified
success. Score each pass, weak or fail (a lean scale for one author, not a 1-to-5 score), with a
one-line
justification, in a short block at the top of the kickoff:

1. **Setup specificity.** §1 to §5 name the exact entities, the dataset identity, the match or
   join key, the per-row stamp, ADD and HOLD split, and the ID prefixes, which only a
   thought-through run can state. A kickoff asserting an unverified behavior fails here.
2. **Verification targeting.** §3 (the checksum and schema gate) and §7 (the expected-delta
   assertions) specify targeted checks: exact row and edge deltas asserted before the write,
   and a registry-native corroborator the source actually returns, not "verify it works".
3. **Pre-empts the correction.** §4 (hazards copied in) enumerates every encoding and flags the
   known traps (parent and subsidiary, count is not content, same-family pairs distinct,
   dotted legal forms, the storage format of a new identifier). On the demo case the parent and subsidiary are
   Ashgrove Kiln Group Ltd and Ashgrove Kiln Services Ltd, the family pair is Ashgrove Kiln Investors LP and LLC, and
   the dotted form is "Quillmere Capital Management, L.P.". A kickoff the run has to
   correct mid-flight scores low here.

**Soft gate.** A kickoff that scores weak or fail on any signal is held for sharpening unless
the author records a one-line override with its reason. The override is logged with the run,
and the score rides beside the run so brief score against outcome can be tabulated at review.

### Contract digest at signing

`[governance]` The signature freezes the §7 expected-delta block. At signing, run
`py -3.13 -m wt.security.contract_digest docs/kickoffs/<doc>.md --write`, which inserts the
`Contract-Digest: sha256:<hex>` line over the normalized block. The run then passes the doc to
the gates (`safe_apply(kickoff=...)` in the apply script and
`tools/commit_canon.py --kickoff <doc>` at the commit), and both re-verify it: an expected-delta block edited after signing is
refused, closed, with the mismatch named. Moving the goalposts is mechanically a re-scope that
needs a new signature. Kickoffs signed on or before 2026-07-22 are grandfathered and pass without
a digest line. Write §7's
acceptance criteria in Given/When/Then form where each Then names a runnable check (grammar
only, no BDD toolchain; the Then is the §3 gate or a named assertion, for example "Given canon
at N rows, When batch 1 applies, Then nodes_v2 == N+2 and gate.py GREEN").

### Premise probe (before signing)

`[compensation:premise-unverified]` Probes are run, not reasoned about, and their output is
pasted into the kickoff; a kickoff without pasted probe output is unsigned by definition. Three
premise failures a probe would have caught were filed on one day: a cited filing was the prior
year's, another cited document was an unrelated article, and a roster held two "new" mints
already in canon while all three of its pinned money figures were contradicted by the
primaries.

1. **Prior work:** `git log --oneline -15 -- <every write-surface path §5 names>`. A prior job
   on the surface reshapes or collapses the scope.
2. **Roster (any planned mint):** token-set scan every planned mint against canon
   (`wt/graph/near_miss.py`). "New to canon" is a claim to check. On the demo case, a source printing "Quillmere Capital Management,
   L.P." is no new mint, since that record already points at its survivor.
3. **Doc against claim (any cited S###):** open the doc row and confirm the title, URL and date
   support the claim it is cited for.
4. **Pinned figure (any amount):** the kickoff names the primary document stating each
   figure, or the figure rides as a lead-tier candidate, never a pinned stamp. On the demo case, the notice of award
   states the concession's $412,000,000, while the senior loan's $140,000,000 rests on one newspaper, because the
   financing statement states no amount.
5. **Signing permission:** run the read-only
   `python3 -m wt.security.contract_digest <kickoff>` before building the run. If it is
   denied, brief the run as stage-and-stop and ask for the investigator's explicit in-session go in the
   sign-off. A hydrate once built three GREEN runs before finding the CLI denied, and the same
   CLI ran once the go was given as a command. A goal-level instruction is not the go.
6. **Derived columns:** a known-answer probe is owed to every status column the run derives,
   not only to the fetch: extractability, match confidence, freshness, any classifier the run
   invents to decide what is usable. Run the classifier against an artifact already recorded
   as bad before trusting its zero, and write into the column's definition what it does not
   detect. A text-layer sweep once reported "0 CID-encoded of 1,577, including 246 of 246
   Exhibit-ABs", against a recorded hazard; pointed at the document already logged as
   CID-encoded, the same classifier returned `ok`, because the characters it extracted were the
   form's printed boilerplate while the filled-in answers were silently omitted. **A clean zero
   that contradicts a recorded finding is a broken measurement until proven otherwise, and a
   column labelled `ok` that means "characters came back" is not evidence the record is
   readable.** Likewise, a fixture cannot falsify a claim about a world it does not sample: a
   vocabulary test that iterates only its own fixture passes while the source serves types the
   vocabulary has never seen.
7. **Rendered page for scanned or OCR sources:** where the corpus is scans, every figure that
   reaches canon is read off the rendered page, not lifted from the text layer, and each row
   records which method was used rather than asserting one for all. Over 16 filings, 8 were
   native, 7 OCR and 1 had no text layer, and the native or OCR split was itself unreliable.
   Reading caught three false zeros a regex produced in those 16: `See attachment.` with a blank
   total (the money was real and held elsewhere), a `$.01` nominal pointer the pattern skipped
   because it required a comma group, and two genuinely empty tables that are credible only
   because someone looked. No rasterizer is needed when each page is a single embedded scan:
   `page.images` is the rendered page, and several crop into one sheet for a batch read. Cheap
   arithmetic invariants belong here too; a reporting period that ends after its own filing
   date is an OCR misread, not a date.

## Execution rules

- Approval cadence follows §6: one approval covers the run's batches, with a re-stop only for a
  new adjudication, an expected-delta MISMATCH or hazard, or a contract change.
  `[governance]`
- The reviewer reads outputs from disk, not chat scrollback: write the diff CSV and name the
  path. `[compensation]`
- Deviations from the kickoff (scope shifts, user overrides) are appended to the kickoff doc as
  dated amendments. The lesson capture reads them as goal shifts, and the amendments keep a
  redirect distinguishable from drift. `[governance]`
- Every canonical write still goes through lt-graph-mutation, and this doc waives none
  of its checks. `[governance]`

## Close-out

`[domain]` Append a completion block to the kickoff: actual deltas against §7's expected,
deviations, debt created, the catalogue row's new status and evidence (the CSV edited and the
Markdown re-rendered in the same commit), and the semantic spot-check receipt (N sampled rows with identity,
polarity, tier and claim-type verdicts, run before the commit, because structural green is not
semantic correctness; `tools/loops/spotcheck_sample.py` draws a reproducible sample and prints
the receipt line ready to paste). The kickoff and its completion block are primary inputs to
the run's Expected, Actual and Delta lesson capture. A kickoff without a completion block is an
open run; flag it at the next orientation.

## What this misses

- The brief quality score in step one is self scored, so a confident wrong assessment reads like an honest one.
- The contract digest freezes only the expected delta block, so wording elsewhere can drift after signing unchecked.
- Pasted probe output proves a command ran, not that its result was read correctly or that it was the right command.
- It cannot detect a hazard that changed since the last retro, since hazards are copied from docs, not re verified live.
