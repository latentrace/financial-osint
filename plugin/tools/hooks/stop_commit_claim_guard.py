#!/usr/bin/env python3
"""Latent Trace Stop hook: block a turn that ASSERTS commit/working-tree state from
memory without a git check that turn. Deterministic backstop under the
rule "never assert commit state from memory".

Contract (Claude Code Stop hook):
  stdin  JSON: {transcript_path, stop_hook_active, session_id, cwd, ...}
  exit 0 = allow the stop (normal); exit 2 = BLOCK the stop, stderr is fed to the
  model and the agent continues. `stop_hook_active` is true when the agent is
  already continuing because THIS hook blocked last time -> we MUST allow then, or
  we loop forever. FAIL-OPEN: any error exits 0 (a guard defect never wedges a turn).

What it blocks: the final assistant turn asserts a PENDING/uncommitted commit state
("uncommitted", "hasn't been committed", "in your hands", "the only open item",
"not in git yet", "outstanding changes", "left the commit to you", ...) AND no
`git status|log|diff|show` ran in that same turn. Ambiguous/generic phrases fire
only when a commit/artifact token sits in the SAME SENTENCE (so non-VCS uses and
incidental tokens elsewhere in the reply are left alone). The model's fix: run a
git check, then correct or confirm. Fires AT MOST ONCE per turn (stop_hook_active
guard) -- a nudge, not a wall. A false positive costs one `git status`. Mirrors
tools/hooks/pretooluse_guard.py (pure decide() for
tests/test_stop_commit_claim_guard.py). Authored from the Claude Code hooks docs.
"""
import json
import os
import re
import sys

# --- unambiguous commit-state claims: fire on their own (no context needed) ---
COMMIT_SPECIFIC = [re.compile(p, re.I) for p in [
    r"\buncommitted\b",
    r"\bneeds?\s+committing\b",
    r"\bneeds?\s+to\s+be\s+(?:[a-z]+\s+(?:and\s+)?){0,2}committed\b",
    r"\byet\s+to\s+(?:be\s+)?commit(?:ted)?\b",
    r"\bawaiting\s+(?:your\s+)?commit\b(?!\s+(?:approval|decision|sign-?off|call|go-?ahead|review))",
    r"\bqueued\s+for\s+commit(?:ting)?\b",
    r"\bpending\s+(?:your\s+)?commit\b(?!\s+(?:approval|decision|sign-?off|call|go-?ahead|review))",
    r"\bcommit(?:\s+is|'s)?\s+(?:still\s+)?(?:pending|outstanding|yours)\b",
    r"\bcommit\b[^.\n]{0,20}\bon\s+(?:you\b|your\s+plate\b)",
    r"\b(?:still\s+)?(?:sitting|sits)\s+in\s+(?:your|the)\s+(?:working\s+)?tree\b",
    r"\b(?:working\s+)?tree\s+(?:still\s+)?(?:has|holds|carries|contains)\b",
    r"\bleft\s+(?:the\s+)?commit(?:ting)?\s+(?:to|for|with)\s+you\b",
    r"\byou(?:'ll| will| still)?\s*(?:need|have)\s+to\s+commit\b",
]]
# --- handoff-shaped phrases: gated on an ARTIFACT word in the same sentence, so a
#     command-handover ("the commit command for you to run") with no concrete
#     pending artifact does NOT fire. ---
CTX_ARTIFACT = [re.compile(p, re.I) for p in [
    r"\bfor\s+you(?:r)?\s+to\s+commit\b",
    r"\bfor\s+your\s+commit\b",
    r"\b(?:changes?|files?|edits?|work|diffs?)\s+(?:still\s+)?left\s+to\s+commit\b",
    r"\bhand(?:ed|ing)?\s+(?:you\s+|back\s+)?(?:the\s+)?commit\b(?!\s+(?:command|line|message|string|msg|instruction))",
    # "not committed" family (the dedication sense "not committed to that plan"
    # lacks an artifact word -> excluded by the same-sentence ARTIFACT gate)
    r"\b(?:not|never|hasn|haven|isn|aren|wasn|weren|hadn)['’]?t?\b[^.\n]{0,14}\bcommitted\b",
    r"\bnothing\b[^.\n]{0,20}\bcommitted\b",
]]
ARTIFACT_CTX = re.compile(
    r"\b(git|staged|stage|repo(?:sitory)?|working\s+tree|tree|diffs?|changes?|edits?|files?|push(?:ed|ing)?)\b",
    re.I)
