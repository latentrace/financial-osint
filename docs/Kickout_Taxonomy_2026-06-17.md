# Kickout Taxonomy + Log — 2026-06-17

The controlled vocabulary for why a loop hands a decision back to the human, plus
the one-file log that turns each handback into structured data. Set up per the
2026-06-17 loop-engineering brainstorm: the constraint is the **oracle** (the cheap
automatic correctness check), and the cheapest way to grow it is to stop losing
the maintainer's gate decisions to free text. Every kickout gets a reason from this list and a
row in the log; the entity-identity reasons feed the existing golden set. Any reason
whose routing is escalate or human-review reaches the maintainer as a message (lead with the ask; IDs resolved to
names; a MISMATCH is never one-tap).

Hold Langfuse (a full observability + eval backbone) until kickout volume justifies
the operating burden. This file + the log + the bridge are the lightweight 80%.

## The three things this is NOT
- Not the **runtime gate** (continue/retry/escalate). That stays the two-lane division/008 + the
  expected-delta MATCH/MISMATCH + the retry cap + the Telegram bus.
- Not the **oracle** itself. The oracle is domain logic (pytest, the fidelity gate,
  the GLEIF/EDGAR round-trip, `eval_golden_pairs.csv`). This routes a kickout TO the
  oracle that would have caught it; it does not replace one.
- Not an auto-writer. The bridge **stages** golden candidates; promotion is a
  deliberate, reviewed change (see the hard rule below).

## The vocabulary
Every kickout row carries exactly one `reason`. The bridge validates against this
set and refuses an unknown value (no free-text reasons).

