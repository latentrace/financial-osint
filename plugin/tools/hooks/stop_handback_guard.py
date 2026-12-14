#!/usr/bin/env python3
"""Latent Trace Stop hook, second check: stop once a turn whose reply hands the user work that the
session could do, or calls a job done while machine work waits on the user.

A machine task the session can do is the session's to finish. The stanza half is the close-out's
open-item check; this half reads the conversation, which no close-out sees.

Chained from stop_commit_claim_guard.py::main, so the settings file does not change. Contract as
there: decide_text() is pure and returns (0, "") to allow the stop or (2, message) to block it, the
message going to the model. It fires at most once a turn (the caller drops it when stop_hook_active),
and any error allows the stop. A false positive costs one extra pass; the message tells the model to
stop again unchanged when the user asked how to do the thing or the task is the user's.

What fires: a hand-off phrase ("waiting on you", "for you to run", "you'll need to apply", "once you
merge", "on your end", "action items for you", "the maintainer runs ...") in a sentence that names no reason only
the user can meet (REASON: canon, outbound words, money, publishing, a credential, a legal step, an
editorial call, a protected path, an account admin setting, the user's own identity, device or
presence). A negation in the three words before the phrase ("nothing is waiting on you") does not
fire; "I can't run it here, so it waits on you" does. Fenced code, block quotes and phrases inside
double quotes are not read.
"""
import re

HANDOFF = [re.compile(p, re.I) for p in [
    r"\b(?:waiting|waits|wait)\s+(?:on|for)\s+(?:you|your|the maintainer)\b",
    r"\b(?:over\s+to\s+you|ball\s+is\s+in\s+your\s+court)\b",
    r"\bhand(?:ing|ed|s)?\s+(?:it\s+|this\s+|that\s+|them\s+)?(?:back\s+)?(?:over\s+)?to\s+(?:you|the maintainer)\b",
    r"\bon\s+your\s+(?:end|side|plate)\b",
    r"\b(?:your|the maintainer's)\s+(?:action|actions|turn|move|to-?dos?)\b",
    r"\baction(?:\s+items?)?\s+(?:for|on)\s+(?:you|the maintainer)\b",
    r"\b(?:for|to)\s+(?:you|the maintainer)\s+to\s+(?:run|do|apply|merge|launch|paste|copy|install|push|commit|start|"
    r"upload|download|move|add|fix|update|execute|re-?run|open|create|delete|set|enable|configure|check)\b",
    r"\byou(?:'ll|\s+will|\s+would)?\s+(?:need|have)\s+to\s+(?:run|apply|merge|launch|paste|copy|install|push|"
    r"commit|start|upload|download|move|add|fix|update|execute|re-?run|open|create|delete|set|enable|configure)\b",
    r"\byou\s+(?:can|could|should|may\s+want\s+to)\s+(?:now\s+)?(?:run|apply|merge|launch|paste|install|push|"
    r"commit|re-?run|execute)\b",
    r"\bonce\s+you(?:'ve|\s+have)?\s+(?:run|ran|merged?|applied|apply|launch(?:ed)?|paste[ds]?|install(?:ed)?|"
    r"push(?:ed)?|start(?:ed)?|upload(?:ed)?)\b",
    r"\b(?:needs|requires|pending|awaiting|awaits)\s+(?:you\b|your\b|the maintainer\b)",
    r"\b(?:left|remaining|open|outstanding)\s+(?:items?\s+|tasks?\s+|steps?\s+|work\s+)?(?:for|on|with)\s+(?:you|the maintainer)\b",
    r"\bthe maintainer\s+(?:runs?|applies|merges?|launch(?:es)?|pastes?|copies|installs?|push(?:es)?|commits?|starts?|"
    r"uploads?)\b",
    r"\bwhen(?:ever)?\s+you\s+(?:get\s+a\s+chance|have\s+a\s+(?:minute|moment|sec(?:ond)?))\b",
]]

REASON = re.compile(
    r"\b(?:canon(?:ical)?|adjudicat\w*|kickoff"                                  # canon
    r"|outbound|send(?:ing|s)?|sent|e-?mail\w*|partner\w*|senators?|submi(?:t|ts|tted|ssions?)"
    r"|spend\w*|costs?|pay(?:s|ing|ment)?|paid|fees?|billing|purchase\w*|prices?"  # money
    r"|publish\w*|release[sd]?"
    r"|secrets?|credentials?|api\s+keys?|passwords?|rotat\w+|2fa|two-factor|identity|signatures?|login|log\s+in"
    r"|legal|terms\s+of\s+(?:service|use)|lawyer|counsel"
    r"|editorial|lead\s+with|leads\s+with|page\s+one|headline"
    r"|deny|denied|permission\w*|protected|root\s+of\s+trust|tools/hooks|settings\.json"
    r"|admin\w*"
    r"|your\s+(?:computer|machine|phone|device|inbox)"
    r")\b", re.I)

NEGATION = re.compile(r"\b(?:no|not|nothing|none|never|without|neither|nor)\b|n't\b", re.I)
# a phrase in double quotes is mentioned, not asserted: the user's own words, or the hook's
_QUOTED = re.compile(r"\"[^\"\n]{0,300}\"|“[^”\n]{0,300}”")
_BOUND = re.compile(r"[.!?]+(?=\s|$)|\n")
_FENCE = re.compile(r"^\s*(```|~~~)")

MESSAGE = (
    "Stop guard (hand-back): this reply hands the user work (matched: \"%s\"), and that sentence names "
    "no reason only the user can meet. Machine work belongs to the session: if you can do it here, do it "
    "now and report the result; if another session must (the local checkout, a later job), say which and "
    "name its brief, and do not present it as waiting on the user. The user holds a task only for risk or "
    "for a capability no session has: a canon write or adjudication, words sent to a person, money, "
    "publishing, a credential, a legal step, an editorial call, a deny-protected path, an account admin "
    "setting, or the user's own identity, device or presence. A job with machine work left is not done, "
    "so do not call it done. If the user asked how to do this themselves, or the task is one of those, "
    "stop again unchanged. (Fires once per turn.)")


def readable(text):
    """The reply without fenced code blocks, block-quote lines or double-quoted phrases: what the session
    itself asserts."""
    out, fenced = [], False
    for line in (text or "").split("\n"):
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith(">"):
            continue
        out.append(_QUOTED.sub("QUOTE", line))
    return "\n".join(out)


def _sentence(text, m):
    pre = text[:m.start()]
    lb = 0
    for b in _BOUND.finditer(pre):
        lb = b.end()
    nb = _BOUND.search(text[m.end():])
    rb = m.end() + nb.start() if nb else len(text)
    return text[lb:m.start()], text[lb:rb]


def hit(text):
    """The first hand-off phrase whose sentence names no reason and is not negated, else None."""
    body = readable(text)
    for rx in HANDOFF:
        for m in rx.finditer(body):
            before, sentence = _sentence(body, m)
            if NEGATION.search(" ".join(before.split()[-3:])):
                continue
            if REASON.search(sentence):
                continue
            return m.group(0)
    return None


def decide_text(text):
    """Pure. (0, "") allows the stop; (2, message) blocks it once."""
    h = hit(text)
    if not h:
        return 0, ""
    return 2, MESSAGE % h.replace("\n", " ").strip()[:60]