# --- generic pending phrases: fire only with a commit token in the same sentence ---
GENERIC_PENDING = [re.compile(p, re.I) for p in [
    r"\bin\s+your\s+hands\b",
    r"\b(?:the\s+)?(?:one|only)\s+(?:open|remaining|outstanding)\s+(?:item|thing|task|step)\b",
    r"\bstill\s+(?:pending|outstanding)\b",
    r"\boutstanding\s+(?:changes|edits|diffs?|work|files?)\b",
    r"\bnot\s+(?:yet\s+)?in\s+(?:git|the\s+repo(?:sitory)?|the\s+tree)\b",
    r"\b(?:one|thing|item)\b[^.\n]{0,30}\b(?:still|left)\b[^.\n]{0,30}\bcommit\b",
]]
PEND_CTX = re.compile(
    r"\b(commit|committed|committing|git|staged|stage|push(?:ed|ing)?|land(?:ed|ing)?|repo(?:sitory)?|working\s+tree|tree|diffs?)\b",
    re.I)

GIT_CHECK = re.compile(
    r"\bgit\s+(?:-{1,2}\S+\s+|-C\s+\S+\s+)*(?:status|log|diff|show|ls-files|rev-parse|cat-file)\b"
    r"|\bgit['\"]\s*,\s*['\"](?:status|log|diff|show|ls-files|rev-parse|cat-file)\b"
    r"|\brepo\.git\.(?:status|log|diff|show)\b"
    r"|\b(?:is_dirty\(|untracked_files)\b",
    re.I)

_BOUND = re.compile(r"[.!?]+(?=\s|$)|\n")

# Only a git command that runs counts as a check. Segments that print text (echo, printf, Write-Host,
# Write-Output), quoted arguments included, are removed before GIT_CHECK reads the command. A Python
# one-liner that builds ['git', 'status'] counts, since it runs git.
_PRINT_SEGMENT = re.compile(
    r"(?:^|(?<=[;&|\n(]))\s*(?:echo|printf|Write-Host|Write-Output)\b"
    r"(?:'[^']*'|\"(?:\\.|[^\"\\])*\"|[^;&|\n)'\"])*",
    re.I)


def ran_git_check(cmd):
    """True when cmd runs a git status, log, diff or show, and does not only print one."""
    return bool(GIT_CHECK.search(_PRINT_SEGMENT.sub(" ", cmd)))


# ---------------- transcript parsing ----------------
def _is_main(rec):
    return not bool(rec.get("isSidechain"))      # truthiness, not identity (robust to "true"/1)


def _content(rec):
    m = rec.get("message")
    return (m or {}).get("content") if isinstance(m, dict) else None


def _has_tool_result_block(c):
    return isinstance(c, list) and any(
        isinstance(b, dict) and b.get("type") == "tool_result" for b in c)


def _is_real_user(rec):
    # a genuine human turn boundary: role user, NOT a tool result (top-level
    # toolUseResult marks those even when content is a bare string) and NOT a
    # tool/skill output (sourceToolUseID), with non-empty content.
    if rec.get("type") != "user":
        return False
    if "toolUseResult" in rec or "sourceToolUseID" in rec:
        return False
    c = _content(rec)
    if _has_tool_result_block(c):
        return False
    if isinstance(c, str):
        return bool(c.strip())
    if isinstance(c, list):
        return any(isinstance(b, dict) and b.get("type") == "text" and (b.get("text") or "").strip()
                   for b in c)
    return False


