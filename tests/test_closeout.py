"""Tests for the close-out assistant's the handoff rule handoff-completeness check
(tools/closeout.py). The close-out tool must flag a close-out whose commit scope
lacks a session handoff -- the mechanical backstop for the "closed out without a
handoff stanza" failure. Loaded by path (standalone script)."""
import importlib.util
import pathlib

_CO = pathlib.Path(__file__).resolve().parents[1] / "tools" / "closeout.py"
_spec = importlib.util.spec_from_file_location("closeout", _CO)
co = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(co)


def test_handoff_in_scope_detects_a_session_handoff():
    assert co.handoff_in_scope(["docs/session-handoffs/Session_Handoff_2026-01-01.md"]) is True
    assert co.handoff_in_scope(["tools/x.py",
                                "docs/session-handoffs/Session_Handoff_2026-01-02.md"]) is True
    # Windows backslash paths still match
    assert co.handoff_in_scope(["docs\\session-handoffs\\Session_Handoff_2026-01-01.md"]) is True


def test_handoff_in_scope_false_when_absent():
    assert co.handoff_in_scope(["tools/closeout.py", "inputs/deltas_log.csv",
                                "docs/tasks.md"]) is False
    assert co.handoff_in_scope([]) is False
    # a handoffs-dir path that is NOT a Session_Handoff_ file does not count
    assert co.handoff_in_scope(["docs/session-handoffs/README.md"]) is False


# --- cycle_log auto-append (a --commit logs a capability-tagged cycle row so
# skill_mine + the ramp-up metric can't silently starve; mirrors the --no-handoff backstop) ---

def test_next_run_id():
    assert co.next_run_id([]) == "R001"
    assert co.next_run_id([{"run_id": "R001"}, {"run_id": "R012"}]) == "R013"
    assert co.next_run_id([{"run_id": "R007"}, {"run_id": "bad"}, {"run_id": ""}]) == "R008"


def test_build_cycle_row_passes_the_vocab_guard():
    row = co.build_cycle_row(run_id="R013", job="X", capability="courtlistener-litigation",
                             outcome="succeeded", date="2026-07-01")
    assert row["capability"] == "courtlistener-litigation" and row["outcome"] == "succeeded"
    assert row["success_signal"] == "NONE" and row["date"] == "2026-07-01"
    assert co.cycle_report.validate_rows([row]) == []       # fail-closed vocab guard passes


def test_cycle_gate_requires_capability_and_outcome_or_optout():
    assert co.cycle_gate("courtlistener-litigation", "succeeded", False)[:2] == (True, True)
    assert co.cycle_gate(None, None, True)[:2] == (True, False)      # --no-cycle opts out cleanly
    ok, wants, reason = co.cycle_gate(None, None, False)             # neither -> refuse
    assert ok is False and wants is False and reason
    ok2, _, reason2 = co.cycle_gate("cap", None, False)             # capability but no outcome -> refuse
    assert ok2 is False and "outcome" in reason2


def test_append_row_round_trips_via_cycle_report(tmp_path):
    log = tmp_path / "cycle_log.csv"
    row = co.build_cycle_row(run_id="R001", job="X", capability="ftm-alignment",
                             outcome="partial", success_signal="3", date="2026-07-01")
    co.cycle_report.append_row(row, path=log)
    back = co._read_cycle_rows(log)
    assert len(back) == 1 and back[0]["capability"] == "ftm-alignment"
    assert back[0]["outcome"] == "partial" and back[0]["success_signal"] == "3"


# --- granular ops_check skip pass-through (the --no-checks override turns off
# EVERY check to get past ONE failing one; --skip-check is the granular escape,
# mirroring --no-handoff/--no-cycle) ---

def test_check_extra_args_interleaves():
    assert co.check_extra_args(["pending_staging", "work_size"]) == [
        "--skip", "pending_staging", "--skip", "work_size"]
    assert co.check_extra_args([]) == []


def test_run_check_passes_extra(monkeypatch):
    seen = {}

    class _R:
        stdout = "All green."
        stderr = ""
        returncode = 0

    def fake_run(argv):
        seen["argv"] = argv
        return _R()

    monkeypatch.setattr(co, "_run", fake_run)
    _line, verdict = co.run_check("ops_check.py", "ops_check",
                                  extra=("--skip", "pending_staging"))
    assert seen["argv"][-2:] == ["--skip", "pending_staging"]
    assert verdict == "ran"


