# Recency

The as-of date under every present-tense claim. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Recency discipline (the as-of date, the second axis after source strength)

Source strength says whether we hold the record. Recency says whether the fact is still true. They are
different axes, and a Primary record can still carry a stale claim. A status or role claim (is, runs,
sits on the board of, the managing member of, a current tie) is a claim about the present, falsified by
any intervening change, so it ships with the date of the record under it and survives a check against
known status-changing events.

- Every present-tense status or role claim carries the date of the record beneath it. `[domain]` A 2016 filing
  supports a 2016 statement, not a 2026 "current" one.
- A record dated before a known status-changing event (an appointment, a divestment, a sale, a
  resignation, a merger, an amendment with a deferred effective date) cannot carry a present-tense
  claim by itself. Cite a current confirming record, or write the claim "as of [date]." The subject's
  own divestment is the textbook trap: a pre-divestment document showing a role since restructured is
  not evidence of a present role.
- A release date is not a document date. Records surfaced in a 2026 production (a DOJ or EFTA release, a
  FOIA dump, a leak) keep their own original dates; "released 2026" never means "true in 2026." Read the
  date off the document, never off the release.
- The sourcing map handed to this gate carries each record's date beside its S-id, so the temporal check
  can run. A claim whose record shows no date is unverified on recency and does not ship in the present
  tense.

The failure mode this prevents: a true, Primary-sourced fact from an old filing narrated in the present
tense, which a single intervening event has already falsified. (The adviser's filing of March 2024 lists Marisol Okafor as a managing director
at Quillmere. Written as Okafor's current role, that Primary fact cannot stand against the May 2024
departure The Northmarch Ledger reports.) The recency clamp and the evidence-required rule also
run as deterministic checks on the dossier claim-render path (`wt/dossier/recency.py`,
`wt/dossier/fidelity.py`); this prose rule is the human backstop.
