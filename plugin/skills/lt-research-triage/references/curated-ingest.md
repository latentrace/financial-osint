<!-- Moved from skills/lt-research-triage/SKILL.md on 2026-11-17; text unchanged. -->

## Curated secondary-source ingest (dossier or aggregator PDF)

A handed-in dossier, opposition file or aggregator article (a "who funds whom" table, say) is
**research enrichment, not source hydration**: no fetch, no external IDs, no `wt/sources/`
driver, so it never routes through lt-hydration-kickoff. Handle it here.
- **Resolve before you extract.** Run `wt/graph/near_miss` on the bare candidate names first,
  as a dedup gate, before transcribing any notes or edges. Overlap-heavy inputs are mostly
  re-derivation: one test found about 40 of 71 candidates, and nearly all key edges, already in
  canon, so the transcription that ran first was wasted. The cheapest order is names, then
  resolve, then extract only the genuinely new remainder.
- **Dedup before you verify (the order matters, not just the steps), and never write a
  secondary's number.** A secondary source
  (Wikidata, an aggregator) is a discovery layer that fills a candidate queue, not a canon
  field. Run the canon existence check first, so you pay to verify only genuinely new
  candidates; one run verified with ten agents and then found about five of the edges already
  correct in canon. Take the relationship as a lead, but take the number and the current or
  former status from the primary only. In one run every proportion Wikidata gave was stale
  against the primaries, and a "current" owner had divested. The
  pipeline: discover from the secondary, dedup against canon, verify the remainder at the
  primary, write the primary's value.
- **Clear an external source's licence before recommending that you ingest it.** An eval that
  names a source as a gain must price its licence in the same pass (a sibling of the repo's
  "license-first" rule): OpenSanctions read as the highest-value source until its CC-BY-NC NonCommercial clause
  re-routed the whole plan.
- **near_miss is necessary, not sufficient.** It is precise on exact-core HOLD and
  catches acronym, initialism and containment variants (an acronym against the fund's full
  name, a short name against the same name with its city in parentheses; 5 of 5 in its canary). Its remaining gap is REVIEW
  ranking: a generic-token neighbour can outrank the true match, so read REVIEW's `all_matches`,
  not just `near_id`. A CLEAR means no neighbour within zero or one token was found, not that
  the entity is verified new.
- **The synthesis artifact is never a `source_id`.** Cite the underlying primaries it aggregates
  (the deal release, the wire report), not the dossier. Its LLM preamble or "standalone note"
  prose is provenance noise; keep it out.
- **Synthesized claims enter at `lead`**, capped at tentative. The dossier's own
  evidence-status column is its self-rating, not ours, and a lead is not a finding.