### Entity-identity (these feed `tests/fixtures/eval_golden_pairs.csv` via the bridge)
| reason | what it is | routing | golden trap_class |
|---|---|---|---|
| `name-only-match` | shared normalized name, no external ID to confirm | always-escalate | (varies) |
| `parent-sub-ambiguous` | parent vs subsidiary / fund vs GP / fund vs associates / LP vs LLC of one family | always-escalate | parent_vs_subsidiary, LP_vs_LLC, fund_vs_fund_same_family |
| `variant-only` | differs only by word-order / punctuation / spacing / annotation | human-review | word_order_variant, punct_variant, annotation_variant |
| `spine-family-hold` | a spine-family pair (two entities of the corporate family at the graph's spine), presumed DISTINCT until a filing proves otherwise | always-escalate (HOLD) | (DISTINCT canary candidate) |
| `identity-mismatch` | an external ID (UEI/CIK/LEI) resolved to the WRONG entity or a stale parent | always-escalate | (often no clean pair; feeds ID-verification) |

### Non-identity (these feed OTHER oracles, not the entity golden set)
| reason | what it is | routing | feeds oracle |
|---|---|---|---|
| `tier-floor-violation` | ground_truth tagged below the 0.69 confidence floor | auto-downgrade + log | state.py floor check (already automatic) |
| `polarity-suspect` | edge direction looks inverted | always-escalate | a polarity oracle (to build; near-miss-adjacent) |
| `source-unverified` | a claim promoted above its evidence (Primary chip, no primary source) | always-escalate | dossier fidelity gate / provenance check |
| `extraction-near-miss` | a within-1-token look-alike about to be minted at ingest | HOLD-default | `near_miss_canary.csv` |
| `schema-misclass` | wrong schema (Security vs Organization, a fund entity mis-typed) | human-review | reclass checks |

### Operational (feed retry policy, no oracle)
| reason | what it is | routing |
|---|---|---|
| `tool-timeout` | a fetch / API / tool timed out or was rate-limited | auto-retry (bounded 2 to 3), then escalate |
| `budget-exhausted` | free-tier / research budget hit | pause + escalate |

## The log
`inputs/kickout_log.csv`, one row per kickout. Schema:
`trace_id, date, job, reason, decision, node_a_id, node_b_id, verdict, diff_stat, note`
- `decision`: reject / defer / hold / correct (the human's action at the gate).
- `node_a_id`, `node_b_id`: the entities involved (entity-identity reasons; blank otherwise).
- `verdict`: DISTINCT / SAME / blank (the adjudicated truth, for entity-identity rows).
- `note`: detail + provenance (which job/handoff documents this).
Append a row whenever a gate is rejected, deferred, held, or corrected. Until the
dispatcher writes it automatically, the maintainer (or a session, on request) appends by hand.

## The bridge
A private script does this:
1. Validates every `reason` against the vocabulary above (the vocab guard; an
   unknown reason is a hard error). This is what keeps the log structured.
2. For entity-identity rows carrying both node IDs and a DISTINCT/SAME verdict,
   pulls the two nodes' identity fields from `nodes_v2` (read-only via `wt.paths`)
   and emits a candidate row in the EXACT `eval_golden_pairs.csv` schema to
   `work/kickout_goldens/candidate_pairs.csv`, defaulted to `eval_tier=watch`,
   `confidence=leaning`.

## Hard rule (the reason it stages, never writes)
The bridge MUST NOT append to `tests/fixtures/eval_golden_pairs.csv`. That fixture
is frozen and a private test asserts an exact
composition (14 rows, 9 canary / 4 measured / 1 watch) plus a matching
`StubJudge._VERDICTS` map. Promotion of a candidate is a deliberate, reviewed change
that, in one commit, (a) adds the fixture row, (b) updates `EXPECTED_TIER_COUNTS`,
(c) adds the `StubJudge` verdict, and (d) keeps the suite green. New candidates land
at `watch` tier, which the gate excludes entirely, so a staged candidate can never
break the canary or the metrics before a human promotes it. Auto-growing the oracle
is precisely the thing the autonomy boundary forbids: the golden set is the instrument that earns
autonomy, so it is curated, never auto-fed.

## Loop outcome measures (Loop-Honesty Part A, 2026-06-21)

The kickout log answers "why did a loop hand back?"; the **cycle log**
(`inputs/cycle_log.csv`) now answers "did the loop deliver a *verified* outcome?".
Per the Loop-Honesty spec, each run
carries a three-axis label — `outcome` `{succeeded, partial, failed, no-goal}`
(judged against the brief's **Done**, never the pipeline `stage`), and two
independent strength axes `success_signal` / `failure_signal` `{NONE,1..5}` grounded
on the hard gates we already run (expected-delta MATCH, `state.py`, the suite, neo4j
0-rejected, the landed commit, the the maintainer gate + `.bak`). The vocab is fail-closed,
guarded exactly like `STALL_VOCAB` (`tools/loops/cycle_report.py`; unknown value ->
`sys.exit(2)`). The four derived measures, each a one-line boolean over those columns
(computed by `cycle_report.py` and `loop_check.py`):

| measure | boolean definition (over a cycle_log row) |
|---|---|
| **Verified Success** | `outcome == succeeded` AND `success_signal >= 4` (a real hard signal, not a guess) |
| **Hits Trouble** | `failure_signal >= 3` (trouble evidence, scored independently of success) |
| **Abandoned** | `outcome == failed` AND **no work staged** (`touches == 0`) — the defect: gave up with nothing to show |
| **Clean Handback** | `outcome in {partial, failed}` AND **work staged** (`touches > 0`) AND **a logged handback reason** (a non-empty `stall_reason`) — correctly stopped at a judgment call or a bounded stall, the autonomy boundary working as designed |

**Abandoned vs Clean Handback is the point** (the WT-native split Appendix G has no
equivalent for): both are non-successes, but one is a defect and the other is
governance. The discriminator is *did the loop stage work and log why it stopped*.
The api-timeout pause R001 lands as **Hits Trouble + Clean Handback** (1 touch staged,
reason logged), never **Abandoned** — the single field it replaced could not express
that a paused job did the right thing.

*Reconciliation note (this realization vs spec §5.3).* The spec frames Clean Handback's
discriminator as a `kickout_log` row with an **adjudication-class** reason. The
cycle-log-native boolean above (a logged `stall_reason` + staged work) is what spec
§5.4 itself uses to justify R001 (`api-timeout`, an *operational* stall, not an
adjudication), and it is computable from the cycle log alone — so the same number
prints in both reports and the tests read only the frozen fixture. Correlating Clean
Handback with the `kickout_log` adjudication reasons (`parent-sub-ambiguous`,
`spine-family-hold`, ...) is the P1 enrichment (spec B2), not P0.
