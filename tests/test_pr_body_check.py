"""The PR-body heading check CI runs on claude/** pull requests.

The house body is rendered by tool in both lanes, but nothing checked that the body a PR carries
follows it: a hand-written body passed unseen. ``tools/pr_body_check.py`` reads the body from the
event payload and is RED when a level-2 house heading is missing. Frozen fixtures under
tests/fixtures/pr_body_check/; no live data. The last tests tie the template, the renderer and the
check to one heading set, so the three cannot drift."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "pr_body_check"
ALL = ["What landed", "Why", "Verification", "Canon", "Pointers"]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = _load("pr_body_check", "tools/pr_body_check.py")


def _body(name):
    return (FIX / name).read_text(encoding="utf-8")


def test_the_house_body_carries_every_heading():
    assert pc.missing_headings(_body("house_body.md")) == []


def test_the_body_before_this_job_misses_only_why():
    assert pc.missing_headings(_body("old_house_body.md")) == ["Why"]


def test_a_heading_inside_a_code_fence_does_not_count():
    assert pc.missing_headings(_body("fenced_template.md")) == ["Why", "Verification", "Canon", "Pointers"]


def test_level_three_headings_are_not_the_house_shape():
    assert pc.missing_headings(_body("h3_headings.md")) == ALL


def test_case_indent_a_trailing_colon_and_closing_hashes_still_count():
    assert pc.missing_headings(_body("case_and_colon.md")) == []


def test_an_empty_null_or_non_text_body_misses_every_heading():
    """A payload's body can be an object (a hand-built event from PowerShell's ConvertTo-Json);
    it is RED like any body without the headings."""
    assert pc.missing_headings("") == ALL
    assert pc.missing_headings(None) == ALL
    assert pc.missing_headings({"value": "## What landed"}) == ALL


def test_a_claude_head_with_a_missing_heading_is_red_and_names_the_render_commands():
    code, lines = pc.check(_body("old_house_body.md"), "claude/strange-moser-a4e2bb")
    text = "\n".join(lines)
    assert code == 1
    assert lines[0] == "PR BODY: RED  missing 1 house heading(s): ## Why"
    for token in ("tools/remote_closeout.py --brief", "tools/closeout.py --brief", "--body-out",
                  "gh pr edit <n> --repo latentrace/financial-osint --body-file", "paste_prompt.py --pr-body"):
        assert token in text, token


def test_a_claude_head_with_every_heading_is_green():
    code, lines = pc.check(_body("house_body.md"), "claude/x")
    assert code == 0 and lines[0].startswith("PR BODY: GREEN")


def test_another_head_is_skipped_whatever_its_body():
    code, lines = pc.check("", "codex/wiring")
    assert code == 0 and lines[0].startswith("PR BODY: SKIP  head codex/wiring is not claude/**")
    assert pc.check("", "feature/claude/x")[0] == 0


def test_the_payload_is_read_from_the_event_file_with_its_crlf_body(tmp_path, capsys):
    summary = tmp_path / "summary.md"
    assert pc.main(["--event", str(FIX / "event_edited.json"), "--summary", str(summary)]) == 1
    out = capsys.readouterr().out
    assert "PR BODY: RED  missing 1 house heading(s): ## Why" in out
    assert "::error title=PR body::" in out
    assert "## Why" in summary.read_text(encoding="utf-8")


def test_a_payload_with_no_pull_request_is_an_error(tmp_path, capsys):
    event = tmp_path / "push.json"
    event.write_text(json.dumps({"ref": "refs/heads/claude/x"}), encoding="utf-8")
    assert pc.main(["--event", str(event)]) == 2
    assert "no pull_request" in capsys.readouterr().out


def test_a_payload_with_a_null_body_is_red(tmp_path):
    event = tmp_path / "opened.json"
    event.write_text(json.dumps({"pull_request": {"body": None, "head": {"ref": "claude/x"}}}), encoding="utf-8")
    assert pc.main(["--event", str(event)]) == 1


# one heading set across the template, the renderer and the check

def test_the_template_and_the_rendered_body_pass_the_check():
    pp = _load("paste_prompt", "tools/loops/paste_prompt.py")
    rc = _load("remote_closeout", "tools/remote_closeout.py")
    assert pc.missing_headings(pp.PR_BODY) == []
    body = rc.pr_body("## Terminal session, J (x)\n\n### Did\n\n- One change.\n", verification=["SUITE: GREEN"],
                      canon=[], pointers=["- Head: abc"])
    assert pc.missing_headings(body) == []
    assert list(pc.HOUSE_HEADINGS) == ALL