def test_run_check_nonzero_exit_grades_fail(monkeypatch):
    """A refused --skip name, a typo'd check name, or a crash exits nonzero WITHOUT
    'fail' text; grading that 'ran' would commit with zero checks executed (worse than
    --no-checks, which warns loudly)."""

    class _R:
        stdout = ""
        stderr = "ops_check: unknown check name(s) ['brief_currancy']; valid: [...]"
        returncode = 1

    monkeypatch.setattr(co, "_run", lambda argv: _R())
    _line, verdict = co.run_check("ops_check.py", "ops_check",
                                  extra=("--skip", "brief_currancy"))
    assert verdict == "FAIL"


# --- verdict from line markers, not a bare substring (a WARN text may hold
# the word "failure", as in "Doing neither is the failure mode"; that is not a FAIL line,
# and an ops_check that exits 0 with no FAIL line does not refuse --commit) ---

def _fake_check(monkeypatch, tmp_path, lines, code):
    script = tmp_path / "fake_check.py"
    script.write_text("import sys\n"
                      + "".join(f"print({ln!r})\n" for ln in lines)
                      + f"sys.exit({code})\n", encoding="utf-8")
    monkeypatch.setattr(co, "ROOT", tmp_path)
    return co.run_check("fake_check.py", "fake")


def test_run_check_warn_line_saying_failure_grades_warn(monkeypatch, tmp_path):
    _line, verdict = _fake_check(monkeypatch, tmp_path, [
        "ops_check 2026-09-30",
        "  OK    uncommitted canon: none",
        "  WARN  CLAUDE.md at 1900 words exceeds its the maintenance guard budget (1800) by 100. "
        "Doing neither is the failure mode: a standing WARN trains the reader to skip "
        "this check",
        "  1 WARN: resolve before session end.",
    ], 0)
    assert verdict == "warn"


def test_run_check_fail_marker_line_grades_fail(monkeypatch, tmp_path):
    # exit 0 isolates the marker path from the return-code path
    _line, verdict = _fake_check(monkeypatch, tmp_path, [
        "ops_check 2026-09-30",
        "  FAIL  uncommitted canonical CSV changes: data/nodes_v2.csv",
    ], 0)
    assert verdict == "FAIL"


def test_run_check_ok_prose_mentioning_fail_grades_ran(monkeypatch, tmp_path):
    _line, verdict = _fake_check(monkeypatch, tmp_path, [
        "  OK    no failed receipts; failure-mode lint clean",
        "  All green.",
    ], 0)
    assert verdict == "ran"


def test_run_check_nonzero_exit_without_markers_still_fails(monkeypatch, tmp_path):
    _line, verdict = _fake_check(monkeypatch, tmp_path, ["Traceback: boom"], 2)
    assert verdict == "FAIL"


def test_run_check_inline_warn_summary_grades_warn(monkeypatch, tmp_path):
    # ops_check's closing summary carries its WARN mid-line, not as a line marker
    _line, verdict = _fake_check(monkeypatch, tmp_path, [
        "ops_check 2026-10-05",
        "  OK    uncommitted canon: none",
        "  3 WARN: resolve before session end.",
    ], 0)
    assert verdict == "warn"


# --- context-brief auto-skeleton fold-in (the handoff rule forces the
# terminal lane to write the handoff that trips brief_currency, a check only the
# Cowork ritual is chartered to clear; the SKELETON — date-bump + pointer line — is
# the derivable, honest half; narrative bullets stay human) ---

def test_build_brief_skeleton_lists_titles():
    line = co.build_brief_skeleton("2026-06-30", "2026-07-01", ["JOB-A", "JOB-B"])
    assert "Since 2026-06-30 (auto-skeleton 2026-07-01" in line
    assert "JOB-A; JOB-B" in line
    assert "state.py" in line          # counts never live in the brief


