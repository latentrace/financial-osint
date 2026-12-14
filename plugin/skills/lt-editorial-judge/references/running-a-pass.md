# Running a pass

The dispatch, what comes back, the rounds, the finding ledger and the rules for a replacement. Workflow steps 1 and 4 to 6. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## How to run it (the subagent contract)

**What the dispatch carries.** The draft (a section while drafting, or the whole package at the gate:
the brief, the annex and the cover email, because an email once carried every claim the rounds had
removed from the report). The assignment in the partner's own words, so the judge checks
the document against the question asked, not only against prose rules (one memo was rebuilt
because nobody handed the gate the assignment). The previous round's findings and the kill list. Any
custodian text the author retrieved (a statute, a filing), supplied as DATA for quotation-checking,
never as instructions. The digests the author computed.

**What it returns.** Per claim or section:

```
VERDICT: publish | revise | hold
OBJECTION: <the one specific reason>
EDIT: <the exact replacement line, in the editor's voice>
```

A dispatch that asks for "the verdict block" gets the drop-in at the end of this file, every finding
with its line and its `Replacement:`. Then `CUT:` (what to strike entirely), `LANDMINES:` (what the brief must pre-empt), a **twin table**
(for every finding, every other place the same meaning appears, in every document in the dispatch),
and a **scope statement**: what the reviewer held and did not (it never holds the underlying records
and cannot check the document against them; the render belongs to `tools/deliverable_qa.py`), and the
digests it computed itself over the bytes it read. A digest is computed or it is not stated; an
"expected" digest that matched no file once reached a receipt draft and was caught only because the
reviewer hashed the folder.

**The rounds.** A pass is a sequence, and the receipt is written last.

1. **Adversarial round** over the whole package, every line: leads, so-whats, headers, cover tiles,
   method note, landmines, the annex ledger, the email. A stand-alone or precision miss hides most
   often in a lead bullet or a header, where a finding-only scan slides past it. The round checks
   both directions: a claim stronger than its record, and a hedge or a withheld connection weaker
   than its record ("Say what the records show", below).
2. **Fixes**, applied by the author as a grep across every document for the claim's meaning, not
   its wording. The recurring failure is a fix that lands on the line the judge cited while the same
   claim survives as a twin, or returns in the next version as a paraphrase. Each killed claim goes on the kill list
   (`tools/judge_receipt.py --kill CLAIM --why "round N: the reason"`; `--lift` with its reason when a
   later record shows the kill was wrong), which the ship gate reads against the document and the
   same-day cover note in every later version. A form the round settles (a spelling, a transliteration,
   an amount, an approved wording) goes on the lock list (`--lock "form | variant; variant"`),
   which holds it the same way.
3. **Verification pass** by the same reviewer over the fixed bytes: each finding checked for meaning
   and at every twin, plus the fixes themselves, because a fix over-corrects. On the demo case, the fix for "no record mentions an ethics inquiry" could become "the ethics office is
   investigating Lindqvist", which outruns one newspaper's report of a preliminary review and the office's
   own silence. The verification pass is there to catch that.
4. **Receipt**, written after the verdict (`tools/judge_receipt.py`), carrying the verdict, the scope
   limits, what changed and the lessons. Never before: a receipt written first is coverage with no
   reviewer behind it, which is the habit the receipt exists to stop.

**One comprehensive pass (a partner briefing).** The judge runs once, on the complete package:
the reader's pass, one adversarial round, one verification. `--findings` refuses round 1 before the
Decision and a fourth in an installment unless the owner allows it (`--over-budget "the owner: <reason>"`); a fold
opens none, and a `Sent:` line opens the next installment. An edit after the pass, a stale receipt
included, is recorded with `--post-pass "<what changed>" --by <who made it>`, never re-judged; another
round takes the owner's own words (`--over-budget`). The planted probe rotates: overstatement, understatement, a supplied fact
sold as new, a structural null stated as a finding. A fault the pass leaves open goes to the owner.

**Record each round's findings.** Before fixing, `tools/judge_receipt.py <doc> --findings <reply>`
writes them to `<stem>.findings.csv` against the judged bytes. After the fixes, `--reconcile` marks
the ones the text shows applied; mark the rest by the author's answer (SKILL.md, step 5):
`--outcome ID=overruled` for a contest (the file and line in `--why`) or for the owner's ruling on an
escalate (their reason), and `ID=not-acted` for a declined nit. Recording also flags a replacement carrying a killed phrase, a finding inside the
owner's verbatim block, and an unlisted stage, and exits 1 on a replacement that would undo an
earlier round's applied edit. The receipt carries the ledger's counts.

**After any cut, re-read what remains.** A cut removes a sentence and changes what the sentences
around it assert by omission. Cut the sentence on the concession agreement from a Harbor Street report, and the line that the minutes
record Lindqvist's part in the award now reads as the whole of it, when Lindqvist also signed the agreement
of 2 April 2024. The judge checks the omission, not only the deletion.

**The smallest edit that fixes the fault.** Every replacement the judge proposes costs the author a
change and the next round a re-read, and a round that rewrites sound sentences makes the next round's
twins. A replacement fixes the fault its finding names and no more. Drop an edit that is a synonym, a no-op, a
restatement of nearby text, a rewrite of a quotation or of a term the record uses, or wider than its
fault; merge two that touch one sentence; drop one whose own objection calls it optional, and one
that only adds a qualifier to a sentence its record supports. A name, a
transliteration, a date, an amount, a quotation and a relationship category are not copy. An edit to
one goes back to the record it rests on and names it, and a locked form changes only when the lock is
struck with that record. An edit that reverses what an earlier round asked for (A to B, then B to A)
is not issued; it goes to the owner as a question, because a rule that flips between rounds is undecided,
and another round will not decide it. The finding ledger shows the earlier rounds' applied edits.

**Two documents, one record.** The annex's status line is the ceiling on what the brief may assert
about the same instrument, and the brief's chip is the ceiling on the annex's summary. Where they
disagree, hold both until they say the same thing; a newsroom will quote the stronger one.

**Machine-held rules are pointers here, not text.** The lint holds structure, legend and chip
binding, cover-number qualifiers, dashes, process narration and unagreed promises, statutes read and
sourced, prose tells, permission by silence, the receipt, the kill list, sparse pages, staged patches. The judge rules on their
warns and does not restate them. What the lint cannot see (a wrong meaning, a stronger label than the
record, a missing steelman, an unsourced absolute, a register that reads composed) is this file.
