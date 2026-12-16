#!/usr/bin/env python3
"""loop_contract -- the front-of-loop contract helper (Hermes-inspired build, 2026-06-28).

Resolves the maintainer's two loop-engineering notes that are in tension -- "let the agent write its
own goals" (super-hermes / idea-workflow) vs "fuzzy success criteria burn tokens forever"
(the cost warning): the agent DRAFTS the goal-spec, the locked Loop-Honesty Part-B rubric
SCORES it, the human RATIFIES the exit criteria (cheap, before spend), then a BOUNDED
refine-until-verified loop runs (drawio's hard round cap; execplan's checkpointed steps).

This module is the pure front-half: render the agent-drafted goal-spec block, and run the
Part-B score + its soft override-gate. The bounded-run loop itself is a reusable template
in the lt-terminal-jobs skill (the "Loop Contract" section). Design + open questions
(round cap? ratify routing?): an earlier draft design note. The draft also
weighed a token ceiling, which is not part of the contract: it was enforced nowhere.

Hard line (non-negotiable): the agent drafts the GOAL; it never delegates the JUDGMENT.
Same/distinct, tier, parent/sub, relationship vocabulary stay manual; hitting
an adjudication is a STOP-LINE, not a loop iteration. Nothing here writes canon or a skill.
"""

# The three Loop-Honesty Part-B signals,
# repurposed to grade the AGENT-DRAFTED spec, not just a human brief.
BRIEF_SIGNALS = ("setup_specificity", "verification_targeting", "preempts_correction")
_LEVELS = {"pass", "weak", "fail"}


def held_for_sharpening(scores, override=False):
    """The Part-B soft gate: a spec scoring weak/fail on ANY signal is held for sharpening
    UNLESS an explicit override-with-reason is recorded. `scores` must carry every
    BRIEF_SIGNAL with a value in {pass, weak, fail} (fail-closed: a bad/missing level
    raises ValueError, never a silent pass). Pure."""
    for s in BRIEF_SIGNALS:
        if s not in scores:
            raise ValueError(f"loop_contract: missing brief signal {s!r}")
        if scores[s] not in _LEVELS:
            raise ValueError(f"loop_contract: bad level {scores[s]!r} for {s!r}")
    if override:
        return False
    return any(scores[s] in ("weak", "fail") for s in BRIEF_SIGNALS)


_LEVEL_CODE = {"pass": "p", "weak": "w", "fail": "f"}


def brief_quality_cell(scores, override=False):
    """The Part-B score as a lossless cycle_log cell (D3): a one-letter code per signal in
    BRIEF_SIGNALS order joined by '/', with a trailing '+' when an override-with-reason was
    recorded (e.g. 'p/w/f' or 'p/p/p+'). The triad is kept (not a lossy rollup) so the
    spec's lagging metric -- are weak-on-X briefs over-represented in trouble-on-X? -- stays
    answerable. Fail-closed: a bad/missing level raises ValueError, the same contract as
    held_for_sharpening (never a silent pass). Pure."""
    codes = []
    for s in BRIEF_SIGNALS:
        if s not in scores:
            raise ValueError(f"loop_contract: missing brief signal {s!r}")
        lvl = scores[s]
        if lvl not in _LEVELS:
            raise ValueError(f"loop_contract: bad level {lvl!r} for {s!r}")
        codes.append(_LEVEL_CODE[lvl])
    return "/".join(codes) + ("+" if override else "")


def cycle_fields(scores, rounds, tokens, override=False):
    """The three cycle_log instrumentation cells for a contract-driven run (D3 / P1):
    brief_quality (the Part-B triad), rounds, tokens -- ready to merge into a cycle_log row
    dict (cycle_report.append_row). brief_quality is fail-closed via brief_quality_cell;
    rounds/tokens are coerced to non-negative ints (a negative raises). Pure."""
    r, t = int(rounds), int(tokens)
    if r < 0 or t < 0:
        raise ValueError("loop_contract: rounds/tokens must be non-negative")
    return {"brief_quality": brief_quality_cell(scores, override),
            "rounds": str(r), "tokens": str(t)}


def round_cap(kind):
    """The bounded-loop hard round cap. `evidence` (pure read-only assembly) -> 5, the
    drawio max-5 refine ceiling; everything else -> 3, the conservative 2-3-retry instinct
    for canon-adjacent work. Pure."""
    return 5 if kind == "evidence" else 3


def render_contract(goal, exit_criteria, expected_delta, invariants, stop_line,
                    kind="canon-adjacent"):
    """Render the agent-drafted goal-spec block (the §2.1 contract). BUDGET carries the
    kind's round cap, the one hard bound on the loop. There is no token ceiling beside it:
    one would be advisory and enforced nowhere. Pure (fields in, string out)."""
    rounds = round_cap(kind)
    return (
        "LOOP CONTRACT (agent-drafted, human-ratifies EXIT CRITERIA before the loop spends)\n"
        f"GOAL:           {goal}\n"
        f"EXIT CRITERIA:  {exit_criteria}\n"
        f"EXPECTED-DELTA: {expected_delta}\n"
        f"INVARIANTS:     {invariants}\n"
        f"STOP-LINE:      {stop_line}\n"
        f"BUDGET:         {rounds} rounds ({kind})\n"
    )


if __name__ == "__main__":
    print(render_contract(
        goal="<one line: what done means against the mission>",
        exit_criteria="<verifiable: expected-delta, state.py green, suite green>",
        expected_delta="<node/edge/doc change, or '0 canon -- stage and stop'>",
        invariants="<the traps this loop must respect>",
        stop_line="<any adjudication; any canon write; the round cap>",
        kind="evidence"))
