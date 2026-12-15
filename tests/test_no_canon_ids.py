"""No identifier of the private graph appears in this tree. The private instance keys its five tables
with a letter and three or more digits (P for a person, O for an organization, E for an edge, S for a
source document, D for a deal). The synthetic demo graph under demo/ uses the same form on invented
entities, and so do the example rows of the other paths in ID_SPACE, whose ids sit in the demo range
(five digits beginning with 9). Those paths are the only places the pattern is allowed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"\b[POESD]\d{3,}\b")
ID_SPACE = (
    "demo/",
    "docs/ER_Anchor_Taxonomy.md",
    "docs/FtM_Schema_Map_2026-06-15.md",
    "docs/worked_hypothesis_brief.md",
    "inputs/questions/harbor-street",
    "schema/",
    "tests/",
    "tests/fixtures/eval_golden_pairs.csv",
    "wt/ftm_export/__main__.py",
    "wt/ftm_export/docker/",
    "wt/graph/anchor_taxonomy.py",
)


def text_files(root):
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts or ".pytest_cache" in p.parts or "__pycache__" in p.parts or not p.is_file():
            continue
        data = p.read_bytes()
        if b"\x00" in data[:8000]:
            continue
        yield p.relative_to(root).as_posix(), data.decode("utf-8", errors="replace")


def test_no_private_graph_identifier_outside_the_demo_graph():
    """plugin/ holds byte-for-byte copies of root files (tests/test_plugin_folder.py), so a copy keeps its root file's
    place in ID_SPACE, and a file under plugin/ that copies no such path is read like any other."""
    hits = []
    for rel, text in text_files(ROOT):
        if rel.startswith(ID_SPACE) or (rel.startswith("plugin/") and rel[len("plugin/"):].startswith(ID_SPACE)):
            continue
        for n, line in enumerate(text.split("\n"), 1):
            for m in PATTERN.finditer(line):
                hits.append("%s:%d:%s" % (rel, n, m.group(0)))
    assert hits == [], "graph identifiers outside demo/: " + ", ".join(hits)


DEMO_RANGE = re.compile(r"^[POESD]9\d{4}$")


def test_every_id_under_tests_sits_in_the_demo_range():
    """A test or a fixture may carry the id form, since the code under test reads it, and only in the range
    the demo graph owns. An id outside the range is a row someone copied from a graph of their own."""
    hits = []
    for rel, text in text_files(ROOT):
        if not rel.startswith("tests/"):
            continue
        for n, line in enumerate(text.split("\n"), 1):
            for m in PATTERN.finditer(line):
                if not DEMO_RANGE.match(m.group(0)):
                    hits.append("%s:%d:%s" % (rel, n, m.group(0)))
    assert hits == [], "ids outside the demo range: " + ", ".join(hits)
