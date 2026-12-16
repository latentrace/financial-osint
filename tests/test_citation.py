"""The two citation files: CITATION.cff, which GitHub reads for its "Cite this repository" box, and .zenodo.json, the
metadata a Zenodo record of a release copies. Each states the toolkit's whole licence expression, the package's terms
and the mark's, and neither puts it in a typed licence field that cannot hold it: CFF 1.2.0's `license` takes ids
from the SPDX list and reads several as OR, and Zenodo's `license` takes one id from its own vocabulary. So
CITATION.cff has no `license` key and states the expression in its abstract, and .zenodo.json gives Zenodo's
`other-open` and states the expression in its notes. A version either file declares is the package's.

The CFF file is read line by line, without a YAML parser, so these tests need nothing the toolkit does not install.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFF = ROOT / "CITATION.cff"
ZENODO = ROOT / ".zenodo.json"
MARK_LICENCE = "LicenseRef-LatentTrace-Mark"
REPOSITORY = "https://github.com/latentrace/financial-osint"


def pyproject_field(name):
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return re.search(r'^%s = "([^"]+)"' % name, text, re.M).group(1)


def expression():
    """The package's licence and the mark's, as plugin.json states them (tests/test_plugin.py)."""
    return "%s AND %s" % (pyproject_field("license"), MARK_LICENCE)


def cff_keys():
    """The top-level keys of CITATION.cff and each one's value on its own line, quotes taken off."""
    keys = {}
    for line in CFF.read_text(encoding="utf-8").splitlines():
        m = re.match(r'([a-z][a-z-]*):\s*(.*)$', line)
        if m:
            keys[m.group(1)] = m.group(2).strip().strip('"')
    return keys


def test_the_citation_file_states_the_whole_licence_in_its_abstract():
    keys = cff_keys()
    assert keys["cff-version"] == "1.2.0"
    assert expression() in keys["abstract"]
    assert "license" not in keys, "CFF's license field reads several ids as OR, and holds no LicenseRef id"


def test_the_citation_file_names_the_repository_and_the_page():
    keys = cff_keys()
    assert keys["repository-code"] == REPOSITORY
    assert keys["url"] == "https://latentrace.org/toolkit"


def test_the_zenodo_metadata_states_the_whole_licence_in_its_notes():
    data = json.loads(ZENODO.read_text(encoding="utf-8"))
    assert data["license"] == "other-open"
    assert expression() in data["notes"]
    assert REPOSITORY + "/blob/main/REUSE.toml" in data["notes"]
    assert data["upload_type"] == "software"


def test_the_two_files_carry_the_same_title_and_keywords():
    data = json.loads(ZENODO.read_text(encoding="utf-8"))
    text = CFF.read_text(encoding="utf-8")
    assert cff_keys()["title"] == data["title"]
    listed = re.findall(r'^  - (.+)$', text.split("keywords:", 1)[1], re.M)
    assert listed == data["keywords"]


def test_any_version_either_file_declares_is_the_packages():
    version = pyproject_field("version")
    assert cff_keys()["version"] == version
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", cff_keys()["date-released"])
    data = json.loads(ZENODO.read_text(encoding="utf-8"))
    assert data.get("version", version) == version
