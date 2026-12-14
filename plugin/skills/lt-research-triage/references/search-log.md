# The search log, the adaptive rule and what was read

Read this before the first query of a job that keeps a search log.

`[domain]` Every query a run fires goes to `work/<job>/search_log.csv`
(`wt.sources._base.searchlog.SearchLog.record`, one line per query, connector searches
included; `BaseClient` writes its own rows when handed the log), and `search_record.md` is
rendered from it by code at the end of the run. A zero cannot be recorded until that record
shows the searches behind it.
- **A rate limit is never an empty result.** `verdict` is one of
  `ok | empty | error | rate-limited | skipped`, and the writer refuses `empty` on a throttle. A coverage limit is the source's
  property (its README, the "what this misses" list); a run failure is this run's property (the
  log). Keep the two apart; the deliverable lint warns on a mix-up (`limit_vs_failure`).
- **The adaptive rule (Martell).** Few results: broaden (the variant set below) and say so in
  `variant_of`. Many results: narrow, or stop and ask for a strategy rather than reading the
  first page as the answer, and log the page read against the count matched.
- **The default name-variant set** is in `references/name-variants.md`.
- **What each variant added (the AP's exclusivity count, 2026-09-29).** When variants
  ran, `search_record.md` shows, among the records read, what each query surfaced that
  no other in its family did (`searchlog.variant_exclusivity`). A variant with nothing
  of its own is dropped next run. A record only a variant found is where a namesake is
  likeliest: read it at `the full document` before it counts toward the entity.
- **What was read travels with the record.** Every reviewed id carries a read level from
  the closed vocabulary (`the full document | the index entry | summary fields only | the
  headline and snippet | the citation only`) in `reviewed_ids`, and the enrichment tag
  gains it: `[ENRICHED YYYY-MM-DD: src=DocID; URL=…; read=the index entry]`. The annex
  source table renders a "What was read" column from it, and the search record's Read column
  says, per search, how much of what came back was opened and how far ("2 of 40 (1 in full)").
  What came back and was not opened is unread, not reviewed and set aside.
- **SIFT onto the source-tiering rule.** Stop; Investigate the source (which tier: A a named primary at
  its custodian, B an identified outlet, C unattributed, D executable); Find better
  coverage (a Tier B claim sends you to its Tier A record); Trace to the original (the
  ledger row carries the custodian URL and the date read). The tier is the answer to the
  second letter, not a feeling about the page.
