"""tools/commit_canon.py canon-isolation pre-flight.

A pathspec
commit cannot carry an untracked file or a worktree-only edit, so those are not churn. What
refuses: a canonical CSV outside the staged set in any state (a second lane's canon write
in flight), and a path outside the set that is staged in the index (a bare commit would sweep
it). Pure function, no git. Root script -> load by path (repo idiom)."""
import importlib.util
import pathlib

_CC = pathlib.Path(__file__).resolve().parents[1] / "tools" / "commit_canon.py"
_spec = importlib.util.spec_from_file_location("commit_canon", _CC)
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)

STAGED = ["data/nodes_v2.csv", "data/edges_v2.csv", "docs/CHANGELOG_v1_to_v2.md",
          "docs/kickoffs/Kickoff_X_2026-09-10.md", "work/x/receipt_final.json"]


def test_untracked_and_worktree_only_edits_outside_the_set_do_not_block():
    porcelain = "\n".join([
        "M  data/nodes_v2.csv",                       # staged, in the set
        "M  data/edges_v2.csv",
        "A  docs/kickoffs/Kickoff_X_2026-09-10.md",
        " M tools/board/latentrace_board.html",       # worktree-only edit, another lane
        " M docs/session-handoffs/Session_Handoff_2026-01-01.md",
        "?? inputs/live_feed/",                    # untracked folder
        "?? work/scratch.txt",
    ])
    assert cc.unrelated_changes(porcelain, STAGED) == []


def test_a_canon_file_outside_the_set_blocks_in_any_state():
    worktree = "M  data/nodes_v2.csv\n M data/documents_v2.csv\n"
    assert cc.unrelated_changes(worktree, STAGED) == ["data/documents_v2.csv"]
    index = "M  data/nodes_v2.csv\nM  data/documents_v2.csv\n"
    assert cc.unrelated_changes(index, STAGED) == ["data/documents_v2.csv"]
    leaf = "M  data/nodes_v2.csv\n M data/edges_v2_leaf.csv\n"
    assert cc.unrelated_changes(leaf, STAGED) == ["data/edges_v2_leaf.csv"]


def test_an_index_staged_path_outside_the_set_blocks():
    porcelain = "M  data/nodes_v2.csv\nA  docs/some_other_lane_doc.md\n"
    assert cc.unrelated_changes(porcelain, STAGED) == ["docs/some_other_lane_doc.md"]
    porcelain = "M  data/nodes_v2.csv\nD  tools/old.py\n"
    assert cc.unrelated_changes(porcelain, STAGED) == ["tools/old.py"]


def test_rename_reports_the_destination_path():
    porcelain = "M  data/nodes_v2.csv\nR  docs/a.md -> docs/b.md\n"
    assert cc.unrelated_changes(porcelain, STAGED) == ["docs/b.md"]


def test_the_staged_set_itself_is_never_unrelated():
    porcelain = "\n".join("M  " + p for p in STAGED)
    assert cc.unrelated_changes(porcelain, STAGED) == []
    assert cc.unrelated_changes("", STAGED) == []


def test_backslash_paths_normalise():
    porcelain = "M  data/nodes_v2.csv\n M tools\\board\\latentrace_board.html\nM  docs\\other.md\n"
    assert cc.unrelated_changes(porcelain, STAGED) == ["docs/other.md"]
