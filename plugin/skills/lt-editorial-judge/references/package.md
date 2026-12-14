# The package

What a partner-facing package contains, how the memo, the annex and the cover note relate, and how the subject is located against the stakes. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Standalone documents, the annex, and the cover note

The lint holds the structural half of a partner-facing package (the decision layer, chapters as questions, exhibits, the
cautions, Methodology, the annex's chapters and ledger, the two-document parsimony rule, the render
from the committed builder). The annex generator and registry are `wt/dossier/source_annex`; delivery
mechanics are the terminal-jobs skill. This file does not restate them. What stays here is judgment:

1. **No deixis, no process.** No reference to the transmittal, to prior drafts, to what "we"
   discussed, or to the document's own editing history; every shorthand resolves inside the document.
   Banned in partner prose: "receipts", "resolves to", "our route", "connector", "chain of custody",
   "shipped", any tool name or UTC timestamp, and any promise the partner has not agreed to ("we
   will run" becomes "Recommended:"). The lint warns (`process_narration`, `unagreed_promises`);
   the judge rules.
2. **The memo stands alone; the annex leans on it, never the reverse.** Pinpoints needed to check a
   sentence live in the sentence's own citation, never behind "see annex". Inventory lives in the
   annex. Analysis lives in the memo.
3. **The cover note is part of the package.** The email that carries the documents is read first and
   quoted most, and it is a twin of every claim in the report: the same labels, the same as-of dates,
   the same killed claims. It is dispatched with the package and read for them (the kill list is read at
   the gate). Its form: close the loop (what was asked, what was done), the three findings that
   change the reader's next move, the correction or caution, the pointer to the attachments. Half
   a page. The statutory mechanics and the method belong in the attachments; an email that explains
   the report is a second report.
4. **The assignment is the spec.** Before drafting, and again at the gate, restate the partner's
   actual question in their words and check that the title and lede answer that question.
5. **The trail is the product.** Every load-bearing claim resolves to a record a partner's
   fact-checker can walk without us in the room; Methodology states what was read, when, and what
   was not, and a falling provenance rate between versions is a regression. Do not write "verifiable
   is not the same as correct" or any sentence that explains the method's own logic; the method
   demonstrates it, and the owner struck the line as authored.
6. **The angle split.** The data-derivable half of the angle is ours; the accountability framing is
   the partner's. The package FLAGS the hook ("the commission's calendar lists a meeting between its chair and the adviser's chief
   executive three weeks before the vote, and gives no agenda") and never asserts the frame. Hand the partner a loaded
   question, never a verdict.
7. **The third person, and the newsroom's own work.** A partner-facing document names the parties:
   "the newsroom's question", "the reporter", "the desk". It carries no "you" or "your", no "we"
   or "our", and no sentence that opens on an instruction to the reader: "Read the concession agreement and extract six things" becomes "The concession agreement of 2 April 2024, read against the notice of award,
   would resolve six things". The masthead names the organisation, never a person. A next-records
   table names each record's custodian and status, never an owner, and no row, status or heading
   commits Latent Trace to request, order or buy a record. The one first-party line is that held
   copies are supplied on request. Nothing presumes what the newsroom holds or how it runs its
   reporting: a record the partner described is "the financing statement naming the
   secured party", never "the
   newsroom's document" or "on the newsroom's authorisation", and no line orders the newsroom's steps
   ("comes first only if"). A translation credit names what made it ("translated from the Russian by
   a language model"). The owner set these on one partner briefing, and
   later rounds counted person by hand. `partner_person` fails a second person in a
   partner-facing document dated from that day, and `partner_register` warns on the first person, an
   opening imperative, an owner, a presumed holding and the desk's translation. The judge rules on
   what no pattern finds, such as advice with no verb at the front.
8. **A follow-on is an update.** A document after the first to the same partner is titled as an
   update and opens on whose records it read: records the reporter shared are the newsroom's
   own, never "new records". Page one says what changed and what that changes for the
   reporting; what an earlier package delivered is a pointer to it, not a restatement; a chapter
   ends on the reporting consequence, never a "So what:" tic. The owner cut one second report
   from ten pages to a six-page update on these lines.

## Output architecture (what the package must contain)

A reader who stops after the first page should still repeat the story accurately to their
editor-in-chief. The page order (a decision layer of at most three findings with what matters and
what not to conclude, then the evidence layer of chapters as questions, each with why it matters, the
record, what is not established and the next record, then the back matter) is the lint's to hold. What each part must carry:

1. **The finding, its magnitude, its source strength, what is new**, in the decision layer, each
   finding a standalone unit that could be lifted out and still hold.
2. **Why it matters**, per chapter, in one tight statement of consequence.
3. **Solid vs still a lead**, a clean split, so a downstream desk knows exactly where verified ground
   ends and reporting begins.
4. **How to advance or localize.** The records to pull, the custodians, the way a pattern breaks down
   for a local desk. Rank by expected evidentiary value times probability of success over cost, and
   name which record you would pull first and why: one record that resolves a central uncertainty
   beats twenty that add color. A request seeks "any records reflecting" a statutory step, never "the
   three records the statute names": a statute identifies steps, not documents.
5. **What not to conclude (Landmines).** Legal exposure, the strongest counter-position the record
   supports, the methodological soft spots, the collapse fact for each major finding.
6. **Methodology.** Sources, dates read, the as-of check, joins and exclusions per figure, and what
   you could not get. A competent data reporter should be able to rebuild the result.
7. **What the reader is told about the package itself**: in
   Methodology, the model-use-and-responsibility line and the three cautions, fixed wording from
   `tools/lt_doc_template/report.md`; and a **Previously reported** section before the ledger, one
   row per finding (reported by, date, URL, what this package adds; a finding nobody has reported
   says so and names the searches). `deliverable.py::prior_coverage` WARNs when it is missing.
   The page order the lint keys on: What matters, Reporting value, the chapters, What not to
   conclude, Methodology, Previously reported, Source ledger; and a chapter's status block uses
   the lead-ins the renderer reads, Why it matters, Established, Observed, Inferred, Not
   established, Next record. `tools/judge_checker_contract.py` holds this list against the code.

## Locate the subject against the institution's stakes

The summary and the why-this-matters must locate the subject against four things, each
pulled from the record and never from assertion: **magnitude** (what the institution
moves or decides; name the number), **accountability record** (failed audits, oversight
gaps, opacity vehicles), **the lever the subject now holds** (the specific decision and
the direction it could bend), and **the forward-looking hook** (the decision on the
horizon that makes it live now). The expanded rubric with worked framings lives in
`docs/Editorial_Judge_Reference.md`; the stakes are the pitch.
