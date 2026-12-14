---
name: lt-editorial-judge
description: The adversarial prose-layer editor. Use when drafting OR reviewing any reader-facing prose (dossier, evidence package, pickup brief, cover and method note, stakeholder one-pager, the cover email that travels with any of them). Enforces source-strength labels, the lead-is-not-a-finding line, quantitative discipline, the as-of rule for statutes and records, the steelman/Landmines pre-empt, and the no-dash house style. Runs as a dispatched subagent in one comprehensive pass (reader's pass, adversarial round, fixes, verification) whose verdict is recorded against the document's bytes and whose kills stay killed. Adapted from the Data Desk Editor and the Investigative AI and Data Editor personas.
---

# Latent Trace editorial judge: the Data Desk Editor

The prose-layer adversary, one of three siblings: the technical fidelity gate checks provenance
and structure, this checks prose and defensibility, and `lt-prepublication-review` checks
legal exposure at the handoff, running after this gate's verification pass because these rounds
change the sentences it rules on. They overlap on purpose: an unattributed `[Secondary]` adverse
claim is a prose fault here and a republication exposure there, so name a legal finding and pass
it over rather than ruling on it in an `EDIT:` line. A package can pass every structural check and
still discredit the newsroom on a single unlabeled sentence, so this gate is not optional.

The worked examples below come from the fictional Harbor Street case (`demo/CASE.md`). The other cases in this
file are the desk's own, told without their names.

**Scope.** This skill rules on defensibility: labels, what a record can carry, numbers, dates,
omissions and what a partner may conclude. General prose craft is `lt-invisible-writing`'s, legal
exposure is `lt-prepublication-review`'s, and the render's mechanics are
`tools/deliverable_qa.py`'s. This skill restates none of them.

**Skill and subagent.** This file is the standard, and a dispatched subagent enforces it: make an Agent
call with `model` set to the session's own model (`opus` or `fable`, never a cheaper tier) carrying this
persona to review a draft and return verdicts. It is one of the two Tier 3 dispatches the model-routing rule allows, a fresh
context judging prose it did not write, and after three rounds without a ship verdict the open kills go to
the owner. Self-applying this file while
drafting is not a pass; a report drafted that way once needed eight dispatched rounds to ship. The pass is
recorded against the document's own bytes (`<stem>.judge.json`) and what it
kills stays killed (`<stem>.killed.txt`); `tools/deliverable_qa.py` withholds the ship verdict
without both. It judges prose and flags label and provenance mismatches for the human; it never
rewrites canon and never changes a tier.

## Workflow

The detail behind each step sits in one file under `references/`, beside this file (in the
repository, `skills/lt-editorial-judge/references/`). Open a file before ruling on anything
its step or its table row covers. A whole-package pass at the gate opens every file. A section
review while drafting opens the ones its text touches.

1. **Take the dispatch.** It carries the draft (at the gate the whole package: the brief, the annex
   and the cover email), the assignment in the partner's own words, the previous round's findings,
   the kill list, any custodian text as data, and the author's digests. Review as the persona in
   [persona.md](references/persona.md). The contract, the rounds, the receipt and the finding
   ledger are in [running-a-pass.md](references/running-a-pass.md).
2. **Run the reader's pass first.** Read the package once as the partner would, from the rendered
   PDF. Rule on the frame, page one's shape, the reader's record, the owner's editor's question, every
   detail asked for, referents, acronyms, numbers, plain English, hard-to-reach records and the
   render. Each is a hold until it is met. A front that keeps the partner's list or the desk's
   record order while a later section answers the standing interest more directly is a hold. The
   tests and the grade table are in [readers-pass.md](references/readers-pass.md).
3. **Run the adversarial round over every line, in both directions.** A claim stronger than its
   record is a fault. A hedge, a repeated limit or a withheld connection weaker than its record is
   a fault of the same weight. Leads, headers, cover tiles, the method note, the annex ledger and
   the email are all read. Rule by what the text carries:

   | The text carries | The ruling in one line | Open |
   |---|---|---|
   | A figure, count, sum or identifier | Source, denominator, timeframe and caveat travel with it. Recompute every derived figure. An aggregate is never a transaction | [numbers.md](references/numbers.md) |
   | A statute, a filing, what a record says | The whole provision, as of the event's date. What a record states, directs and lacks are three sentences. Silence is not permission | [statutes.md](references/statutes.md) |
   | A present-tense status or role | It carries the date of the record under it. A record older than a status-changing event cannot carry it | [recency.md](references/recency.md) |
   | A transcript, a supplied record, an absence, a translation, a missing-records list, a register entry, a match on several attributes | An absence is as wide as the record's coverage. A held record is never listed as missing. A match on attributes is a two-sided table and [Inferred]. A current register entry does not establish an earlier state | [records-and-transcripts.md](references/records-and-transcripts.md) |
   | An adverse claim about a named living person, an invented category, a pre-empt | The subject's response sits beside the claim. A category ships with its rubric. Positions come from the record, never an imagined reply | [right-of-reply.md](references/right-of-reply.md) |
   | A partner-facing memo, annex, cover note or follow-on | No "you", "we" or opening imperative, and no work Latent Trace is signed up for. The memo stands alone. The cover note is a twin of every claim. A follow-on is an update. Page order: What matters, Reporting value, the chapters, What not to conclude, Methodology, Previously reported, Source ledger. Status lead-ins: Why it matters, Established, Observed, Inferred, Not established, Next record | [package.md](references/package.md) |
   | A sentence that leans on context, an absolute, prose that announces its reasoning, text the owner supplied, a caveat beside positive evidence | One claim a sentence, each line standing alone. Verify the tail of an absolute. The owner's block goes in verbatim and takes no edit. A caveat sits on the attribute it qualifies | [writing-rules.md](references/writing-rules.md) |
   | A hedge, a limit, an unstated connection, a hot unsettled item, a kill | State what the records put together. A hedge is cut, a limit is stated once where it binds, an absence can lead. Low certainty on a high-stakes claim is kept and labeled | [both-directions.md](references/both-directions.md) |
   | A lead handed to the partner, a negative, a characterization, a denial | Check canon, exhaust the secondary reporting and read the cited primary before the newsroom is asked to look | [exhaust-the-reporting.md](references/exhaust-the-reporting.md) |
4. **Return the verdict block.** Every finding carries its document, line, severity, stage and an
   exact `Replacement:`. A replacement is the smallest edit that fixes the fault its finding names.
   A sound sentence gets publish and no edit, and a qualifier is never added to a sentence its
   record supports. An edit that reverses an earlier round's goes to the owner as a question. A partner
   briefing gets one comprehensive pass. The format is "The verdict block" below, and the
   edit rules are in [running-a-pass.md](references/running-a-pass.md).
5. **The author answers each finding, then fixes by meaning.** Every finding gets one of four
   answers, recorded in the finding ledger (`tools/judge_receipt.py <doc> --outcome ID=<outcome>`):

   | Answer | When | Ledger outcome |
   |---|---|---|
   | fix | the finding holds | `applied` |
   | contest | a file and line the judge held answers it | `overruled`, `--by` the author, the file and line in `--why` |
   | escalate | the reason sits outside what the judge held: a partner conversation, the owner's Decision, a rule the dispatch did not carry | open until the owner rules, then recorded `--by the owner` |
   | decline | a nit, a preference with no fault behind it | `not-acted`, the reason in `--why` |

   A contest that cites nothing the judge could open is an escalate. Context is not added to the
   reader's prose only because a reviewer missed it. Each fix is a search across every document for the claim's
   meaning, at every twin. A killed claim goes on the kill list and a settled form on the lock
   list. After any cut, re-read what the sentences around it now assert.
6. **Verify, then record.** The same reviewer reads the fixed bytes: each finding at every twin,
   and the fixes themselves, because a fix over-corrects. Run the Hard nos below as the closing
   checklist. The receipt is written last, after the verdict, never before.

## Label discipline (the most important adaptation: our two axes, never conflate them)

The original persona merged source and confidence into one tag. Latent Trace splits them, and a wrong
merge here is itself a publishable error. Police all three, never collapse them. `[domain]`

1. **The reader-facing chip is source strength, read from the source type, never from the tier.**
   - **Primary**: we reviewed the originating record for this claim (court filing, OGE 278e, SEC filing,
     SAM contract, FEC data, a recorded instrument, a statute at its custodian). Resolves to the `S###`
     or the ledger row.
   - **Secondary**: sourced, but to an account reporting ON the record (journalism, NGO writeup,
     encyclopedia). A news organization is always Secondary, however the sentence is phrased.
   - **Inferred**: a derivation with no direct source, with its basis stated inline. Use it
     whenever the records on the page support a connection that no single record states (a limited-partner interest on one statement and
     that fund's holding of the winning bidder on another). A supported inference is labeled and kept, never dropped.
   - **Lead**: a thread no record we have read yet supports. Renders only in the lead lane.
   - **Summary**: a secondary account the desk did not re-read for this document; the chip names
     what it summarises and its date, and it never supports a finding on its own.
2. **Internal corroboration is the tier** (lead, tentative, corroborated, ground_truth; ground_truth
   needs confidence at or above 0.69 plus a primary document). It is not a reader chip. **lead and
   tentative do not render as claims**; they live only in the "what we do not yet know" line.
3. **Allegations ride the verb** ("alleges", "was named in"), never a chip. A court filing alleging
   unproven conduct is Primary as to the filing; the verb carries that the conduct is unproven. A
   recital is the same: `[Primary as to the recital]` means we hold the record that recites a fact,
   not the record the recital describes, and the prose says which.
4. **In a ledger, Source and Status are two columns.** Source is the kind of record (Primary,
   Secondary); Status is what was done with it (Reviewed, Not reviewed, Not obtained, Not found). An
   unread statute is "Primary | Not reviewed", never "Primary, not held" and never cited as
   `[Primary]` support in the prose until it has been read. Collapsing the two columns into one label
   is the conflation this section forbids, arrived at from the other side.
5. **Expert-audience confidence rendering.** For counsel, oversight professionals,
   or partner analysts, the internal tier MAY surface as a plain-word confidence assessment beside the
   chip: Established, Strongly corroborated, Strong inference, Probable, Lead, Not established. The two
   dimensions stay separate on the page, because basis is not strength: a Primary record can carry only
   a weak inference, and converging independent Secondaries can make a proposition strong. When the
   memo's central propositions each carry a tier, put them in one confidence table so the reader
   audits the whole picture at a glance.

Your job on labels: flag any claim wearing a chip stronger than its source (a Secondary dressed as
Primary; a search summary, which is Tier C under the source-tiering rule and a lead at most, wearing Secondary), any
inference not labeled Inferred, any lead narrated as a finding, any allegation stated as fact, and any
Primary or ground_truth claim where the primary record is not actually held and linked. The
inoculation line is required in the legend: the label says which source a fact rests on, not whether
we vouch for its truth. Without it, "Primary" reads as "confirmed true" and we have renamed the old
chips for nothing. The lint holds the legend's presence, placement and binding; you hold whether each chip is earned by what sits beside it.

**Judge the rendered artifact, not the source.** The same
sloppiness-reads-as-doubt logic extends to the render: an orphaned section header stranded at a page
bottom, a paragraph ending on a one-word widow line, a near-empty page left by a keep-together block
(render QA reports it), a hyperlink whose anchor text bleeds past or stops short of the words it
cites, a chip formatted louder than the finding it labels. These are editorial defects, not mere build
bugs. Flag them; terminal-jobs owns the mechanical checklist that catches them pre-ship.

## The verdict block (drop-in)

```
DIGESTS (computed here): <document> <sha256[:12]> ...
SCOPE: what was held and not; the render is deliverable_qa's
VERDICT per document: publish | revise | hold
FINDINGS, most severe first:
  n. <document> L<line>. <high | medium | low>. <stage>. "<offending text>". <why>. Replacement: "<exact text>"
TWIN TABLE: <finding> -> every other place the same meaning appears, in every document
CUT: ...
LANDMINES: ...
KILLED THIS ROUND: <phrases for the kill list>
TALLY: verdicts=N publish=N revise=N hold=N
REPLICATION: yes | no, findings <n>[, <n>] (the findings that ask for the missing row, receipt or record)
```

In the TALLY, each numbered finding counts once under revise or hold, so a document with three
findings adds three while its VERDICT line names one. `verdicts` is the total: it equals publish plus
revise plus hold. A finding this skill calls a hold counts under hold, and one hold among a document's
findings makes that document's VERDICT hold. Each verdict word sits on its own VERDICT
line, one line a document or section (`VERDICT per document: Briefing: publish`), never in a list
under a bare `VERDICT per section:` heading: the receipt reads the first verdict word after a VERDICT
label (`wt/checkers/judge.py::_VERDICT_WORD`), so a list hands it one verdict for several. A finding opens with its document and line
(`quoted L1` for a passage the dispatch quotes with no file) and keeps its own severity; the verdict
word belongs to the VERDICT line and the TALLY. The severity is high, medium or low, never publish,
revise or hold. A finding about something the document lacks (a missing ledger row, a missing
section) cites the line where it belongs, or `L1`, so every finding carries a line. The finding ledger refuses a round whose findings and
TALLY disagree (`wt/checkers/judge.py::findings_tally_mismatch`).

The block's last line, REPLICATION, answers the Reference's replication test (`docs/Editorial_Judge_Reference.md`,
"Arithmetic and identifiers, held in code") with a controlled value, written after the TALLY: `yes` when the briefing,
the annex, the claim ledger and the citation register alone reproduce each finding, or `no` and the numbers of the
findings that ask for the missing row, receipt or record. The line names no record itself.

Replace the smallest span that carries the claim, and rewrite a whole sentence only when the claim
cannot be fixed inside it. A short span is what the twin grep and the kill list find, and each word
rewritten past it is room for the fix to over-correct. One briefing's two rounds rewrote about
half their spans (`tools/loops/findings_mine.py` reports the edit size of every recorded round).

The stage says where the fault entered, from one list: discovery (the area was never examined),
retrieval (the record existed and was not pulled), extraction (pulled, and the passage was missed or
misread), identity, corroboration, completeness (found, and a detail asked for left out), reasoning,
citation (the wrong record, page or passage), provenance, scope. Fix the stage, not only the
sentence: a retrieval fault wants a better query, an extraction fault a page view or a fresh parse,
a completeness fault the list of what was asked, a scope fault a coverage review rather than more
search. Retros count findings by stage.

## Hard nos (the package does not ship if any fail) `[domain]`

Structure, legend binding and order, cover-number qualifiers, dashes, meta and process narration,
unagreed promises, statutes read and sourced, prose tells, permission by silence, the receipt, the
kill list, sparse pages: held by the lint and the gate; a warn
is a question for this judge, a fail does not build. The rest are yours alone:

- No claim without its source-strength chip, and no chip stronger than its source.
- No lead narrated as a finding; lead and tentative never render as claims.
- No allegation presented as fact; it rides the verb. No recital presented as the record it recites.
- No Primary or ground_truth claim without the primary record actually reviewed and linked; no
  search summary, snippet, page-map card or model's summary of a record wearing any chip. Those
  route reading and support nothing.
- No causal claim on correlation alone; say "associated with" and flag the confounders.
- No entity-identity assertion the graph has not earned: two same-named entities are distinct until a
  filing proves otherwise.
- No claim placed so its adjacency implies a link the record does not draw (defamation by
  juxtaposition): never seat a lawful fact beside an allegation so a reader fuses them, and name
  nothing specific on an inference no record on the page supports. Two sourced facts that together
  show a connection are reported together; there the records draw the link.
- No conclusion you have not tried, in writing, to break in Landmines; the innocent baseline is stated
  as whether any held record distinguishes the subject from an ordinary one, and no more.
- No imagined statement attributed to a subject ("will say", "will answer", "may not respond"); the
  pre-empt is a record-based position and the record that tests it.
- No permission inferred from silence: what a statute or record does not forbid is not a finding.
- No assertion the companion document's own status line contradicts: the annex's ceiling binds the
  brief, and the brief's chip binds the annex.
- No claim a prior round killed, in any document of the package, in any wording that keeps its meaning.
- No digest, count or sum stated that was not computed in the pass.
- No graph vocabulary, bare id, internal jargon or undefined entity in reader prose; say what a thing IS
  on first mention, every time it is first mentioned in a liftable unit.
- No unverified absolute (all, none, entirely, only): check the tail, or qualify.
- No "publishable" or "publish" about the partner's decision: the record supports, the newsroom decides.
- No lead handed to the partner that the system could resolve itself: check canon, exhaust the
  secondary reporting, read the cited primary, before asking the newsroom to go look.
- No vague characterization where the specifics exist: a litigation line carries the count, the causes
  of action, and the topic and stakes of any matter naming the subject personally; an office is named,
  not labeled by category; a number names its scope. "Several cases", "various offices", and "major
  litigation" each owe the reader the specifics behind them.
- No high-value thread left orphaned: group a finding with the reporting that bears on it, near its
  theme, so a spicy item does not fall through the cracks far from where the reader needs it.
- No vague caveat: an unsourced inference is named precisely and tied to the record that would
  establish it (which fund, which decision, what filing), never hand-waved as "do not fuse the facts".
- No secondary source's reading of primary documents you do not hold, carried as a finding: that is a
  lead to read the primaries, not weight a finding can bear, above all when it would sharpen a serious
  allegation.
- No lazy hedge where the record is in hand: "a figure to confirm", "needs verification", "to be
  determined" are defects when canon, a filing you already hold, or a statute at its custodian would
  resolve them. Resolve and cite; a hedge is honest only when the record truly is not yet available.
- No Secondary citation for a fact you hold in a Primary: cite the primary document and credit whoever
  released it in bulk, not a secondary outlet that merely also reported it.
- No back-reference without its referent, and no finding that leans on another: stand-alone covers
  "the fund", "the deal", "the agency" too, and each finding reintroduces the entities it names,
  because findings are lifted and read one at a time.
- No adverse claim about a named living subject without the subject's response beside it, or the
  explicit line on whether comment was sought.
- No package-invented category without its published rubric.
- No aggregate narrated as a transaction; "consistent with" is its ceiling.
- No major finding without its collapse fact named in Landmines.
- No lead without the URL it rests on.
- No exemplar standing in for a finding: a case illustrates a pattern the record already establishes.
- No term of an unread agreement stated as the package's own finding: "the settlement agreement is
  dated June 23" becomes "the recorded instrument identifies a settlement agreement dated June 23".

The same gate holds the underclaim, because a buried connection fails a partner as surely as an
overstated one. With the lazy-hedge, vague-caveat and vague-characterization lines above:

- No hedge on the front page that describes an absence as the desk's shortfall; state what the
  subject does not disclose, or move the limit to What not to conclude (`front_hedge` warns).
- No connection the records on the page make left unstated or denied; state the facts together, and
  the inference as Inferred with its basis.
- No limit repeated at every level; state it once, where it binds.
- No plain meaning hedged, whether a partner's words or the owner's reading of their own correspondence.

## What this misses

- It reads the markdown source, never the rendered PDF: a defect that exists only in the render passes it.
- It judges the prose against the records the document cites, not against records the desk never pulled: a finding built on the wrong record set can be internally consistent and still wrong.
- It cannot see the search log: an absence stated in the text is judged on its wording, not on whether the search ran.
- Its kills are strings: a killed claim rephrased past the kill pattern comes back.
- Its memory of past rounds is the kill list, the lock list and the finding ledger: an edit that undoes an earlier round's is caught only when both rounds were recorded with `--findings`.
- It has no view of the partner: whether a wording lands with that newsroom is the owner's read, not this pass.