def test_fold_brief_skeleton_bumps_date_and_inserts():
    text = ("**Last updated:** 2026-06-30\n\n"
            "## Current system state (pointers, not numbers)\n\n- old bullet\n")
    out = co.fold_brief_skeleton(text, "2026-07-01", ["JOB-A"])
    assert "**Last updated:** 2026-07-01" in out
    assert "**Last updated:** 2026-06-30" not in out
    assert out.index("auto-skeleton") < out.index("- old bullet")


def test_fold_brief_skeleton_noop_when_current():
    assert co.fold_brief_skeleton("**Last updated:** 2026-07-01\n",
                                  "2026-07-01", []) is None
    # missing Last-updated line: nothing safe to do, no-op
    assert co.fold_brief_skeleton("no header here\n", "2026-07-01", []) is None


# --- harness-economics flags on the cycle row ---

def test_build_cycle_row_carries_the_cost_columns():
    row = co.build_cycle_row(run_id="R040", job="X", capability="loop-harness",
                             outcome="succeeded", date="2026-07-23",
                             tokens="150000", model_id="claude:fable", tier="frontier",
                             wall_minutes="95")
    assert row["tokens"] == "150000" and row["model_id"] == "claude:fable"
    assert row["tier"] == "frontier"
    assert row["start_ts"] and row["end_ts"]        # wall_minutes synthesized both
    mins = co.cycle_report._minutes_between(row["start_ts"], row["end_ts"])
    assert mins == 95.0
    assert co.cycle_report.validate_rows([row]) == []
    # a new (post-grandfather) fully-costed row passes the economics lint
    assert co.cycle_report.validate_cycle_economics([row]) == []


def test_build_cycle_row_cost_columns_default_blank():
    row = co.build_cycle_row(run_id="R041", job="X", capability="c",
                             outcome="partial", date="2026-07-01")
    assert row["tokens"] == "" and row["model_id"] == "" and row["tier"] == ""
    assert row["start_ts"] == "" and row["end_ts"] == ""
    assert co.cycle_report.validate_rows([row]) == []


def test_build_cycle_row_takes_no_prompt_sha_and_writes_the_retired_columns_blank():
    # touches, retries, stall_reason, brief_quality and prompt_sha
    # were unfilled or unread; the columns stay in the file, new rows write them blank.
    import pytest
    with pytest.raises(TypeError):
        co.build_cycle_row(run_id="R042", job="X", capability="loop-harness",
                           outcome="succeeded", prompt_sha="abcdef012345")
    row = co.build_cycle_row(run_id="R043", job="X", capability="c", outcome="partial")
    for col in co.cycle_report.RETIRED_COLUMNS:
        assert row[col] == "", col
    assert co.cycle_report.validate_rows([row]) == []


def test_the_closeout_cli_no_longer_accepts_the_prompt_sha_flag(monkeypatch):
    # main() builds its parser and parses sys.argv; capture the parser at parse time so the test
    # reads the flag set without running a close-out.
    import argparse
    import pytest

    class _Stop(Exception):
        pass

    seen = {}

    def fake_parse(self, *a, **k):
        seen["flags"] = {o for act in self._actions for o in act.option_strings}
        raise _Stop

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", fake_parse)
    with pytest.raises(_Stop):
        co.main()
    assert "--prompt-sha" not in seen["flags"]
    assert {"--tokens", "--model-id", "--tier", "--wall-minutes"} <= seen["flags"]


def test_cycle_econ_gate_none_row_passes():
    # a --no-cycle commit has no row to gate; the fold must not block it.
    ok, viol = co.cycle_econ_gate(None)
    assert ok is True and viol == []


def test_cycle_econ_gate_accepts_full_economics():
    row = co.build_cycle_row(run_id="R903", job="J", capability="c",
                                   outcome="succeeded", tokens="100",
                                   wall_minutes="5", model_id="claude-fable-5",
                                   tier="frontier")
    ok, viol = co.cycle_econ_gate(row)
    assert ok is True, viol


def test_cycle_econ_gate_refuses_blank_economics():
    # the R037 class: a new row with blank start/end/tokens/model/tier must refuse
    # at the append (the cycle_lint contract).
    row = co.build_cycle_row(run_id="R904", job="J", capability="c",
                                   outcome="succeeded")
    ok, viol = co.cycle_econ_gate(row)
    assert ok is False
    assert {v[1] for v in viol} >= {"start_ts", "end_ts", "model_id", "tier", "tokens"}
