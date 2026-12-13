#!/usr/bin/env python3
"""pr_body_check -- RED when a claude/** pull request's body lacks a house heading.

    python3 tools/pr_body_check.py --event "$GITHUB_EVENT_PATH" [--summary "$GITHUB_STEP_SUMMARY"]

The house PR body (``tools/loops/paste_prompt.py::PR_BODY``) is rendered
by tool in both lanes (``tools/remote_closeout.py::render_pr``, and ``tools/closeout.py --body-out``
on a local machine), but nothing checked that the body a PR carries follows it. The CI job
``.github/workflows/pr_body.yml`` runs this on every body change (opened, edited, synchronize,
reopened) for PRs into main whose head is ``claude/**``.

The body comes from the event payload file, never from a workflow expression: a PR body is
untrusted text, and one interpolated into a shell line runs as code. The check reads level-2
headings (``## ``, up to three spaces of indent, case and a trailing colon or closing hashes
ignored) outside fenced code blocks, and requires What landed, Why, Verification, Canon and Pointers.
It checks the headings, not what sits under them.

Exit 0 GREEN or SKIP (a head outside claude/**), 1 RED, 2 when the payload has no pull request.
Stdlib only.
"""
import argparse
import json
import os
import re
import sys

HOUSE_HEADINGS = ("What landed", "Why", "Verification", "Canon", "Pointers")
GATED_PREFIX = "claude/"
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
H2 = re.compile(r"^ {0,3}##[ \t]+(.*?)[ \t]*(?:#+[ \t]*)?$")
RENDER = [
    "Render the body by tool, then set it on the PR:",
    "  remote lane:   python3 tools/remote_closeout.py --brief <brief> --stanza <shard> --body-out work/<job>/pr_body.md",
    "  local checkout: py -3.13 tools/closeout.py --brief <brief> --stanza <shard> --body-out work/<job>/pr_body.md",
    "  then:          gh pr edit <n> --repo latentrace/financial-osint --body-file work/<job>/pr_body.md",
    "The template, for a body written by hand: tools/loops/paste_prompt.py --pr-body.",
]


def _norm(text):
    return re.sub(r"\s+", " ", text).strip().rstrip(":").strip().lower()


def headings(body):
    """The normalized level-2 headings of ``body`` that sit outside fenced code blocks. A body that is
    not text (null, or a payload that put an object there) has none."""
    out, fence = [], None
    body = body if isinstance(body, str) else ""
    for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        m = FENCE.match(line)
        if m:
            tok = m.group(1)
            if fence is None:
                fence = tok
            elif tok[0] == fence[0] and len(tok) >= len(fence):
                fence = None
            continue
        if fence is None:
            h = H2.match(line)
            if h:
                out.append(_norm(h.group(1)))
    return out


def missing_headings(body):
    """The house headings ``body`` lacks, in house order."""
    have = set(headings(body))
    return [h for h in HOUSE_HEADINGS if h.lower() not in have]


def check(body, head_ref):
    """(exit code, lines) for a PR body and its head branch."""
    if not (head_ref or "").startswith(GATED_PREFIX):
        return 0, ["PR BODY: SKIP  head %s is not claude/**; the house-heading check gates claude/** heads only"
                   % (head_ref or "(none)")]
    missing = missing_headings(body)
    if missing:
        return 1, ["PR BODY: RED  missing %d house heading(s): %s"
                   % (len(missing), ", ".join("## " + h for h in missing)), *RENDER]
    return 0, ["PR BODY: GREEN  all %d house headings present (%s)"
               % (len(HOUSE_HEADINGS), ", ".join(HOUSE_HEADINGS))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--event", default=os.environ.get("GITHUB_EVENT_PATH"),
                    help="the event payload JSON (default: $GITHUB_EVENT_PATH)")
    ap.add_argument("--summary", default=None, help="append the verdict to this file (the step summary)")
    a = ap.parse_args(argv)
    payload = {}
    if a.event and os.path.isfile(a.event):
        with open(a.event, encoding="utf-8") as fh:
            payload = json.load(fh)
    pr = payload.get("pull_request")
    if not pr:
        print("PR BODY: ERROR  no pull_request in the event payload (%s)" % (a.event or "no --event"))
        return 2
    code, lines = check(pr.get("body"), (pr.get("head") or {}).get("ref"))
    for ln in lines:
        print(ln)
    if code:
        print("::error title=PR body::%s" % lines[0])
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as fh:
            fh.write("### PR body (house headings)\n\n```\n%s\n```\n" % "\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
