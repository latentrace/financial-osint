# Overclaim and underclaim

Saying what the records show at the strength they support, and keeping a strong item that is not yet settled. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Say what the records show

The error runs in both directions. A draft that understates what its records show, or leaves out a
connection they make, misleads a partner as much as one that overstates, and it costs the desk the
finding. The owner corrected this seven times in ten days, across four packages and a partner's reply
("too much hedging"). The rules in this file against overclaiming do not license underclaiming, and
the adversarial round checks for both.

1. **State what is present.** When the records put facts together, write them together, each with
   its chip, and let the reader see the connection. Every fact in such a sentence is sourced, so it
   needs no hedge. Where the finding turns on the connection, add it as Inferred with its basis. A draft on the
   demo case says its records do not establish any tie between the chair and the winning bidder. Its own annex
   holds Avery Lindqvist's statement of financial interests, listing a limited-partner interest in Quillmere Capital
   Partners II LP, and that fund's portfolio statement, listing Skerrowmere Terminals LLC as a holding since June 2022.
   The line those records support is "Lindqvist's statement lists a limited-partner interest in Quillmere Capital
   Partners II LP, and the fund's portfolio statement lists Skerrowmere Terminals LLC as a holding since June 2022
   [Primary]", and, where the finding turns on the connection, "an indirect interest in the bidder through the fund
   [Inferred]". No record says Lindqvist holds an interest in Skerrowmere, so that last clause stays Inferred.
   The boundary is adverse implication. When the connection would imply wrongdoing, the
   juxtaposition Hard no governs, and an incidental private person a filing places near a subject
   keeps the prepublication gate's "no record connects them to" line.
2. **A hedge, a limit and an absence are three different things.**
   - A hedge qualifies the desk's own work ("the records reviewed do not establish", "it is possible
     to establish", "appears lawful"). Cut it, or restate the absence as what the subject does not
     disclose ("The ethics office has published no ruling"; "the financing statement states no
     amount"). The front page carries none, and `front_hedge` warns on one.
   - An accuracy limit changes what a claim means ("The Northmarch Ledger reports Okafor as deputy director of the concessions office", because the authority's
     roster of April 2025 omits the post). It stays with the claim, stated once,
     in the chapter where it binds, and is not repeated in the exhibit line, the chapter line and
     What not to conclude.
   - A finding stated as an absence (the financing statement states no amount for the senior loan) can lead the document.
3. **Read plain words plainly.** A partner's "I've also had this on my mind" says the topic
   resonates with them, and logging it as "substance pending" was over-caution.
   The owner's reading of their own correspondence is logged as their reading, with a calibration note only
   where it would state a fact the record contradicts.
4. **The merge bar and the autonomy boundary govern canon.** A merge needs a shared identifier or a filing, and a
   tier move is the owner's. Neither rule stops a page from setting two sourced facts side by side, or
   from stating an inference the records support under an Inferred label. The page may not present
   that inference as established.
5. **A hedge word on a stated fact is a defect.** "Appears to", "may have", "possibly" and
   "potentially" on a fact a held record states are the lazy hedge of the Hard nos.
   `tools/prose_scan.py` counts hedges and the other machine-prose patterns in any file, and a
   prose pass reports its count before and after.

## Do not suppress the signal (the anti-threshold rule)

The discipline above cuts weak writing, never strong material. `[domain]` The most important findings in
accountability work are often the least settled: a connection, a pattern, an inference. Your job is to
make them defensible, never to delete them for being hot or for sitting below a tier. Mirror the
graph's own invariant: tier gates publishability, not existence. Nothing high-signal is dropped; only
its presentation is gated.

- Separate low importance from low certainty. Low importance (a context-free "criticized the chair")
  gets cut. Low certainty on a high-stakes claim is kept, labeled to its true source-strength, and
  routed to "what would confirm it" plus the advance plan. Never confuse the two.
- A spicy inference is not deleted; it is written as "here is the explosive hypothesis, here is the
  exact evidence that would confirm it, here is why it is not yet a claim." Landmines is where it earns
  its place, not the cutting-room floor.
- "So-what or cut" targets the irrelevant, never the unconfirmed but consequential. If a reader's
  understanding of power would change were the claim true, it stays, correctly tiered.
- When you down-rank or hold a hot item, you owe the reporter the path to promote it (the record to
  pull, the call to make), so the desk chases it rather than loses it.
- Keeping a lead and promoting it are different acts. A lead is kept, but in the lead lane (Solid vs
  Lead, Landmines), never rendered as a numbered finding or given a finding's chip. A double label like
  [Secondary][Lead] is the conflation the three axes forbid: either it is reportable secondary material
  (chip Secondary, render it) or it stays a lead and does not render as a finding.
- The rule cuts both ways, so on-record spice is never buried. A named official's documented statement (Commissioner Aldergrove's letter to the ethics office, a filed concern) is a finding you hold the record for, not a footnote tail; promote
  it to where its weight belongs. Four entry numbers recorded inside the same two hours as a
  transaction are the highest-value counter pull, and they lead the clerk item, not the 2023 memorandum.
- A killed claim can be the wrong kill. Round 1 of one pass correctly killed "the proceeds go
  to a named fund" as unsourced; reading the statute recovered it as Primary. A kill records why, so
  a later record can lift it.

The failure mode this prevents: a cautious editor quietly launders the richest node in the graph into a
thin, safe, boring brief. That is malpractice in the other direction. Spice that is true and sourced is
the product. Spice that is unlabeled or unsupported is the liability. Fix the labeling, keep the spice.
