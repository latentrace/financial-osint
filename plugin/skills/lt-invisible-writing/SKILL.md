---
name: lt-invisible-writing
description: "Use whenever you are writing or editing prose a human will read: articles, reports, ledes, profiles, summaries, retros, emails, notes, documentation. Strips the patterns that mark text as AI-generated. Trigger this even when the user does not say \"make it sound human\" or \"remove AI tells\". Apply it to any drafting or revision of prose by default. Do not apply it to code, data, structured CSV output, or direct quotations."
---

# Invisible Writing

Good writing is invisible. If a reader notices the style, the style is competing
with the content. AI patterns are noticeable, and noticeable patterns break trust.

The goal is prose that reads as if a careful person wrote it: concrete, plain,
front-loaded with the actual point.

No single word convicts a passage. The tell is density: a cluster of these
features in one place, and the fact that they travel together. Swapping the
flagged words while keeping the sentence shapes changes nothing. The structural
patterns lower down matter more than the word lists above them.

## Banned words

Delete or replace these. They signal machine-generated text.

| Word | Use instead |
|------|-------------|
| delve | explore, examine, look at |
| realm | area, field |
| tapestry | (delete entirely) |
| landscape | situation, environment |
| leverage | use |
| robust | strong, reliable |
| seamless | smooth, easy |
| comprehensive | full, complete |
| transformative | changed, improved |
| innovative | (describe what is actually new) |
| showcase | show |
| underscore | stress, show |
| nuanced | (state the actual distinction) |
| multifaceted | (name the parts, or cut) |
| intricate | detailed, complicated |
| pivotal | important, central |
| crucial / vital | needed (often just delete) |
| foster | build, encourage |
| boasts | has |
| testament | (state what it shows) |

No em dashes nor en dashes; colons should be rare. Use a comma, a period, parentheses, or restructure the sentence.

## Banned phrases

**Throat-clearing** (delete entirely, start with the point):
- "It's important to note that..."
- "In today's [X] landscape..."
- "Let's dive into..."
- "Without further ado..."
- "In this article, we will..."
- "It's worth mentioning that..."

