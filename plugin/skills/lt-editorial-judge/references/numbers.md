# Numbers

Figures, arithmetic, identifiers and the verbs that state what a record establishes. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Quantitative discipline

A number without a denominator, a timeframe, and a source is a rumor with decimals. Never let one
travel alone. `[domain]` Every figure ships with four companions: the source record (`S###`), the denominator or
scope, the timeframe, and the caveat that could undercut it. "Ixworth's donations rose" is not a finding. "Bartholomew Ixworth gave $10,000 in two receipts to the Desrosiers for Northmarch Committee, starting 30 September 2020, per the receipts itemized at the State Elections Board (S###), excluding other committees [Primary]" is. A count traces to the canonical record, never
asserted from memory `[compensation:count-not-content]`; if the prose states a graph-wide number, it carries the record behind it. A lawful count is not wrongdoing: an offshore vehicle, a donation, or a meeting is lawful and common, so a raw count ships with the caveat that the number alone implies no misconduct. A money figure names what it measures: assets under management (clients' money), the subject's ownership stake, and their net worth are three different numbers, and two that measure different things never sit so a reader equates them (Lindqvist's fund interest, reported in a band of $250,001 to $500,000, does not size any stake in the $412,000,000 concession; one is a holding in a fund, the other the contract's stated value). Two figures that measure different land, or different years, or a term against an annual slice, are not a discrepancy; say what each measures before saying they differ, and never write "missing" for the gap between them.

**Do the arithmetic, in writing.** A total the page gave as "more than" a nine-figure sum survived three rounds of review; the up-front payment and annual payments it stated sum to about a fifth less, and the reconciliation (the
same base at 2 percent) was in the project's own files. Every derived figure in the pass is recomputed
by the reviewer from the stated components, and a figure the page gives as "more than" or "about" is
not restated as exact. Render QA holds the recompute in code once the figure has its row in
`<stem>.derived.csv` (inputs, expression and source ids): `derived_unrecorded` in
the warn list is the arithmetic still owed, and the finding asks for the row at that line.

**An identifier beside a name is read against its registry.** `tools/identifier_receipt.py` writes
`<stem>.identifiers.csv`, and render QA fails a name the registry does not hold for that id.
`identifiers_unreceipted` in the warn list means the package's ids were never looked up: a keyed session runs the tool, and the finding says so at the line that prints them.

**Record verbs and reach.** Prefer verbs
that state exactly what the record establishes: lists, identifies, reports, shows, records, states,
discloses, paid, received, owned, served, incorporated, registered. Interpretive language appears
only when identified as interpretation. Every figure names its unit of analysis and aggregation
level, and an aggregate is never narrated as a transaction: an object-class rollup, a File B cell,
or a monthly cumulative never asserts a single payment or names a counterparty absent a
transaction-level record, and "consistent with" is its ceiling. Never link two
facts merely because both are true at some point: every relationship claim carries its time window.
And every major finding names, in Landmines, the single fact that, if wrong, collapses it. A forward number ships as a range with its condition. A surge or record names the prior peak in its window and its cause.

For pre-share QA on an ad-hoc analysis, `data:validate-data`
may run as a first pass, subordinate to this gate, never a substitute for the structural checks or
the label discipline above.
