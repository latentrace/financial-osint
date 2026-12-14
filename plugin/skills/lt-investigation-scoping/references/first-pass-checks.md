# First-pass checks before any scoping plan

Step 0 of SKILL.md's "The method (in order)". The first two come from one thread where skipping them
cost the scoping brief its central frame. The examples use the fictional Harbor Street
case (`demo/CASE.md`).

## 1. Story-state sweep before any monitoring design (atom 0)

Before designing monitors, tells, or a catch-the-first-trace plan, run ONE bounded sweep asking
"who has already published on this, and how far are they?" A tip that reaches us has usually
reached reporters; if a newsroom is already ahead (on the demo case, The Northmarch Ledger has already reported a preliminary
ethics review and the senior loan), the plan inverts from "detect the story" to "support the
story," and the monitoring design targets what remains genuinely unwatched. The check costs a
few searches; skipping it cost a full scoping frame.

## 2. Verify tip geography and entity names before planning against them

Tips arrive garbled. Take one on the demo case. If it says Ashgrove Kiln Group Ltd won the pier works, the award names its subsidiary,
Ashgrove Kiln Services Ltd. If it says $140,000,000 "in the filing", the financing statement states no amount. If it
names one "Merrowgate Marine", TWO registered companies share that name, a Delaware fuel supplier and a New York yacht
broker. Each is a minutes-cheap registry or record check that changes the plan. Verify the nouns first: place names against the record's own
geography, entity names against the registry, figures against any primary. Do not propagate a
tip's framing into atoms until its nouns survive contact.

## 3. Ask which court carries the consideration

When the tipped transaction could route through litigation (settlements, bankruptcies,
receiverships), identify the docket FIRST; the paper trail leads there weeks before any
recorded instrument. Detail and method: the "Reading the docket without the documents" section
of `lt-courtlistener-litigation`.

## 4. Four surfacing gates before a lead costs attention

A screen or a sweep prints candidates; none of them is a lead until it passes four gates, run
in cost order on the printed rows and never inside the SQL. (1) Template collapse: candidates
sharing one story shape are one pattern lead with an exemplar table, never N rows. (2) Actor
test: a category observation (a topic, a classification, a sector) is a drill target; one cheap
pass names the top three actors inside it and whether any of them did something. (3) Boring
explanation first: write the strongest innocent account before the story, against the records
already in hand (a later filing, an Event node canon already carries, a status column that is a
snapshot of an older filing); if it wins, record the suppression and its reason. (4) Novelty-lite:
one bounded search on the core claim; a dated hit suppresses with the citation; a miss is neutral
and never reads as novel. Record each gate and what it caught beside the lead,
`surface` then `suppress-*` with the reason. The first live run
passed gates 1, 2 and 4 and lost at gate 3: the records in canon already showed the holdings sold.

## 5. The shapes the subject's records can carry

Before the plan's atoms are fixed, name the catalogue rows the subject's known records sit in and run
`python3 -m wt.patterns.registry --applicable <catalogue ids>` (a whole group works too, as `XBRD`). It
lists the shapes of the pattern library those records can carry, each with where its hunt runs and the
catalogue rows it still wants. The shapes go into the scoping brief under WHAT WE ALREADY HOLD as
hypotheses to test or rule out, each with its kill check from the library
(`python3 -m wt.patterns.registry --show <shape>`), and the rows printed as not read are candidate
atoms. The registry reads catalogue rows, so a shape whose record has no row is still asked by hand,
and the brief says so. The same command with `--asked` is run again during the job and before the
finding memo (the records map's connections pass).
