"""The official MCP Registry manifest (server.json), held on the files.

The catalogue server runs locally over stdio from its own PyPI package (tools/catalogue_package.py), and there is no
hosted server. server.json therefore declares that one package, at the release's version, and no remote, and stays in
version lockstep with the other manifests. It names no registryBaseUrl: VS Code's gallery install fails on one for a
pypi package. It passes uv `--python 3.13`, since uvx on a machine whose own Python is older otherwise refuses the
package in place of fetching one. Nothing here contacts the registry or uses a key."""
import fnmatch
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "server.json"
PYPROJECT = ROOT / "pyproject.toml"
CLAUDE_MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
AG_MANIFEST = ROOT / ".antigravity-plugin" / "plugin.json"

SCHEMA_URL = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
REPO_URL = "https://github.com/latentrace/financial-osint"
BLOB_PREFIX = REPO_URL + "/blob/main/"
WEBSITE_PATH = "docs/catalogue_server.md"
# Top-level ServerDetail properties in the 2025-12-11 server.schema.json, read 2026-12-13.
SCHEMA_PROPERTIES = (
    "$schema", "_meta", "description", "icons", "name", "packages", "remotes", "repository", "title", "version",
    "websiteUrl",
)
PACKAGE = "latentrace-financial-osint-mcp"
ICON = ".claude-plugin/icon.png"
RAW_PREFIX = "https://raw.githubusercontent.com/latentrace/financial-osint/"
NAME_PATTERN = r"^[a-zA-Z0-9.-]+/[a-zA-Z0-9._-]+$"


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def manifest_faults(data, expected_version):
    """What in an MCP Registry server.json departs from the schema and this repository's distribution rules."""
    out = ["not a property of the schema: %s" % k for k in data if k not in SCHEMA_PROPERTIES]
    if data.get("$schema") != SCHEMA_URL:
        out.append("unexpected $schema: %r" % data.get("$schema"))
    name = str(data.get("name", ""))
    if not re.fullmatch(NAME_PATTERN, name) or not name.startswith("org.latentrace/"):
        out.append("name fails reverse-DNS namespace check: %r" % name)
    title = str(data.get("title", ""))
    if not (1 <= len(title) <= 100):
        out.append("title must be 1..100 characters, got %d" % len(title))
    description = str(data.get("description", ""))
    if not (1 <= len(description) <= 100):
        out.append("description must be 1..100 characters, got %d" % len(description))
    if data.get("version") != expected_version:
        out.append("version %r disagrees with %r" % (data.get("version"), expected_version))
    repo = data.get("repository") or {}
    if repo.get("url") != REPO_URL or repo.get("source") != "github":
        out.append("repository does not point to %s on github" % REPO_URL)
    website = str(data.get("websiteUrl", ""))
    if not website.startswith("https://") or website != BLOB_PREFIX + WEBSITE_PATH:
        out.append("websiteUrl must point to %s%s" % (BLOB_PREFIX, WEBSITE_PATH))
    want = {"registryType": "pypi", "identifier": PACKAGE, "version": expected_version, "runtimeHint": "uvx",
            "runtimeArguments": [{"type": "named", "name": "--python", "value": "3.13"}], "transport": {"type": "stdio"}}
    if data.get("packages") != [want]:
        out.append("packages must be the one entry %r" % want)
    if [i.get("src") for i in data.get("icons", [])] != ["%sv%s/%s" % (RAW_PREFIX, expected_version, ICON)]:
        out.append("icons must be the one mark at the release's tag")
    if "remotes" in data:
        out.append("declares remotes; this server runs on the reader's own machine")
    return out


def licence_of(path):
    found = None
    for entry in tomllib.loads((ROOT / "REUSE.toml").read_text(encoding="utf-8"))["annotations"]:
        globs = entry["path"] if isinstance(entry["path"], list) else [entry["path"]]
        if any(fnmatch.fnmatchcase(path, g) for g in globs):
            found = entry["SPDX-License-Identifier"]
    return found


def declared_versions():
    return {
        "pyproject.toml": tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"],
        ".claude-plugin/plugin.json": json.loads(CLAUDE_MANIFEST.read_text(encoding="utf-8"))["version"],
        ".antigravity-plugin/plugin.json": json.loads(AG_MANIFEST.read_text(encoding="utf-8"))["version"],
        "server.json": manifest()["version"],
    }


def test_server_json_meets_schema_and_package_rules():
    version = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]
    assert manifest_faults(manifest(), version) == []


def test_server_json_names_the_org_namespace_and_display_title():
    data = manifest()
    assert data["name"] == "org.latentrace/financial-osint"
    assert data["title"] == "Latent Trace Financial OSINT"


def test_server_json_version_matches_all_manifests_and_the_guide():
    versions = declared_versions()
    assert len(set(versions.values())) == 1, versions
    version = versions["server.json"]
    guide = (ROOT / WEBSITE_PATH).read_text(encoding="utf-8")
    assert "%s@%s" % (PACKAGE, version) in guide


def test_the_package_entry_is_the_package_the_release_builds_and_the_icon_is_in_the_tree():
    from tools import catalogue_package
    assert catalogue_package.NAME == PACKAGE
    assert (ROOT / ICON).read_bytes()[16:24] == (1024).to_bytes(4, "big") * 2


def test_server_json_website_target_exists_in_this_tree():
    website = manifest()["websiteUrl"]
    assert website.startswith(BLOB_PREFIX)
    rel = website[len(BLOB_PREFIX):]
    assert (ROOT / rel).is_file(), rel


def test_server_json_reads_the_licence_the_rule_gives_it():
    assert licence_of("server.json") == "Apache-2.0"


def test_manifest_faults_catches_overlong_description_drift_and_a_wrong_package():
    base = manifest()
    version = base["version"]
    too_long = dict(base, description="x" * 101)
    assert any("description" in f for f in manifest_faults(too_long, version))
    drifted = dict(base, version="0.0.0")
    assert any("version" in f for f in manifest_faults(drifted, version))
    entry = base["packages"][0]
    for wrong in (dict(entry, identifier="x"), dict(entry, version="0.0.0"), dict(entry, registryBaseUrl="https://pypi.org")):
        assert any("packages" in f for f in manifest_faults(dict(base, packages=[wrong]), version)), wrong
    assert any("packages" in f for f in manifest_faults({k: v for k, v in base.items() if k != "packages"}, version))
    with_remote = dict(base, remotes=[{"type": "streamable-http", "url": "https://example.org/mcp"}])
    assert any("remotes" in f for f in manifest_faults(with_remote, version))
