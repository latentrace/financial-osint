# Editorial judge reference

*Reference for the lt-editorial-judge skill (split out 2026-08-03
rec 3: rationale and rubric expansions live in docs/, the skill points and keeps the
operative rules). Nothing here is a rule; the rules stay in the skill.*

## Data2Story: the external validation behind the provenance-trail rules

External validation of the house bet (Data2Story, arXiv 2606.11176 preprint, June 2026,
first read through a conference write-up, then in full on 2026-10-30): blind readers
preferred machine-traceable data stories roughly 3:1 (39 of 53, one tie), transparency was
the single widest rated quality gap, and the measured difference was 93% vs 25% of claims
resolving to a traceable text-to-evidence link. Three limits from the paper travel with
those numbers. The 53 reviewers were recruited through Prolific, and the study did not
measure their expertise (its Appendix B). The verifier had the agent's full working record
but only the dataset and the article text for the human pieces (section 4.2). And the 93%
counts claims that carry a provenance trail, which the authors say is not whether they are
correct, so it is never set beside our own span-bound rate as a comparison. (Corrected
2026-10-30, the job brief.) The trail is the
product. The skill's three provenance-trail rules operationalize this.

The study also grounds the angle split the skill enforces: the machine covered the
data-derivable half of the human angle and none of the reporting that lives outside the
spreadsheet (expert testimony, accountability framing, the "why"). That half is the
partner's, by design.

## Arithmetic and identifiers, held in code (2026-10-31)

Two of the skill's prose checks now have code behind them in render QA, from the same paper.

- **"Do the arithmetic, in writing"** has a recompute. A briefing's computed figures go in
  `<stem>.derived.csv` beside it, one row per figure with its inputs and their source ids, and
  `derived_figures` fails the build when the inputs do not support the printed figure or its
  qualifier. Where a line computes a money figure and no sidecar exists, `derived_unrecorded`
  appears in the warn list: read it as the arithmetic still owed, and ask for the row.
- **An identifier beside a name** is read against its registry. `tools/identifier_receipt.py`
  writes `<stem>.identifiers.csv`, and `identifiers` fails a name the registry does not hold for
  that id. `identifiers_unreceipted` in the warn list means the package's ids were never looked up;
  the job that renders it runs the tool on a local machine.

**The replication test.** The paper's top transparency score asks whether "a motivated outsider
could replicate without contacting the author", and credits sourcing only from what the reader
opened. For a package: can the partner's fact-checker reproduce each finding from the
briefing, the annex, the claim ledger and the citation register alone? A finding that needs us
on the phone fails it, whatever its chip says.

## Locate the subject against the institution's stakes (the four-item rubric, expanded)

A finding about an actor inside an institution is only as sharp as the reader's grasp of
what that institution controls and how accountable it is. Whatever the report's subject
(an agency, an industry, a company, an official), the summary and the why-this-matters
must locate them against four things, each pulled from the record and never from
assertion:

1. **Magnitude.** What the institution moves or decides: the budget, the market, the
   fund it disburses. Name the number. (The department it sits in may be the single
   largest block of discretionary federal spending; a defense firm sits in a
   trillion-dollar procurement stream; a regulator gates a whole market.)
2. **Accountability record.** The institution's known weaknesses: failed audits,
   oversight gaps, and the opacity vehicles (classified contracting, offshore
   structure, dark money) that keep its decisions off the public record. Name them;
   they are why one actor's conflict matters.
3. **What the subject now controls.** The specific decision they influence (fund
   disbursement, procurement, rulemaking, licensing) and the direction it could bend.
4. **The forward-looking hook.** The decision on the horizon (a record budget, a
   pending award, a merger) that makes the conflict live now, not a matter of history.

This is "the stakes are the pitch" generalized: the institution's scale and its opacity
are what turn a single actor's conflict from a biography into a public-accountability
story.