def _assistant_text(rec):
    if not isinstance(rec, dict) or rec.get("type") != "assistant":
        return ""
    c = _content(rec)
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(b.get("text", "") for b in c
                        if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _tool_commands(rec):
    if not isinstance(rec, dict) or rec.get("type") != "assistant":
        return []
    c = _content(rec)
    if not isinstance(c, list):
        return []
    out = []
    for b in c:
        if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Bash", "PowerShell"):
            cmd = (b.get("input") or {}).get("command")
            if cmd:
                out.append(cmd)
    return out


def extract_final_turn(records):
    """Return (final_assistant_text, [tool_commands]) for the turn after the last
    real human input. final_text is MAIN-chain assistant text; turn_cmds include
    sidechain commands (a subagent git check is still evidence)."""
    boundary = -1
    for i, r in enumerate(records):
        if isinstance(r, dict) and _is_real_user(r):
            boundary = i
    turn = records[boundary + 1:] if boundary >= 0 else records
    if boundary >= 0:
        texts = [_assistant_text(r) for r in turn if isinstance(r, dict) and _is_main(r)]
    else:
        # no human boundary (compacted/truncated): scope to the LAST main assistant
        # record only, so a stale prior-turn claim is not re-attributed.
        mains = [r for r in turn if isinstance(r, dict) and _is_main(r) and r.get("type") == "assistant"]
        texts = [_assistant_text(mains[-1])] if mains else []
    text = "\n".join(t for t in texts if t)
    cmds = []
    for r in turn:
        cmds.extend(_tool_commands(r))
    return text, cmds


def _ctx_in_sentence(text, m, ctx_re):
    """True if ctx_re matches within the SAME sentence as match m."""
    pre = text[:m.start()]
    lb = 0
    for b in _BOUND.finditer(pre):
        lb = b.end()
    nb = _BOUND.search(text[m.end():])
    rb = m.end() + nb.start() if nb else len(text)
    return bool(ctx_re.search(text[lb:rb]))


def _claim_hit(text):
    for rx in COMMIT_SPECIFIC:
        m = rx.search(text)
        if m:
            return m.group(0)
    for rx in CTX_ARTIFACT:
        for m in rx.finditer(text):
            if _ctx_in_sentence(text, m, ARTIFACT_CTX):
                return m.group(0)
    for rx in GENERIC_PENDING:
        for m in rx.finditer(text):
            if _ctx_in_sentence(text, m, PEND_CTX):
                return m.group(0)
    return None


def decide(records, stop_hook_active):
    """Pure decision. Returns (exit_code, message): 0 = allow stop, 2 = block."""
    if stop_hook_active:
        return 0, ""                       # already nudged this turn -> never loop
    text, cmds = extract_final_turn(records)
    if not text:
        return 0, ""
    hit = _claim_hit(text)
    if not hit:
        return 0, ""
    if any(ran_git_check(c) for c in cmds):
        return 0, ""                       # verified this turn -> fine
    snippet = hit.replace("\n", " ").strip()[:60]
    msg = (
        "Stop guard (commit-state claim): this reply asserts commit/working-tree "
        "state (matched: \"%s\") but no `git status` / `git log` / `git diff` ran "
        "this turn. Per the Approval Message Standard, NEVER assert commit state "
        "from memory -- run a git status/log check now, then correct or confirm the "
        "claim. (Fires once per turn; after you re-check, the stop is allowed.)"
        % snippet)
    return 2, msg


def handback(records):
    """The second Stop check: a reply that hands the user work the
    session could do. It lives in stop_handback_guard.py beside this file and runs only when the commit
    check allows the stop, so one turn draws at most one nudge. Fail-open: a missing or broken module
    allows the stop."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import stop_handback_guard
        text, _cmds = extract_final_turn(records)
        return stop_handback_guard.decide_text(text)
    except Exception:
        return 0, ""


def _record_nudge(rule):
    """Count one stopped stop in work/gate_firings/<day>.jsonl, in the row form tools/gate_firings.py::record
    writes: the gate and the check that fired, never the reply. The hook writes the row itself and
    loads no code from outside its folder, since loaded code runs in the process whose exit code is the decision. The row goes under WT_GATE_FIRINGS_ROOT when set, else the checkout the
    harness names in CLAUDE_PROJECT_DIR, else the repository this file sits in. decide() and handback() are
    untouched, so the plugin's Stop hook, which loads this file as a module, records nothing. Never raises."""
    try:
        import datetime
        stamp = datetime.datetime.now(datetime.timezone.utc)
        clean = re.sub(r"[^\x20-\x7e]", "", re.sub(r"\s+", " ", str(rule)))[:60].strip()
        row = {"ts": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "gate": "stop_guard", "rule": clean, "level": "WARN",
               "detail": ""}
        root = (os.environ.get("WT_GATE_FIRINGS_ROOT", "").strip()
                or os.environ.get("CLAUDE_PROJECT_DIR", "").strip()
                or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        folder = os.path.join(root, "work", "gate_firings")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, stamp.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8",
                  newline="\n") as fh:
            fh.write(json.dumps(row, ensure_ascii=True) + "\n")
        return True
    except Exception:  # noqa: BLE001 - the counter never changes whether the stop goes through
        return False


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("stop_hook_active"):
            sys.exit(0)
        tp = data.get("transcript_path")
        records = []
        if tp and os.path.exists(tp):
            with open(tp, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        records.append(json.loads(line))
                    except ValueError:
                        continue
        code, msg = decide(records, False)
        rule = "commit-claim"
        if code == 0:
            code, msg = handback(records)
            rule = "handback"
    except Exception:
        sys.exit(0)                        # fail-open: never wedge a turn on a bug
    if code == 2:
        sys.stderr.write(msg + "\n")
        _record_nudge(rule)
    sys.exit(code)


if __name__ == "__main__":
    main()
