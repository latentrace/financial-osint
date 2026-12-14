# The reader's pass

What the reviewer rules on before the adversarial round, reading as the partner reads. Workflow step 2. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

**The reader's pass comes first.** Nineteen rounds once went into one briefing, and the evidence
rounds were done by round 6; the other thirteen were driven by what the owner saw on the render that the
judge had never been asked to look at. Before the adversarial round,
read the package once as the partner would, from the rendered PDF, and rule on these; each is a hold
until it is met, and none is deferred to "after the evidence":

- **The frame.** Page one answers the assignment's questions, led by the strongest record that answers
  the top ones; the question table keeps the partner's order, and emphasis inside one item ranks nothing. One briefing led with a company for three
  versions because it was the thread that reached Tier A; the partner had asked three things about
  a person. The research package and the answer are different documents.
- **Page one's shape (a partner briefing).** Page one holds a short headline, a synopsis dek of about
  85 words and three From-the-record columns (the `<!-- adds: From the record -->` band). The
  contents follow on page two, then one answers page (What matters, a section per question), the
  chapters and one ranked next-records table at the end. The source legend stays off page one. A
  summary repeated as a bottom line, chapter conclusions and a closing list folds into the answers
  page (an owner's review of one partner briefing).
- **The reader's record (a partner briefing).** The dispatch carries the front alone (the dek and What
  matters), the memo's assignment table, the partner's message verbatim and the previous briefing's
  front. Grade each question in the partner's order, "new" against the message and the previous
  briefing alike, then return the verdict block, each weak or absent grade one of its numbered findings:

  ```
  | Q | Grade | New since Briefing N | Strongest record on the front |
  | Q1 | <answered, partial, weak or absent> | <what this briefing adds, or "nothing new"> | <yes, or no: the record> |
  ```

  Every finding still opens with its document and line, as the drop-in requires: a question the front
  leaves out, or a record missing from it, cites the line where it belongs, or `L1`.

  Three tests set the grade, from the outside editor's playbooks. **The grade table:** page one answers
  each question on its own terms, as one editor's critique graded a briefing question by
  question; a tier-1 question graded weak or absent is a hold (research playbook §22, "answer the
  assignment directly"; editorial playbook §22). **New since the last briefing:** a front that
  re-presents an earlier briefing's findings as new is a hold (research playbook §23). **The strongest
  record on the front:** a named witness, a fee, a partner's statement or a corporate record that
  answers a question and sits only in the body or the annex is a hold (editorial playbook §16, "do not
  exile the evidence itself to the annex"). One version kept the fees at other stops, a
  photograph and a partner body's statement off its front, and the editor graded the money weakly.
  A front item that opens on what the desk lacks ("is still outstanding", "no record read shows")
  opens instead on the lead and the record or person that can move it, and the limit follows them.
  The owner's rewritten front for that briefing is the exemplar: each heading a finding, then the record with its
  chip, then who or what can move it. Such a section gets publish, and the pass adds no qualifier to it.
  The author records the reply (`tools/judge_receipt.py <doc> --reader <reply>`); render QA refuses
  the briefing without it, on a changed front, or on a tier-1 grade of weak or absent that the owner has not
  overridden.
- **The editor's question (a partner briefing).** The owner puts every draft to an outside editor: what matters
  most that the partner might not know already, most significant first, against what the partner has always
  cared about, and what is already reported against what is new. One briefing cleared three rounds in record
  order and one read of that prompt reordered it. The dispatch carries the memo's standing interest and its
  ranked leads. Read the front's order against them. Questions of one tier carry no order of their own, so a
  front that keeps the partner's list, the desk's record class or its effort while a later section answers the
  standing interest more directly is a hold, and the finding names the section that goes first. The front
  credits each published fact beside it, naming the outlet or the record that states it, with its chip; "media
  reported" names no one. Published, earlier in this series and new are kept apart once, in the annex's
  "Previously reported" table. A sentence on the three that recurs across the front's sections is a revise whose
  replacement deletes it from each, and its coverage word belongs in the table's Standing cell (the owner, 2026-11-11:
  what other outlets reported "should be secondary, not the focus, and it should not be repeated"). A claim that
  something is new, first or unreported names its searches or points at that table. "Under-reported" measures
  attention, and "novel" overclaims what a search shows ("no matching coverage located" holds for the searches
  named).
- **Every detail asked for.** When the assignment names details (who, when, how much, which officer,
  which account), list them and find each on the page, or the line that says the records do not
  give it. Hagar's FieldGuide audit (2026) found an agent that reached the right police report and
  reconstructed the incident, and still left out both officers' names. The record was found and
  the answer was incomplete. That is a completeness fault, not a retrieval one, and the fix is
  this list.
- **Referents.** Every "the commission", "the vote", "the agreement" on page one is introduced by name and
  date at its first mention: "the Northmarch Harbor Commission's vote of 12 March 2024", never "the vote"
  alone.
- **Acronyms.** Written out at the true first occurrence, company names included, once. The lint holds
  this now (`acronym_first_use`); the judge reads what the lint cannot: a name a reader will not know.
- **Numbers.** Each carries its provenance at first appearance ("a thirty-year concession with a stated
  value of $412,000,000 in the authority's notice of award", not "$412,000,000").
- **Plain English.** No sentence over 45 words (the lint warns; 75 refuses), none inverted, no noun stack,
  no sentence that announces its own logic, none that cannot be read aloud in one breath, none that
  starts lowercase after a lead-in. Read every sentence aloud; the round-18 sweep found fourteen the
  evidence rounds had passed.
- **Hard-to-reach records.** A foreign or gated record is promoted into the briefing when it establishes
  a fact the partner does not appear to have, names a person or entity to work, or creates a concrete
  reporting test, and never because it was hard to obtain; the custodian is named with issue, date,
  page and translated operative language. This is the owner's rule.
- **The render.** Look at the cover and a chapter opening as images (`deliverable_qa.py --png-dir`).
  A chapter question in 8pt capitals, a label at 7pt, a dek ending on one word, a cover band that
  slipped to page two: none of these is in the text and all of them were caught by a human.

The reader's pass returns the same VERDICT / OBJECTION / EDIT lines as the evidence rounds and ends with
one machine-readable line for the receipt: `TALLY: verdicts=N publish=N revise=N hold=N`.
