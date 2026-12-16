"""The release workflow's own steps (.github/release/release.py): the tag must name the version every manifest declares,
two builds must match byte for byte, SHA256SUMS is in the form `sha256sum -c` reads, and the notes list every changed
file under hooks/, tools/hooks/, .claude-plugin/ and .claude/ since the previous tag, on a throwaway repository.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "release" / "release.py"
_spec = importlib.util.spec_from_file_location("release_steps", SCRIPT)
release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release)

needs_git = pytest.mark.skipif(not shutil.which("git"), reason="no git on this machine")


def tree(folder, version="0.2.0", plugin_version=None):
    (folder / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (folder / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "%s"\n' % version, encoding="utf-8")
    (folder / ".claude-plugin" / "plugin.json").write_text(json.dumps({"version": plugin_version or version}),
                                                           encoding="utf-8")
    return folder


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.org", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(repo)] + list(args), env=env, check=True, capture_output=True)


def test_the_tree_s_own_versions_agree():
    v = release.versions()
    assert len(set(v.values())) == 1, v


def test_a_tag_naming_the_declared_version_passes(tmp_path):
    assert release.check_tag("v0.2.0", tree(tmp_path)) == []


@pytest.mark.parametrize("tag", ["0.2.0", "v0.2", "v0.2.0-rc1", "v0.2.0 ", "v0.2.0\n", "v0.2.0;x", "v" + chr(0x660) + ".2.0", "release"])
def test_a_tag_of_another_shape_stops_the_release(tmp_path, tag):
    assert release.check_tag(tag, tree(tmp_path)) != []


def test_a_tag_that_disagrees_with_a_manifest_stops_the_release(tmp_path):
    assert release.check_tag("v0.3.0", tree(tmp_path)) != []
    problems = release.check_tag("v0.2.0", tree(tmp_path, plugin_version="0.1.9"))
    assert problems == [".claude-plugin/plugin.json says 0.1.9, the tag says 0.2.0"]


def test_a_citation_file_that_disagrees_with_the_tag_stops_the_release(tmp_path):
    """CITATION.cff joins the manifests when it stands, read by its one top-level version line."""
    folder = tree(tmp_path)
    (folder / "CITATION.cff").write_text('cff-version: 1.2.0\ntitle: "x"\nversion: "0.2.0"\n', encoding="utf-8")
    assert release.check_tag("v0.2.0", folder) == []
    (folder / "CITATION.cff").write_text('cff-version: 1.2.0\ntitle: "x"\nversion: "0.1.9"\n', encoding="utf-8")
    assert release.check_tag("v0.2.0", folder) == ["CITATION.cff says 0.1.9, the tag says 0.2.0"]
    (folder / "CITATION.cff").write_text('cff-version: 1.2.0\ntitle: "x"\n', encoding="utf-8")
    assert release.check_tag("v0.2.0", folder) == ["CITATION.cff says no version line, the tag says 0.2.0"]


def test_a_registry_entry_that_disagrees_with_the_tag_stops_the_release(tmp_path):
    """server.json names the version a client installs from PyPI, so both of its versions join the manifests."""
    folder = tree(tmp_path)
    entry = {"version": "0.2.0", "packages": [{"identifier": "x-mcp", "version": "0.2.0"}]}
    (folder / "server.json").write_text(json.dumps(entry), encoding="utf-8")
    assert release.check_tag("v0.2.0", folder) == []
    entry["packages"][0]["version"] = "0.1.9"
    (folder / "server.json").write_text(json.dumps(entry), encoding="utf-8")
    assert release.check_tag("v0.2.0", folder) == ["server.json, x-mcp says 0.1.9, the tag says 0.2.0"]


def test_two_matching_builds_pass_and_a_byte_of_difference_stops(tmp_path):
    for sub, body in (("a", b"wheel"), ("b", b"wheel"), ("c", b"wheel!")):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "x-0.2.0-py3-none-any.whl").write_bytes(body)
    assert release.same(tmp_path / "a", tmp_path / "b") == ("x-0.2.0-py3-none-any.whl", hashlib.sha256(b"wheel").hexdigest())
    with pytest.raises(SystemExit):
        release.same(tmp_path / "a", tmp_path / "c")


def test_sums_are_in_the_form_sha256sum_reads(tmp_path):
    (tmp_path / "x-0.2.0-py3-none-any.whl").write_bytes(b"wheel")
    assert release.sums(tmp_path) == "%s  x-0.2.0-py3-none-any.whl\n" % hashlib.sha256(b"wheel").hexdigest()


def test_the_bundle_is_compared_and_summed_beside_the_wheel(tmp_path):
    """The project bundle is built twice like the wheel, and SHA256SUMS lists both, by name."""
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "latentrace-0.2.0-project.zip").write_bytes(b"zip")
    assert release.same(tmp_path / "a", tmp_path / "b", "*-project.zip") == (
        "latentrace-0.2.0-project.zip", hashlib.sha256(b"zip").hexdigest())
    (tmp_path / "a" / "x-0.2.0-py3-none-any.whl").write_bytes(b"wheel")
    (tmp_path / "a" / "stray.zip").write_bytes(b"not an asset")
    assert release.sums(tmp_path / "a") == "%s  latentrace-0.2.0-project.zip\n%s  x-0.2.0-py3-none-any.whl\n" % (
        hashlib.sha256(b"zip").hexdigest(), hashlib.sha256(b"wheel").hexdigest())


@needs_git
def test_the_notes_list_what_runs_on_a_user_s_machine(tmp_path):
    repo = tree(tmp_path)
    (repo / "hooks").mkdir()
    (repo / "hooks" / "gate.py").write_text("one\n", encoding="utf-8")
    (repo / "README.md").write_text("one\n", encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "first")
    git(repo, "tag", "v0.1.0")
    first = release.notes("v0.1.0", repo)
    assert "in this first release" in first and "`A hooks/gate.py`" in first and ".claude-plugin/plugin.json" in first
    (repo / "hooks" / "gate.py").write_text("two\n", encoding="utf-8")
    (repo / "README.md").write_text("two\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "second")
    git(repo, "tag", "v0.2.0")
    second = release.notes("v0.2.0", repo)
    assert "since v0.1.0" in second and "`M hooks/gate.py`" in second and "README" not in second
    git(repo, "commit", "-q", "--allow-empty", "-m", "third")
    git(repo, "tag", "v0.2.1")
    assert "No file under" in release.notes("v0.2.1", repo)


@needs_git
def test_the_notes_list_a_change_to_the_guard_the_hooks_load(tmp_path):
    """hooks/injection_gate.py and hooks/commit_claim.py load tools/hooks/ by path, so a change there runs at every shell
    command and every stop, and the notes name it (the editorial judge)."""
    repo = tree(tmp_path)
    (repo / "tools" / "hooks").mkdir(parents=True)
    (repo / "tools" / "hooks" / "pretooluse_guard.py").write_text("one\n", encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "first")
    git(repo, "tag", "v0.1.0")
    (repo / "tools" / "hooks" / "pretooluse_guard.py").write_text("two\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "second")
    git(repo, "tag", "v0.2.0")
    assert "`M tools/hooks/pretooluse_guard.py`" in release.notes("v0.2.0", repo)


def test_the_workflow_calls_only_steps_the_script_has():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    called = set(re.findall(r"release\.py (\S+)", text))
    assert called == {"check-tag", "same", "sums", "notes"}