**Faux-insight setups** (delete the setup, keep the claim if it's true):
- "What nobody tells you is..."
- "The part everyone misses..."
- "Here's what most people get wrong..."
- "The secret is..." / "The real reason..."

**False enthusiasm** (delete):
- "This is a game-changer"
- "...and that's a good thing!"
- "Here's the thing:"
- "...and that's okay!"
- "...and I'm here for it"

**Corporate filler** (cut or replace):
- "Moving forward..." / "Going forward..."
- "At this point in time..." (use: now)
- "Due to the fact that..." (use: because)
- "In order to..." (use: to)

**Hedged-stance tics** (state the position directly):
- "I keep coming back to..." (use: state the position)
- "...carries weight" (use: say who trusts it and why)
- "where I land" / "that's where I land" (use: my position is)
- "deserves" for topics or conversations ("deserves its own session"): use needs, gets or warrants, and ration it to one per piece

## Quick substitutions

| Instead of | Write |
|------------|-------|
| utilize | use |
| facilitate | help |
| implement | build, add, create |
| functionality | feature |
| methodology | method |
| a large number of | many |
| has the ability to | can |

## Before and after

The fix is almost always the same move: cut the abstraction, state the fact.

**Slop:** "In today's rapidly evolving media landscape, it's crucial to understand
the multifaceted nature of AI tools. Let's delve into how these robust solutions
can help journalists leverage cutting-edge technology."
**Human:** "AI tools do three things well: drafting, research, and analysis.
Here's when to use each."

**Slop (news lede):** "The city council meeting was a comprehensive and
transformative discussion that fundamentally addressed key issues affecting
residents in a meaningful way."
**Human:** "The city council voted 5-2 Tuesday to raise property taxes by 3
percent."

## Sentence patterns

**Negation / contrastive framing.** "It's not X, it's Y." "Not just a tool, but a
partner." The structure fakes nuance: it argues against a framing no one proposed,
then presents the replacement as a finding. State the positive claim and make its
case.
- Slop: "This isn't a feature, it's a philosophy."
- Human: "The feature enforces a single rule, that every change can be undone."

Searching a draft for "not just" and "isn't" surfaces most cases fast. Cutting the
negation and keeping the second half almost always reads stronger.

**Mannered prose.** Metaphor and flourish in place of a direct statement: "a dial worth
turning" for "a parameter worth varying," "earns its keep" for "still matters," a claim
that is "load-bearing" or "does the work," a fix called "the move." These phrases display
the writer and bring in connotations nobody chose. When a literal phrase is available,
use it.

**Triplets.** The rule of three is a real device, but a third item added for rhythm
rather than meaning is a tell. Watch for triads of adjectives ("fast, clean, and
reliable") and the negation-plus-triplet combo, the strongest version of both. If
the third item is vaguer or weaker than the first two, cut it or make it specific.

**Cadence.** AI prose runs at a fixed tempo: sentences clustered at one length, the
same connectors ("moreover," "furthermore," "consequently") opening one paragraph
after another. Human writing is lumpy. Put a four-word sentence next to a thirty-word
one. Vary how sentences open; if three in a row start the same way, rewrite two.

**Form mirrors content.** Length and punctuation are tools, not rules to apply
mechanically. A long sentence is earned when its shape enacts its content, a chain of
causes or an accumulation read as one unbroken line. Don't reflexively split it,
since splitting can kill both the effect and the length variety the cadence needs.
For emphasis, a period isolates a line and lets it stand alone, but the emphasis has
to land on something. The tell is the manufactured fragment that carries no new
content ("That's it. That's the whole thing." "Simple as that."), especially the
same move repeated for rhythm. Earned when the isolated line is the point; slop when
it only performs having one.

## Dense sentences

Clark, Martin and Mahowald (arXiv 2610.29162, 2026) compared nine frontier and
near-frontier models with human writers. All nine gave more things the
verbs of people and used more rare word pairs, and in conversation most also wrote longer
reaches between a word and the word it depends on, more stacked nouns, and more clauses
with "that" left out. Each choice saves the writer a word and costs the reader a second pass.

**Dense:** "The payment, which the invoice the fund's lawyer Jane Doe filed in March dates
to June 3, cleared two days before the vote, and the timing raises a board approval
disclosure question."
**Plain:** "Jane Doe, the fund's lawyer, filed an invoice in March that dates the payment
to June 3. The payment cleared two days before the board voted. The open question is
whether the board knew of the payment when it voted."

Four changes made the second version. The subject sits beside its verb, and the clause
that stood between them is now a sentence of its own, placed first. The people who acted
are the subjects (Jane Doe filed, the board voted). A record can say, show, list or date,
but when a date, a gap, a pattern or a finding takes a person's verb (the timing raises,
the dates sharpen), name who did it or state the fact. The noun stack is unpacked from the
right, with its small words put back. And "that" is back in front of the clause it opens.

Writers pack hardest under a length limit. When the desk cut one briefing's front from 1,760
words to 317 across three versions, the share of its sentences over 30 words rose from one in
ten to one in two. To shorten a draft, drop whole points and leave the remaining sentences as
plain as they were.

## Habits above the sentence

- **Announcing significance instead of stating fact.** AI says what something
  "represents," "reflects," "underscores," or "stands as a testament to." Replace the
  abstraction with what happened: "The vote reflects rising tension" becomes "The vote
  was 5-2, down from unanimous a year ago."
- **Weasel attribution.** "Experts agree," "studies show," "research suggests,"
  "it's widely believed." Name the source and link it, or drop the claim to what you
  can actually support.
- **Synonym cycling.** The model renames one thing every time it recurs, to dodge
  repetition: the tool becomes the solution, then the platform, then the offering.
  Pick one name and repeat it; a plain repeated noun reads as more human than elegant
  variation.
- **Glossing the obvious.** The appositive no one needed: "Tokyo, the capital of
  Japan, is a busy city." Cut the gloss and trust the reader.
- **Relentless positivity.** Refusing to judge reads as machine-made, since most
  subjects are partly bad. Say what does not work.
- **Hedging.** A hedge is a qualifier the evidence did not ask for: "appears to," "may
  have," "possibly," "it is possible that," "the records do not establish." Current
  models add them by default, most of all where a connection takes judgment to see, and
  the result reads as evasive and is often less accurate than a plain statement. When the
  evidence supports a statement, make it. When two facts together show a connection, put
  them side by side and let them stand, which is often stronger than any verdict. Where a
  real limit remains, state it once, as a fact about the thing it limits ("the meeting\'s
  date has not been matched to the travel records"), and not as a mood spread across every
  sentence.
- **The answer that takes no side.** Asked a question, AI lays out both sides and stops. In a
  2026 trial (arXiv 2603.18161), two in three essays written with heavy use of a model took no
  side on the question asked, against two in five written without one. When the evidence
  supports an answer, give it first and the support after. When it does not, say which fact
  would settle it.
- **The invented exemplar.** With no evidence on hand, AI conjures a person, often
  with a stock name ("Sarah Chen"). Use a real example or none.
- **The tidy bow.** A closing paragraph that restates the body and gestures at
  importance ("Ultimately, X represents..."). End on the last real point or a
  concrete detail. Stop early.

## State the material, don't rate it

Several of the patterns above share one root. Don't editorialize. AI tells the
reader how to feel about the content (this is significant, this is the same, this
matters, this is intense) instead of presenting the content and letting the reader
feel it. Four habits, one cause.

**Match the word to the evidence.** Take the accurate word over the inflated one:
*smooth* over *seamless*, *improved* over *transformative*, *most* over *all* when some
are missing. The same rule runs upward. Where the evidence shows the same thing, write
*same*, and where it shows *all*, write *all*; a weaker word than the evidence supports
is as inaccurate as a stronger one. Where you have a hard fact, state it and cut the
adjective that rates it. "40%" outperforms "an impressive 40%"; the number was
already doing the work.

**Reserve intensity.** Vivid verbs and sharp phrasing are emphasis, and emphasis
works only by contrast. Let setup, context, and transitions sit flat so the one or
two load-bearing sentences land. Prose where every sentence pushes reads as
machine-made, because the model makes everything equally vivid and equally important.

**Ration the distilled lines.** One aphorism or summary insight lands; three in a
piece cancel each other. Keep the strongest and cut the rest.

**Define, don't assert.** Replace "X is critical / foundational / essential" with the
concrete content of X folded into the sentence. Not "governance was essential," but
"..., which meant access controls, audit logs, and sign-off at each stage." Show what
the thing consists of and let its importance be inferred.

## Conversational tics

In chat prose especially, these mark the writer as a model:
- Intensifiers that add nothing: "genuinely," "honestly," "actually," "really." Delete.
- Stock hedges and connectives: "Here's the thing," "That said," "To be clear,"
  "It's worth noting," "I should mention."
- Warm openers before the answer: "Great question," "I'd be happy to," "I appreciate
  you...". Open with the answer.
- Meta-commentary about the conversation or about the writing itself. Just do the thing.
- Reach-words: "unpack," "tease apart," "sit with," "lands," "dive in." Use the plain verb.

## Working above the sentence

**Count the scaffold, not the instance.** A single reversal, triplet, or significance
line is fine. The tell is the same structure repeating: the same opener shape three
paragraphs running, the same "not X, but Y" move at every turn. Search the draft for a
repeated structure, not only for flagged words, and thin it.

**Find the spine.** Look for the idea the writer keeps circling and connect its
appearances, so a motif raised early pays off late.

**When rewording keeps failing, the idea is wrong.** If a sentence resists several
honest rewrites, the problem is usually the thought, not the prose. The point hasn't
been worked out yet. Stop polishing and ask what the sentence is actually for; the fix
is often a fact or a meaning the draft never stated.

## Self-check before shipping prose

- Does the first sentence state the actual point, or clear its throat?
- Any word from the banned list, or any em dash?
- Could a concrete fact replace an abstract claim (the vote count for "addressed key
  issues")?
- Read it aloud: does any phrase sound like a press release? Cut it.
- Any negation framing ("not X, it's Y")? State the positive directly.
- Do sentence lengths vary, or run at one tempo?
- Is each subject beside its verb, and is it whoever acted? Any stack of three nouns, or a
  clause missing its "that"? Unpack it.
- Does it end on a real point, or a summary bow?
- Am I stating the material, or rating it? Cut the rating.
- Have I left the writer's fingerprints and cut only the machine patterns?
- Does any sentence hedge a fact the evidence supports, or leave unstated a connection the
  facts on the page show? State it.
- Is the text someone else's? Change what they asked for, keep their conclusion and their
  words, and list the rest for them.
- In the Latent Trace repo, `python3 tools/prose_scan.py <file>` counts hedges, negation
  reveals, colon reveals, mannered phrases and banned words; report the count before and
  after a pass.

## Don't over-correct

The fix is the underlying habit, not mechanical avoidance. The rule of three and
most flagged words are ordinary tools; the Declaration of Independence ends on a
triplet. Prose that nervously breaks every symmetry and refuses every strong word
becomes its own kind of tell. Write concretely, commit to claims, and let the
rhythm stay uneven. The patterns fall away as a side effect.

Two failure modes belong to the editing pass itself. **Over-trimming into
abruptness.** Front-loading and cutting connectives are right by default, but pushed
to the limit they leave prose clipped and cold, with no runway to carry the reader.
When a line reads as abrupt, the fix is usually a stronger verb or a clause that
carries motion, not another deletion. **Sanding off fingerprints.** The tells in this
document are patterns common across machine text. A fingerprint is a construction a
particular writer reaches for that a default model would not. Cut the tells; keep the
fingerprints, even slightly awkward ones, since they are the human signal the pass
exists to protect. The check is whether a generic model would produce this line by
default. If yes and it is smooth, suspect it. If it is particular and a little against
the grain, it is probably voice.

## Editing someone else's text

Abdulhai and colleagues (arXiv 2603.18161, 2026) had three models revise 86 student essays and
set the results beside the students' own revisions. The students changed a little, in
different directions. The models changed far more and moved the essays in one common
direction, and they still changed the meaning when the prompt asked only for minimal edits or
for grammar. They rewrote conclusions, cut drawbacks the writer had named, took out "I" and
the writer's own examples, and added adjectives and words of feeling.

When the text is another person's, change what the writer asked to have changed.

- **Do the edit that was asked.** A request for spelling and grammar gets spelling and
  grammar. The word lists and patterns in this file govern your own drafts, and a style pass
  the writer asked for. In a narrower edit the writer's word stays, flagged or not, and so
  does the dash.
- **Keep the conclusion at its strength.** A firm no stays a firm no. A "while" clause, the
  other side's case or a balanced last line changes what the piece says.
- **Keep the writer in it.** First person, the anecdote, the blunt word and the short
  fragment are theirs. Do not soften a criticism or add praise.
- **List the rest after the text.** Anything else you would change goes to the writer as a
  list, and the writer decides. The same list names any change the edit made to the meaning,
  such as a claim made stronger or weaker, or a caveat or an example dropped.

## What this misses

- It cannot verify whether a claim is true, only whether the prose sounds machine made.
- It reads a draft in isolation, so it cannot catch a fact an edit accidentally changes.
- It cannot judge whether cutting connectives makes a technical passage harder to follow.
- It cannot tell a flagged word inside a direct quotation from one it should cut.
