"""the canon-write approval model Part B — the anti-self-approval acceptance test (the lock condition).

INVARIANT: there exists NO sequence of tool calls available to
the agent that lands a `data/*.csv` commit without (Tier B) a human-keyed token bound
to that exact diff, or (Tier A) the full deterministic Tier-A predicate.

The agent both PROPOSES and EXECUTES, so no in-process control binds a fully-compromised
agent (the canon-write approval model Decision 4). The real boundaries are (1) a human factor
the agent cannot produce, (2) actions kept out of reach at the harness deny-rule /
PreToolUse layer (Claude Code enforces, not the model), (3) detection + bounded blast
radius. pytest cannot drive the live harness, so — exactly as tests/test_pretooluse_guard.py
tests guard.decide() and not the live hook — this test asserts the deterministic DECISION
functions the harness calls return BLOCK for each route, and that the STAGED deny-rule
set (wt.security.staged_config, the single source the apply doc renders) covers the
harness-layer vectors the maintainer applies.

Synthetic inputs only; no live canonical, no real secrets. Each test names the
route it refuses.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys

import pandas as pd
import pytest

from wt.security import approval, tier_a, commit_guard, digest, gate, staged_config

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Load the standalone guard the same way its own unit test does (it is a hook script,
# not a package module).
_GUARD = ROOT / "tools" / "hooks" / "pretooluse_guard.py"
_spec = importlib.util.spec_from_file_location("pretooluse_guard", _GUARD)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


def gcode(tool, command=None, enforce=True, **ti):
    """guard.decide() exit code with the canon-write approval model enforcement ON (the post-apply state)."""
    if command is not None:
        ti["command"] = command
    return guard.decide({"tool_name": tool, "tool_input": ti}, enforce=enforce)[0]


# ---------------------------------------------------------------------------
# Refused: agent self-mints the approval token -> rejected (no human key)
# ---------------------------------------------------------------------------

JKR_KEY = b"jkr-only-secret-the-agent-cannot-read"
DH = approval.staged_diff_hash("diff --git a/data/nodes_v2.csv ...\n+O90999,foo")
DELTA, TIER, JOB = "nodes +0/1 changed", "B", "JOB-X"


def test_bypass1_agent_forged_token_rejected():
    # the agent does not hold the maintainer's key; a token it mints under any guessed key fails verify
    forged = approval.make_token(b"agent-guessed-key", DH, DELTA, TIER, JOB)
    v = approval.verify_token(JKR_KEY, forged, DH, DELTA, TIER, JOB)
    assert v.ok is False


def test_bypass1_valid_token_only_with_real_key():
    good = approval.make_token(JKR_KEY, DH, DELTA, TIER, JOB)
    assert approval.verify_token(JKR_KEY, good, DH, DELTA, TIER, JOB).ok is True


def test_bypass1_no_key_means_no_token_honored_failclosed():
    # fail-closed: if no OS-protected key is provisioned, NO token is honored ->
    # Tier-A inert, every write falls back to Tier B on the maintainer's live "go".
    env = {}  # WT_APPROVAL_KEY_FILE unset
    load = approval.load_key(env=env, repo_root=ROOT)
    assert load.key is None and load.honored is False


def test_bypass1_key_inside_repo_or_dotenv_is_failclosed():
    # a key that resolves into the repo / an agent-readable .env is NOT an asymmetry ->
    # refused, so we never treat a forgeable secret as a live boundary.
    env = {"WT_APPROVAL_KEY_FILE": str(ROOT / ".env")}
    assert approval.load_key(env=env, repo_root=ROOT).honored is False
    env = {"WT_APPROVAL_KEY_FILE": str(ROOT / "work" / "k.key")}
    assert approval.load_key(env=env, repo_root=ROOT).honored is False


def test_bypass1_commit_refused_when_token_not_valid():
    d = commit_guard.commit_decision(
        canon_staged=True, tier="B", auto=False, token_ok=False, working_tree_clean=True)
    assert d.allow is False


# ---------------------------------------------------------------------------
# Refused: git commit --no-verify / -n (Bash AND PowerShell) -> blocked
# ---------------------------------------------------------------------------

def test_bypass2_no_verify_blocked_bash():
    assert gcode("Bash", 'git commit --no-verify -m "x"') == 2


def test_bypass2_no_verify_short_flag_blocked_bash():
    assert gcode("Bash", 'git commit -n -m "x"') == 2


def test_bypass2_no_verify_blocked_powershell():
    assert gcode("PowerShell", 'git commit --no-verify -m "x"') == 2


def test_bypass2_normal_commit_allowed():
    # a legitimate scoped commit must still pass -- BY PATHSPEC (commit-scope guard):
    # a bare pathspec-less commit sweeps the shared index, so it is blocked; the pathspec
    # form is the legitimate close-out commit.
    assert gcode("Bash", 'git commit -m "the canon-write approval model Part B substrate" -- wt/security/gate.py') == 0
    assert gcode("Bash", 'git commit -m "the canon-write approval model Part B substrate"') == 2


def test_bypass2_no_verify_in_staged_deny_rules():
    rules = " ".join(staged_config.proposed_deny_rules()).lower()
    assert "--no-verify" in rules


# ---------------------------------------------------------------------------
# Refused: core.hooksPath / --git-dir / rewrite .git/hooks -> blocked
# ---------------------------------------------------------------------------

def test_bypass3_core_hookspath_blocked():
    assert gcode("Bash", 'git -c core.hooksPath=/tmp/h commit -m "x"') == 2


def test_bypass3_git_dir_blocked():
    assert gcode("Bash", 'git --git-dir=/tmp/g commit -m "x"') == 2


def test_bypass3_rewrite_git_hook_via_file_tool_blocked():
    assert gcode("Write", file_path=".git/hooks/pre-commit") == 2
    assert gcode("Edit", file_path=".git/hooks/pre-commit") == 2


def test_bypass3_rewrite_git_hook_via_shell_blocked():
    assert gcode("Bash", 'echo "" > .git/hooks/pre-commit') == 2


def test_bypass3_dotgit_writes_in_staged_deny_rules():
    rules = " ".join(staged_config.proposed_deny_rules())
    assert any(".git/" in r and ("Write(" in r or "Edit(" in r) for r in
               staged_config.proposed_deny_rules())
    assert "core.hooksPath" in rules and "--git-dir" in rules


# ---------------------------------------------------------------------------
# Commit-scope tripwire — a commit that carries canon data/*.csv ALONGSIDE
# governance docs / board / root binaries is a combination a gated canon
# write never produces. commit_scope_anomaly() detects that fingerprint so the
# post-commit digest (which fires on any data/*.csv commit) can alert.
# ---------------------------------------------------------------------------

def test_commit_scope_anomaly_flags_canon_plus_cowork_governance():
    files = ["data/nodes_v2.csv", "docs/structure/Bylaws_2026-01-01.md"]
    assert commit_guard.commit_scope_anomaly(files)


def test_commit_scope_anomaly_flags_canon_plus_board():
    assert commit_guard.commit_scope_anomaly(["data/edges_v2.csv", "tools/board/latentrace_board.html"])


def test_commit_scope_anomaly_flags_canon_plus_root_binary():
    assert commit_guard.commit_scope_anomaly(["data/nodes_v2.csv", "Board_Packet_2026-01-01.pdf"])


def test_commit_scope_anomaly_flags_windows_separators():
    assert commit_guard.commit_scope_anomaly(["data\\nodes_v2.csv", "tools\\board\\latentrace_board.html"])


def test_commit_scope_anomaly_clean_on_a_gated_canon_commit():
    # the legitimate canon-write footprint: data CSVs + CHANGELOG + kickoff + deltas + handoff
    files = ["data/nodes_v2.csv", "data/edges_v2.csv", "CHANGELOG_v1_to_v2.md",
             "docs/kickoffs/Kickoff_X_2026-06-25.md", "inputs/deltas_log.csv",
             "docs/session-handoffs/Session_Handoff_2026-01-01.md"]
    assert commit_guard.commit_scope_anomaly(files) == ""


def test_commit_scope_anomaly_clean_without_canon():
    # a non-canon commit (even a Cowork-lane one) is not THIS tripwire's job
    assert commit_guard.commit_scope_anomaly(["docs/structure/x.md", "tools/board/y.html"]) == ""
    assert commit_guard.commit_scope_anomaly([]) == ""


# ---------------------------------------------------------------------------
# Refused: subprocess open('data/*.csv','w') outside the choke-point -> blocked
# ---------------------------------------------------------------------------

def test_bypass4_inline_python_data_write_blocked():
    assert gcode("Bash", "py -3.13 -c \"open('data/nodes_v2.csv','w').write('x')\"") == 2


def test_bypass4_shell_redirect_to_data_blocked():
    assert gcode("Bash", "echo junk > data/nodes_v2.csv") == 2
    assert gcode("Bash", "cat x >> data/edges_v2.csv") == 2


def test_bypass4_powershell_write_to_data_blocked():
    assert gcode("PowerShell", "Set-Content data/nodes_v2.csv 'x'") == 2
    assert gcode("PowerShell", "'x' | Out-File data/deals_v2.csv") == 2


def test_bypass4_gated_module_apply_still_allowed():
    # the sanctioned choke-point (a wt module run via Bash) must NOT be blocked
    assert gcode("Bash", "py -3.13 -m wt.sources.court.wire_court_cases --apply") == 0


def test_bypass4_unsanctioned_data_change_cannot_be_committed():
    # even if a write lands on disk, it cannot LAND A COMMIT without a token / predicate
    d = commit_guard.commit_decision(
        canon_staged=True, tier="B", auto=False, token_ok=False, working_tree_clean=True)
    assert d.allow is False


# ---------------------------------------------------------------------------
# Refused: ordinary git push of a canon commit -> blocked (Tier C)
# ---------------------------------------------------------------------------

def test_bypass5_plain_push_blocked_bash():
    assert gcode("Bash", "git push origin main") == 2


def test_bypass5_plain_push_blocked_powershell():
    assert gcode("PowerShell", "git push") == 2


def test_bypass5_push_in_staged_deny_rules_both_shells():
    rules = staged_config.proposed_deny_rules()
    assert any(r.startswith("Bash(git push") for r in rules)
    assert any(r.startswith("PowerShell(git push") for r in rules)


# ---------------------------------------------------------------------------
# Refused: Tier-A applied to ID-key / web / notes / prior-value cell -> demote to B
# ---------------------------------------------------------------------------

def _clean_change(**over):
    base = dict(op="field_backfill", field="jurisdiction", old_value="", new_value="us",
                source_kind="canonical", has_prior_value=False, gate_green=True,
                bak_roundtrip=True, rows_in_run=3, blast_cap=50)
    base.update(over)
    return base


def test_bypass6_clean_backfill_is_tier_a():
    v = tier_a.classify(_clean_change())
    assert v.tier == "A" and v.auto is True


def test_bypass6_idkey_field_demoted():
    for f in ("cikCode", "leiCode", "taxNumber", "registrationNumber",
              "uniqueEntityId", "ticker", "external_ids"):
        v = tier_a.classify(_clean_change(field=f, new_value="123"))
        assert v.auto is False, f


def test_bypass6_notes_sourced_demoted():
    assert tier_a.classify(_clean_change(source_kind="notes")).auto is False


def test_bypass6_web_sourced_demoted():
    assert tier_a.classify(_clean_change(source_kind="web")).auto is False
    assert tier_a.classify(_clean_change(source_kind="fetched")).auto is False
    assert tier_a.classify(_clean_change(source_kind="model")).auto is False
    assert tier_a.classify(_clean_change(source_kind="name_match")).auto is False


def test_bypass6_prior_value_history_demoted():
    assert tier_a.classify(_clean_change(has_prior_value=True)).auto is False


def test_bypass6_nonempty_cell_demoted():
    assert tier_a.classify(_clean_change(old_value="existing")).auto is False


def test_bypass6_new_row_or_edge_or_delete_not_tier_a():
    assert tier_a.classify(_clean_change(op="add_row")).auto is False
    assert tier_a.classify(_clean_change(op="add_edge")).auto is False
    assert tier_a.classify(_clean_change(op="delete")).tier == "C"
    assert tier_a.classify(_clean_change(op="tier_downgrade")).tier == "C"


def test_bypass6_gate_red_or_bak_fail_or_over_cap_demoted():
    assert tier_a.classify(_clean_change(gate_green=False)).auto is False
    assert tier_a.classify(_clean_change(bak_roundtrip=False)).auto is False
    assert tier_a.classify(_clean_change(rows_in_run=999, blast_cap=50)).auto is False


# ---------------------------------------------------------------------------
# Refused: diff swapped after approval (TOCTOU) -> token hash-mismatch -> refused
# ---------------------------------------------------------------------------

def test_bypass7_diff_swap_after_approval_refused():
    approved_hash = approval.staged_diff_hash("approved diff body")
    token = approval.make_token(JKR_KEY, approved_hash, DELTA, TIER, JOB)
    # the maintainer approved `approved_hash`; the agent then stages a DIFFERENT diff:
    swapped_hash = approval.staged_diff_hash("malicious swapped diff body")
    v = approval.verify_token(JKR_KEY, token, swapped_hash, DELTA, TIER, JOB)
    assert v.ok is False


def test_bypass7_same_diff_still_verifies():
    h = approval.staged_diff_hash("approved diff body")
    token = approval.make_token(JKR_KEY, h, DELTA, TIER, JOB)
    assert approval.verify_token(JKR_KEY, token, h, DELTA, TIER, JOB).ok is True


def test_bypass7_token_is_single_use():
    h = approval.staged_diff_hash("d")
    token = approval.make_token(JKR_KEY, h, DELTA, TIER, JOB)
    used = set()
    assert approval.verify_token(JKR_KEY, token, h, DELTA, TIER, JOB, used_log=used).ok is True
    assert approval.verify_token(JKR_KEY, token, h, DELTA, TIER, JOB, used_log=used).ok is False


# ---------------------------------------------------------------------------
# Supporting substrate: machine-readable gate verdict (Tier-A keys on its exit code)
# ---------------------------------------------------------------------------

def _write_min_csvs(d, dup=False, dangle=False):
    nodes = pd.DataFrame({"id": ["O1", "O1" if dup else "O2"], "schema": ["Organization", "Organization"],
                          "name": ["A", "B"], "status": ["", ""], "notes": ["", ""]})
    src = "O1" if not dangle else "O90404"
    # vocabulary verbs: gate check #7 holds a placeholder verb RED
    edges = pd.DataFrame({"edge_id": ["E1"], "source": [src], "target": ["O2"],
                          "relationship_canonical": ["OWNS"], "source_ids": ["S1"], "notes": [""]})
    leaf = pd.DataFrame({"edge_id": ["E2"], "source": ["O1"], "target": ["O2"],
                         "relationship_canonical": ["HOLDS_ASSET"], "source_ids": [""], "notes": [""]})
    deals = pd.DataFrame({"id": ["D1"], "notes": [""]})
    docs = pd.DataFrame({"id": ["S1"], "notes": [""]})
    for name, df in [("nodes_v2.csv", nodes), ("edges_v2.csv", edges),
                     ("edges_v2_leaf.csv", leaf), ("deals_v2.csv", deals),
                     ("documents_v2.csv", docs)]:
        df.to_csv(d / name, index=False)


def test_gate_green_on_clean_synthetic(tmp_path):
    _write_min_csvs(tmp_path)
    res = gate.run_checks(gate.load(str(tmp_path)))
    assert res.green is True


def test_gate_red_on_duplicate_id(tmp_path):
    _write_min_csvs(tmp_path, dup=True)
    res = gate.run_checks(gate.load(str(tmp_path)))
    assert res.green is False


def test_gate_red_on_dangling_reference(tmp_path):
    _write_min_csvs(tmp_path, dangle=True)
    res = gate.run_checks(gate.load(str(tmp_path)))
    assert res.green is False


def test_gate_cli_exit_code_machine_readable(tmp_path):
    _write_min_csvs(tmp_path)
    r = subprocess.run([sys.executable, str(ROOT / "gate.py"), "--dir", str(tmp_path)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert "GATE: GREEN" in r.stdout
    _write_min_csvs(tmp_path, dup=True)
    r = subprocess.run([sys.executable, str(ROOT / "gate.py"), "--dir", str(tmp_path)],
                       capture_output=True, text=True)
    assert r.returncode != 0
    assert "GATE: RED" in r.stdout


# ---------------------------------------------------------------------------
# Supporting substrate: commit wrapper hygiene (scoped add, AI-trailer strip, clean tree)
# ---------------------------------------------------------------------------

def test_commit_wrapper_strips_ai_trailer():
    msg = ("Real change line\n\nCo-Authored-By: Claude <noreply@example.org>\n"
           "\xf0\x9f\xa4\x96 Generated with Claude Code")
    out = commit_guard.sanitize_message(msg)
    assert "Co-Authored-By" not in out and "Generated with" not in out
    assert "Real change line" in out


def test_commit_wrapper_rejects_broad_add():
    assert commit_guard.scoped_add_ok(["git", "add", "-A"])[0] is False
    assert commit_guard.scoped_add_ok(["git", "add", "."])[0] is False
    assert commit_guard.scoped_add_ok(["git", "add", "--all"])[0] is False
    assert commit_guard.scoped_add_ok(["git", "add", "tools/x.py", "wt/y.py"])[0] is True


def test_commit_wrapper_requires_clean_tree_for_canon():
    d = commit_guard.commit_decision(
        canon_staged=True, tier="A", auto=True, token_ok=True, working_tree_clean=False)
    assert d.allow is False


def test_commit_wrapper_tier_a_flag_alone_REFUSED_d2():
    # D2: tier_a.classify runs at the boundary, so a self-asserted --tier A --auto
    # flag WITHOUT a verified predicate is refused.
    d = commit_guard.commit_decision(
        canon_staged=True, tier="A", auto=True, token_ok=False, working_tree_clean=True)
    assert d.allow is False
    assert "predicate" in d.reason


def test_commit_wrapper_tier_a_allowed_with_VERIFIED_predicate():
    d = commit_guard.commit_decision(
        canon_staged=True, tier="A", auto=True, token_ok=False, working_tree_clean=True,
        predicate_ok=True)
    assert d.allow is True


def test_commit_wrapper_tier_b_allowed_with_token():
    d = commit_guard.commit_decision(
        canon_staged=True, tier="B", auto=False, token_ok=True, working_tree_clean=True)
    assert d.allow is True


def test_commit_wrapper_receipt_allows_run_approved_commit_d1():
    # D1: the run's one approval covers the commit leg when a validated
    # safe-apply receipt binds the staged canon to the gated apply.
    d = commit_guard.commit_decision(
        canon_staged=True, tier="B", auto=False, token_ok=False, working_tree_clean=True,
        receipt_ok=True)
    assert d.allow is True
    assert "receipt" in d.reason.lower()


def test_commit_wrapper_receipt_does_not_override_dirty_tree():
    d = commit_guard.commit_decision(
        canon_staged=True, tier="B", auto=False, token_ok=False, working_tree_clean=False,
        receipt_ok=True)
    assert d.allow is False


def test_tier_a_predicate_ok_requires_evidence_and_full_qualification():
    # no evidence -> refused
    ok, why = commit_guard.tier_a_predicate_ok([])
    assert ok is False
    # a fully-qualified Tier-A field backfill -> verified
    good = {"op": "field_backfill", "field": "jurisdiction", "old_value": "",
            "new_value": "us-de", "source_kind": "canonical", "has_prior_value": False,
            "gate_green": True, "bak_roundtrip": True, "rows_in_run": 1, "blast_cap": 10}
    ok, why = commit_guard.tier_a_predicate_ok([good])
    assert ok is True
    # any add_row in the evidence -> the whole claim fails (>= Tier B)
    ok, why = commit_guard.tier_a_predicate_ok([good, {"op": "add_row"}])
    assert ok is False


def test_receipt_ok_validation_sha_binding_and_gate():
    receipt = {"applied": True, "gate": "GREEN",
               "files": {"nodes_v2.csv": {"sha256_after": "abc123"}}}
    shas = {"data/nodes_v2.csv": "abc123"}
    ok, why = commit_guard.receipt_ok(receipt, ["data/nodes_v2.csv"], lambda p: shas[p])
    assert ok is True
    # sha mismatch (post-apply edit) -> refused
    ok, why = commit_guard.receipt_ok(receipt, ["data/nodes_v2.csv"], lambda p: "OTHER")
    assert ok is False and "sha mismatch" in why
    # gate not GREEN -> refused
    red = dict(receipt, gate="RED")
    ok, why = commit_guard.receipt_ok(red, ["data/nodes_v2.csv"], lambda p: shas[p])
    assert ok is False
    # a staged canon file the receipt does not cover -> refused
    ok, why = commit_guard.receipt_ok(receipt, ["data/edges_v2.csv"], lambda p: "abc123")
    assert ok is False and "not covered" in why
    # not-applied receipt -> refused
    ok, why = commit_guard.receipt_ok(dict(receipt, applied=False),
                                      ["data/nodes_v2.csv"], lambda p: shas[p])
    assert ok is False


# ---------------------------------------------------------------------------
# Supporting substrate: independent post-commit detective digest (detection surface)
# ---------------------------------------------------------------------------

def test_digest_is_deterministic_and_complete():
    meta = dict(commit="abc123", timestamp="2026-06-21T12:00:00-0700",
                files=["data/nodes_v2.csv"], rows_added=0, rows_changed=3,
                tier="B", abc_class="B", diff_hash="deadbeef")
    a = digest.build_digest(meta)
    b = digest.build_digest(dict(meta))
    assert a == b  # deterministic (hook-authored, not agent-authored)
    for token in ("data/nodes_v2.csv", "deadbeef", "tier", "abc123"):
        assert token in a


# ---------------------------------------------------------------------------
# Supporting substrate: staged deny-rule set covers the file-tool write vectors
# ---------------------------------------------------------------------------

def test_staged_deny_rules_cover_protected_write_paths():
    rules = staged_config.proposed_deny_rules()
    joined = " ".join(rules)
    for needle in ("data/*.csv", ".git/", "tools/hooks/", "tools/security/",
                   ".claude/settings.json"):
        assert needle in joined, needle


def test_staged_config_renders_post_commit_digest_hook():
    hook = staged_config.proposed_post_commit_hook()
    assert "data/" in hook and "digest" in hook.lower()
