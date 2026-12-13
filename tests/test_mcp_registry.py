"""The official MCP Registry manifest (server.json), held on the files.

The catalogue server is distributed as a signed GitHub release wheel and runs locally over stdio, with no PyPI package
and no hosted server. server.json therefore follows the registry's custom-installation pattern (websiteUrl pointing to
docs/catalogue_server.md, no packages or remotes) and stays in version lockstep with the other manifests. Nothing here
contacts the registry or uses a key."""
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
    for disallowed in ("packages", "remotes"):
        if disallowed in data:
            out.append("declares %s; this server uses the websiteUrl custom-installation pattern" % disallowed)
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


def test_server_json_meets_schema_and_custom_install_rules():
    version = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]
    assert manifest_faults(manifest(), version) == []


def test_server_json_names_the_org_namespace_and_display_title():
    data = manifest()
    assert data["name"] == "org.latentrace/financial-osint"
    assert data["title"] == "Latent Trace Financial OSINT"


def test_server_json_version_matches_all_manifests_and_guide_wheel():
    versions = declared_versions()
    assert len(set(versions.values())) == 1, versions
    version = versions["server.json"]
    guide = (ROOT / WEBSITE_PATH).read_text(encoding="utf-8")
    wheel = "releases/download/v%s/latentrace_toolkit-%s-py3-none-any.whl" % (version, version)
    assert wheel in guide


def test_server_json_website_target_exists_in_this_tree():
    website = manifest()["websiteUrl"]
    assert website.startswith(BLOB_PREFIX)
    rel = website[len(BLOB_PREFIX):]
    assert (ROOT / rel).is_file(), rel


def test_server_json_reads_the_licence_the_rule_gives_it():
    assert licence_of("server.json") == "Apache-2.0"


def test_manifest_faults_catches_overlong_description_drift_and_packages():
    base = manifest()
    version = base["version"]
    too_long = dict(base, description="x" * 101)
    assert any("description" in f for f in manifest_faults(too_long, version))
    drifted = dict(base, version="0.0.0")
    assert any("version" in f for f in manifest_faults(drifted, version))
    with_pkg = dict(base, packages=[{"registryType": "pypi", "identifier": "x", "transport": {"type": "stdio"}}])
    assert any("packages" in f for f in manifest_faults(with_pkg, version))
    with_remote = dict(base, remotes=[{"type": "streamable-http", "url": "https://example.org/mcp"}])
    assert any("remotes" in f for f in manifest_faults(with_remote, version))
