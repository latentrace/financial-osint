"""wt.graph.superseded - the stop on the pre-SAFE-MERGE merge appliers (2026-10-04).

merge_safe2.py, merge_security.py and three earlier dedup appliers ran their
dedup passes in June 2026. Each is a run-on-execute script that writes canon with pandas (LF line
endings, outside the receipt boundary), and wt.security.safe_merge now owns merges and edge dedups. A rerun against canon is never right, so each calls refuse_live_canon()
before it reads anything. Their frozen tests point wt.paths at a tmp dir and still drive them.
"""
import pathlib
import sys

from wt import paths

LIVE_DATA = pathlib.Path(__file__).resolve().parents[2] / "data"


def refuse_live_canon(script):
    """sys.exit with a SUPERSEDED message when the nodes or edge path the script reads and writes
    resolves into this checkout's data/ directory (every one of the five reads all three)."""
    live = LIVE_DATA.resolve()
    hits = [str(p) for p in (paths.NODES, paths.EDGES, paths.EDGES_LEAF)
            if pathlib.Path(p).resolve().parent == live]
    if hits:
        sys.exit("SUPERSEDED: %s applied its dedup pass in 2026-06 and is superseded by "
                 "wt.security.safe_merge; it refuses to run against "
                 "canon (%s)." % (script, ", ".join(hits)))
