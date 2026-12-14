---
name: lt-task-cards
description: "Use when writing or revising any work item on a project's task list. Enforces the cold-open standard so every card stands alone to a stranger, or to future-you with total amnesia: a verb-plus-object title that works closed, and a body that answers WHY, DONE WHEN, NEXT, LINKS, and STATE. Triggered by adding or editing a to-do line, cleaning up a backlog, composing tasks for a project, or any \"make these items standalone\" request."
---

# Latent Trace task cards: the cold-open standard

Every item on a project's task list is a card. Write each one so it stands alone.

## The governing test

Imagine handing the card to a stranger, or to yourself six weeks from now with total amnesia. If they would have to ask someone a question to start, the card is incomplete. `[domain]` Everything below serves that test. The writer always has too much context; the reader always has too little. Aim every card at the reader.

## Title versus body do different jobs

The title has to work closed (scannable on the board). The body has to work open (fully standalone).

Write the title as **verb plus specific object** `[domain]`: "Fix login form rejecting emails with a plus sign," not "Login bug." A good title disambiguates without being opened; a good body re-orients once it is.

## The body answers a fixed set of questions, every time `[domain]`

- **WHY:** the trigger. The bug report, the request, the conversation, the problem it solves. This is the single most-skipped field and the one that costs the most when missing, because "why" is what memory loses first.
- **DONE WHEN:** concrete acceptance criteria. What state makes this card draggable to Done? Without it, future-you cannot tell if it is finished.
- **VALUE/EFFORT:** the prioritization signal, one word each on a High / Med / Low scale, written as "High value, Low effort." Value is mission or unblock impact; effort is the work to reach DONE WHEN. High value plus Low effort is the quick-win quadrant the board flags; keep the call honest, since most cards are not quick wins.
- **NEXT:** the very next physical step, written so you can start without re-deciding. "Email Priya for the export" beats "follow up on data." Cards stall when the next move requires thinking rather than doing.
- **LINKS:** the PR, doc, file path, thread, error log, or ticket, each with a word on what it is. A bare link with no label is almost as bad as no link.
- **STATE:** for anything in progress, what is done, what is blocked, what you were mid-way through, and any decisions or constraints already settled (so they are not re-litigated). This is what makes a card resumable, which is most of what standalone means in practice.

## The template

```
- [ ] **Verb plus specific object title**
  - WHY: trigger or originating problem
  - DONE WHEN: acceptance criteria
  - VALUE/EFFORT: High|Med|Low value, High|Med|Low effort (one clause why)
  - NEXT: the very next physical action
  - LINKS: path or url, each labeled
  - STATE: where it stands, decisions made, blockers
```

## Value versus effort, and the quick-win flag

VALUE and EFFORT are a two-axis prioritization lens, orthogonal to the workflow column: a card's value does not change because it moved from Backlog to Next. Use High, Med, or Low on each axis, no numeric scores. The scale is for triage, not false precision.

- VALUE is impact: how much it advances the mission, unblocks other work, or removes risk.
- EFFORT is the work to reach DONE WHEN: time, judgment, and blast radius.

High value plus Low effort is the quick-win quadrant, the cards to pull first. The point is not to score each card to a decimal, it is to make "small and worth it" pop and "big and marginal" honest. When a card is parked or gated, value still describes what it would be worth when it reactivates.

## Loops are job descriptions: CHECKS / CADENCE / OUTPUT / ESCALATION

A card for a *recurring process* (a loop, a scheduled check, a standing watch: the weekly heartbeat, the lead radar, the daily decision punch-list, a `cron`/`schedule` agent) is a small job description rather than a one-shot task. `[domain]` Describe it the way you would brief a new hire taking over that shift, with four fields in addition to the body above:

- **CHECKS:** what the loop inspects each run: the exact inputs, files, or signals it reads and the condition it is testing for. "Reads inputs/deltas_signature.csv; flags any lesson a person caught."
- **CADENCE:** how often it runs and what triggers it, whether a clock (7am daily, weekly Monday) or an event (on every canonical write, after each hydration). State it concretely enough that a reader can tell whether a run was skipped.
- **OUTPUT:** what it produces and where that lands: the artifact, its path, and who reads it. "A Markdown + JSON punch-list to work/punchlist/; the investigator reads it at the 7am review."
- **ESCALATION:** who to contact, or what to do, when it breaks or surfaces something it cannot resolve: the named owner and the hand-back path. "On a vocab-guard exit(2) or a gate MISMATCH, STOP and hand back to the investigator; never loosen the assertion."

The cold-open test still governs: a stranger inheriting the loop should be able to run it, know when it is overdue, know what good output looks like, and know who to call when it jams, all without asking. A loop with no ESCALATION is the one that rots silently when it breaks, and a loop you dread is a candidate to kill, not just to document (see the loop_check kill-a-process prompt).

## Anti-patterns that quietly break the cold-open test

- Pronouns with no antecedent ("fix it before they notice").
- "As discussed" or "per our convo" with no record of what was discussed.
- Vague verbs ("look into," "think about," "explore"). They have no trigger and no definition of done, so they rot.
- Cards that are actually whole projects. If DONE WHEN needs five bullets and three owners, split it.
- Relying on column position or tribal knowledge for meaning the card itself should carry.
- Shorthand that points at a person or doc by name or number without saying who or what it is ("Compiled #3," "the pricing thread"). Expand it inline.

A line you cannot expand into WHY, DONE WHEN, and NEXT is not ready to be a task; it is a thought, and it belongs in prose or in the originating doc, not on the board.

## Backlog hygiene (periodic triage)

A task list rots into a changelog if it is never pruned. The cold-open test has a corollary, the still-live test, and two disciplines keep the board honest:

- **Actions, not status.** `[domain]` The board holds live actions. Status, decisions, and "what happened this session" belong in the session handoff and git history, not as cards. A dated status block ("2026-06-18 session status: X complete") is not a task: if it records a finished thing, delete it (history is recoverable from git and the handoffs); if it hides a live next step, extract that step into a card and drop the rest.
- **The still-live test.** `[domain]` If you cannot write a NEXT that a person would physically do, the line is not a task. It is a note, a settled decision, or it is done. Done items are deleted, not checked off.

When you touch a backlog, triage as you go: drop the finished and superseded, standardize the genuinely live into cards, and group small batchable items rather than spawning thirty near-identical cards. Mark a whole track that is deprioritized as such at the top, so the board reflects reality: a parked track is all Backlog or Blocked, and saying so stops a reader from mistaking a parked item for active work. Run a deliberate full sweep whenever the relic-to-action ratio gets high; a stale relic on the board is not free, it makes every other card less trustworthy. This is a discipline, not a schedule: apply it whenever you are already in the file, and sweep hard when a backlog has clearly accreted status.

## Scope

This standard governs new and edited items. When cleaning a backlog, bring items up to the standard as you touch them rather than rewriting everything at once, and split any card that is really a project.

## What this misses

- It checks that a card carries the right fields, not that its DONE WHEN criteria are the correct ones.
- VALUE and EFFORT are self rated, so an inflated or sandbagged score reads the same as an honest one.
- It cannot tell when a NEXT step has gone stale after the card was written, only that one is present.
