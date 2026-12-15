"""The repository says who holds it and under what terms, in one map. Documents, the catalogue and the pattern
library are CC BY 4.0, and everything else is Apache-2.0. A later entry in REUSE.toml wins for a path both match."""
import fnmatch
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOLDER = "Latent Trace"
CONTACT = "info@latentrace.org"


def annotations():
    return tomllib.loads((ROOT / "REUSE.toml").read_text(encoding="utf-8"))["annotations"]


def licence_of(path):
    found = None
    for entry in annotations():
        globs = entry["path"] if isinstance(entry["path"], list) else [entry["path"]]
        if any(fnmatch.fnmatchcase(path, g) for g in globs):
            found = entry["SPDX-License-Identifier"]
    return found


def test_everything_defaults_to_apache_under_the_holders_name():
    first = annotations()[0]
    assert first["path"] == "**" and first["SPDX-License-Identifier"] == "Apache-2.0"
    assert HOLDER in first["SPDX-FileCopyrightText"]


def test_each_path_class_reads_the_licence_the_rule_gives_it():
    want = {
        "docs/sources/data_catalogue.csv": "CC-BY-4.0",
        "docs/PROJECT_INSTRUCTIONS.md": "CC-BY-4.0",
        "inputs/patterns/patterns.csv": "CC-BY-4.0",
        "schema/nodes.md": "CC-BY-4.0",
        "README.md": "CC-BY-4.0",
        "skills/lt-deck/SKILL.md": "Apache-2.0",
        "skills/lt-deck/template/deck.js": "Apache-2.0",
        "inputs/screens/one.sql": "Apache-2.0",
        "wt/paths.py": "Apache-2.0",
        "demo/data/nodes_v2.csv": "Apache-2.0",
    }
    for path, licence in want.items():
        assert licence_of(path) == licence, path


def test_the_plugin_folders_copies_read_the_licence_of_the_root_file():
    """plugin/ holds copies of root files and no REUSE.toml of its own, since a plugin directory refuses a plugin file
    that names the icon and the map names it by a glob. So this map names each copy with its original's licence."""
    plugin = ROOT / "plugin"
    copies = [p.relative_to(plugin).as_posix() for p in plugin.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    assert copies and "REUSE.toml" not in copies
    for rel in copies:
        assert licence_of("plugin/" + rel) == licence_of(rel), rel


def test_third_party_paths_keep_their_own_terms_and_the_notice_names_them():
    assert licence_of("docs/ftm_model_reference.md") == "MIT"
    assert licence_of("tools/dossier_build/fonts/ChakraPetch-Bold.ttf") == "OFL-1.1"
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Copyright 2026 " + HOLDER in notice
    for name in ("followthemoney", "Chakra Petch", "Contributor Covenant", "Developer Certificate of Origin"):
        assert name in notice, name


def test_the_notice_carries_the_mit_text_the_generated_reference_owes():
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    for line in ("Copyright (c) 2017-2024 Journalism Development Network, Inc.",
                 "Copyright (c) 2025 OpenSanctions Datenbanken GmbH",
                 "Permission is hereby granted, free of charge",
                 'THE SOFTWARE IS PROVIDED "AS IS"'):
        assert line in notice, line


def test_the_notice_says_no_claim_of_accuracy_is_made():
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "makes no claim about the\naccuracy" in notice and "Check every source" in notice


def test_the_project_documents_agree_on_the_holder_the_contact_and_the_sign_off():
    for name in ("SECURITY.md", "CODE_OF_CONDUCT.md"):
        assert CONTACT in (ROOT / name).read_text(encoding="utf-8"), name
    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "known identity" in contributing and "real name" not in contributing and "REUSE.toml" in contributing
    assert "holds its copyright" in (ROOT / "GOVERNANCE.md").read_text(encoding="utf-8")
