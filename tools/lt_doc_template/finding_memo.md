# Finding memo: <the deliverable's title>

<!-- memo: deliverable=<stem of the document this memo is for>; thread=<the desk thread, as docs/outreach/desk_threads.csv names it>; date=YYYY-MM-DD -->

<!-- One page, written before any draft, saved as <stem>.finding.md beside the document. It is a working
paper for the maintainer and never goes to a partner. Guidance sits in comments like this one; delete nothing, write
under each heading. `python3 -m wt.checkers.finding_memo <document.md>` reads it. The order of work is
section 9b of the house deliverable standard.
One session owns this memo: the one that wrote it, unless a hand-over names another. A job that feeds it
writes its results to its own attachment and names the owner in its stanza; the owner folds each job's
results into the standings, the ledger and the zeros table when that job lands, without being asked, and
no other session edits the memo meanwhile. -->

## 1. The assignment

<!-- First hold the partner's message and the maintainer's call notes verbatim in work/ (gitignored), and give the
path and sha256 on a line "Held: <path> <sha256>" above the table. Here the partner's
questions, one row each, with the message they came from and the lines of the held file that ask them.
Paraphrase correspondence the thread file says is quoted nowhere. The tier is the partner's order: 1 for
what the partner's own text puts first across items, or for every question when it ranks none (ties
allowed), then 2 and 3.
Emphasis inside one item ("most importantly") ranks nothing across items. A partner briefing's front
carries every row: a section tagged with its id (the q mark, an HTML comment holding "q: Q1", on the line
under the section's heading), or a line "No advance on Q1 since Briefing N"
(wt/checkers/deliverable.py::front_frame). -->

| Q | Question | Tier | Source | Lines |
|---|---|---|---|---|

## What the partner supplied

<!-- What the partner already gave or has published (their placements, the ties they cite, their
attributions), one row each with its lines in the held file. Page one leads past every row
here, and the reader's pass grades "new" against them. -->

| S | What the partner supplied | Lines |
|---|---|---|

## The partner's standing interest

<!-- What this partner has always cared about, in the maintainer's words: one or two sentences. Every lead below is ranked
against it. When you cannot write it, ask the maintainer. (finding_memo.py::editor_faults) -->

## 2. The opening hypothesis

<!-- Subject, verb, object and window, as the scoping brief wrote it, with its kill condition. -->

## 3. What the records show

<!-- The answer to the assignment at the strength the records support, in one paragraph. If the records
do not answer it, say which part they answer and which record would answer the rest. -->

## 4. Shapes found

<!-- The pattern pass over the closed evidence table. Start from
`python3 -m wt.patterns.registry --asked <catalogue ids read>` and keep every shape that was asked: found,
with its record; or none. Status is Established, Inferred or Not established. Coverage is none located,
under-reported or well-covered, from the coverage search below. It measures attention, not originality. -->

| Shape | What the records show | Status | Innocent account tested | Coverage |
|---|---|---|---|---|

## 5. What changed from the opening hypothesis

<!-- Held, narrowed or killed, and by which record. Then what the records show that the partner did not
ask. If nothing moved, say so in one sentence. -->

## Already reported

<!-- The coverage search, run before any coverage claim. One row per region or language: US and English, Russian,
the local language of each place in the story, other overseas newsrooms. A clean row reads "no matching coverage
located", and that holds only for the searches named. -->

| Region or language | Outlets or route | Searches | What it found |
|---|---|---|---|

## 6. Candidate leads

<!-- Every finding that could go first, ranked by what the partner most needs and may not already know: how
directly it answers the standing interest, then how far it moves past the previous briefings and published
reporting. Effort and record class rank nothing. Evidence: the records it rests on and its status. Published:
who already reported it, in which language; "nothing located" when the search above found nothing. Earlier in
this series: what the previous briefings gave the partner. New here: what this installment adds. Consequence:
what a reporter can do with it this week. The last column says whether it answers the partner's question (yes,
in part, no). The three history columns stay here and in the annex's "Previously reported" table, and never become
a sentence in every front section (what others reported is secondary and not repeated). On the
front, credit each published fact beside it, with its chip or the publisher's name ("The Gazette reported the award
on April 12 [Secondary]"), and make a claim that something is new or unreported only with the searches or the table
named (wt/checkers/deliverable.py::front_history; front_history_repeats warns on the sentence repeated). -->

| # | Finding, in one sentence | Evidence | Published (who, language) | Earlier in this series | New here | Consequence | Answers the assignment |
|---|---|---|---|---|---|---|---|

## 7. Recommended lead

<!-- One of the rows above and why. When the strongest finding and the partner's question differ, say so
and say which goes first on page one: the frame rule (section 9a) answers the partner's question first,
and the pick is the maintainer's. First read the table as the maintainer's outside editor will, on every draft: "what is most
important that the partner team might not know already, based on the previous briefings, most significant
finding first", and "what has already been reported, by US or overseas newsrooms, vs what we are finding
here that is not reported". The cover's three elements are the top three rows. The cover and the dek lead with
the installment's own contemporaneous evidence, and the published allegation the partner already knows comes after
it, as what the new evidence tests. -->


## 8. Decision

<!-- the maintainer's pick. Fill the two lines. The Decision is the research freeze and opens the installment. Next, page one alone (the dek, the What matters headings each with a one-line answer, their
order) goes to the maintainer to approve or rewrite; the body is drafted after it. Page one leads with the strongest
record that answers the top questions, and the question table keeps the partner's order. The judge runs
once, when the package is complete: the reader's pass, one adversarial round and one verification
(tools/judge_receipt.py, three rounds an installment); an edit after it is recorded with --post-pass, not
judged again. The page budget the maintainer agreed goes here too: Pages is the whole briefing (the house default is
nine to eleven), Front the What matters block (four). Render QA reads the page count against this line;
the document's meta line may carry `pages=`, and then it matches. -->

Lead:
Decided by:
Pages: 9-11
Front: 4

## 9. Folds after the freeze

<!-- Research that lands after the Decision enters the briefing only through a line here, one per fold,
on the maintainer's word: `Fold: <what>; decided by the maintainer on YYYY-MM-DD`. A fold opens no judge rounds. Once page one
is approved, new research waits for the next installment unless the maintainer holds the send for it. Leave it
empty when nothing is folded. -->

## Desk items

<!-- What became of each standing question the desk register holds for this memo's thread: one line for
every open item of the thread in docs/outreach/desk_threads.csv, in the form
`- <ID>: answered (L<n>)`, `- <ID>: advanced (L<n>, L<n>)` or `- <ID>: no advance`, the L numbers being
rows of this memo's claim ledger. An item marked answered here while the
register still says open is one for the desk to close. The memo never edits the register. (wt/checkers/finding_memo.py::desk_items_faults warns on an
open item left unlisted, for a memo dated from 2026-11-12.) -->

## 10. Next installment

<!-- What waits for the next installment: research, asks and the desk's own offers that arrived after
page one was approved, one line each with what it would add. When a version is ready to send, the
session writes one line at its close-out: `Ready: v1.2 for <partner> on YYYY-MM-DD`. That line closes
the installment and the next one gets its own judge pass (wt/checkers/finding_memo.py::ready). The
deliverable is done at that line. The send is the maintainer's and is not reported back; a
`Sent: v1.2 to the partner on YYYY-MM-DD` line is read the same way where one is kept, and no check
asks for it. -->
