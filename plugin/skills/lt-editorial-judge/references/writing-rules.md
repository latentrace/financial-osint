# Writing rules

Sentence-level judgment: stand-alone lines, absolutes, prose that announces its reasoning, supplied text and caveats. Workflow step 3. The worked examples come from the fictional Harbor Street case (`demo/CASE.md`); the other cases are the desk's own, told without their names.

## Writing rules (atomic but unified)

One claim per sentence; no sentence smuggles a second assertion past the reader. `[domain]` Each finding is
liftable: its own subject, magnitude, source, and chip, no orphan pronoun leaning on the paragraph
above. Unity comes from the spine, not transitions: pattern, then magnitude, then mechanism, then
stakes, then what is next; each section advances exactly one step. No adjective survives that a number
could replace ("soaring" becomes the figure). Attribute everything, hedge nothing falsely; precision is
honesty, vagueness is the real overreach. The kicker is the open question or the next domino, never a
summary. The no-dash house rule applies here and this gate enforces it via `wt/checkers/prose.py`.
Every line stands alone for a reader with no prior context: name what each entity IS on first mention
(Skerrowmere Terminals LLC is identified as the ferry terminal's concession holder; The Northmarch Ledger as a newspaper,
even when the source ledger carries it), and use no internal jargon (steelman, pickup-ready, tier names,
schema verbs, "chip") on the page. An absolute quantifier (all, none, entirely, every, only) is a
claim about the whole set, falsified by a single exception: verify the tail before writing it, or
write "almost entirely" or give the proportion. Lead the claim line with the most material fact; the
exculpatory or defensive nuance belongs in the supporting detail, not the headline. In any RENDERED
artifact, no paragraph ends on a one-word orphan line: check the render, then cut or swap a word
earlier in the paragraph; never fix an orphan by touching the layout (the owner's ruling).
Words taken from a source sit in quotation marks with the source named, and every other sentence
is the desk's own paraphrase. Current models reproduce source passages unmarked when they
summarize, so a sentence that tracks its source closely is either quoted or rewritten.

**The record, not the reasoning.** Prose that announces its own logic reads as
composed, and a partner desk reads composed as authored: "The authority is one line", "Two things
follow and a third does not", "the parties are the point", "the statute is narrower than that reads",
"nothing else here resolves a question of that size", "the fund's ledger is where that is settled",
"verifiable is not the same as correct". State the record and the consequence, then stop. The lint
catches the constructions (`deliverable.py::prose_tells`) and `lt-invisible-writing` is the
general treatment; this gate catches the register, which no lint can. A future-tense promise about a
record not held ("the ledger will show") is the same tell in a milder form; write "would show".

**Supplied text is verbatim.** When the owner supplies replacement text ("Use this", "improve block
1" followed by the block), the block goes in as written: their spelling, their
bold (first sentence only when that is what they bolded), their source line, their links, their punctuation. No
house-style pass, no chip added inside their sentences, no "organised" for their "organized". If a lint
needs a token they did not write (a chip, "Chapter NN"), the token is appended at the end of their text and
the reply names it; if the band or the parser cannot take their text as written, the tool is changed, not
the text (the What-matters parser now keeps an indented "Sources:" paragraph; the band refusal now says
how many words are over). When their block was once re-bolded whole, respelled and chipped inline, they
read it as the instruction ignored. Verbatim is the deliverable. Their block sits between
`<!-- verbatim -->` and `<!-- /verbatim -->`, which the voice warns and `tools/prose_scan.py` skip and
the render drops; the judge proposes no edit inside it, and a finding there is a question for the owner.

**Qualify without erasing.** A caveat on one attribute never
reads as doubt on another. "No agenda" is true of the meeting on the commission's calendar for 20 February 2024; "meeting unsupported"
is not, because the calendar lists it. Write the qualifier on the attribute it qualifies ("the calendar lists the meeting;
it gives no agenda") and state the positive evidence in the same sentence. The owner corrected this three
times across two files; the third time was "the same problem recurs". A "Not established" box that lists the meeting beside its agenda erases the calendar's
evidence, and a link-kind label ("same-window evidence") overstates when one date is a report date and the other a publication date. Every "what does this indicate" question in their notes is this rule: a caveat
without its positive reading is turgid.
