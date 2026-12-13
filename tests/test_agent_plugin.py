"""The root-level Agent Plugins v1.0.0 manifest (plugin.json) for Awesome Copilot marketplace submission, held on the
files. Agent Plugins v1.0.0 uses a closed root manifest and fixed directory discovery (skills/*/SKILL.md, optional
mcp.json), leaving .claude-plugin/, .antigravity-plugin/, .agents/skills.json and hooks/ untouched for Claude Code,
Codex and Google Antigravity. Nothing here needs Copilot, a model or a key."""
import fnmatch
import json
import re
import tomllib
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
AGENT_MANIFEST = ROOT / "plugin.json"
CLAUDE_MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
AG_MANIFEST = ROOT / ".antigravity-plugin" / "plugin.json"
SKILLS_DIR = ROOT / "skills"

# Agent Plugins v1.0.0 schema (https://agent-plugins.org/schemas/1.0.0/plugin.schema.json)
# and github/awesome-copilot external-plugin-validation.mjs + external-plugin-quality-gates.mjs.
AGENT_SCHEMA_URL = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
ALLOWED_TOP_LEVEL = (
    "$schema", "name", "version", "description", "author",
    "homepage", "repository", "license", "keywords", "extensions",
)
ALLOWED_AUTHOR = ("name", "email", "url")
NAME_RE = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
SKILL_NAME_RE = re.compile(r"^(?!.*--)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
KEYWORD_RE = re.compile(r"^[a-z0-9-]+$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
SHARED_FIELDS = ("name", "version", "homepage", "repository", "license")
BY_NAME_ONLY = ("lt-deck", "lt-machine-setup", "lt-session-wrap", "lt-terminal-jobs")
FLAG_LINE = "disable-model-invocation: true"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def licence_of(path):
    found = None
    for entry in tomllib.loads((ROOT / "REUSE.toml").read_text(encoding="utf-8"))["annotations"]:
        globs = entry["path"] if isinstance(entry["path"], list) else [entry["path"]]
        if any(fnmatch.fnmatchcase(path, g) for g in globs):
            found = entry["SPDX-License-Identifier"]
    return found


def manifest_faults(manifest, claude):
    """What in a root plugin.json departs from Agent Plugins v1.0.0, Awesome Copilot publicSubmission rules, or parity
    with the Claude Code manifest."""
    out = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]

    if manifest.get("$schema") != AGENT_SCHEMA_URL:
        out.append("$schema must be %s" % AGENT_SCHEMA_URL)

    out += ["unknown top-level field: %s" % k for k in manifest if k not in ALLOWED_TOP_LEVEL]

    name = manifest.get("name")
    if not isinstance(name, str) or not (1 <= len(name) <= 64) or not NAME_RE.match(name):
        out.append("invalid name: %r" % (name,))

    version = manifest.get("version")
    if not isinstance(version, str) or not version.strip() or len(version) > 100 or not SEMVER_RE.match(version):
        out.append("invalid semver version: %r" % (version,))

    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 500:
        out.append("invalid description")
    else:
        if "gate" in description or "guard" in description:
            out.append("description names a guardrail, and Agent Plugins v1.0.0 loads no hook")
        if not claude.get("description", "").startswith(description.rstrip(".")):
            out.append("description is not the Claude manifest's, cut")

    author = manifest.get("author")
    if not isinstance(author, dict):
        out.append("author must be an object")
    else:
        out += ["unknown author field: %s" % k for k in author if k not in ALLOWED_AUTHOR]
        if not isinstance(author.get("name"), str) or not author["name"].strip():
            out.append("author.name is required")
        if "email" in author and (not isinstance(author["email"], str) or not EMAIL_RE.match(author["email"])):
            out.append("author.email is invalid")
        if "url" in author:
            parsed = urlparse(author["url"]) if isinstance(author["url"], str) else None
            if not parsed or parsed.scheme != "https" or not parsed.netloc:
                out.append("author.url must be an https URL")
        if author.get("name") != claude.get("author", {}).get("name"):
            out.append("author.name differs from Claude manifest")
        if author.get("email") != claude.get("author", {}).get("email"):
            out.append("author.email differs from Claude manifest")

    repo = manifest.get("repository")
    parsed_repo = urlparse(repo) if isinstance(repo, str) else None
    if not parsed_repo or parsed_repo.scheme != "https" or parsed_repo.hostname != "github.com":
        out.append("repository must be an https://github.com URL")

    homepage = manifest.get("homepage")
    if homepage is not None:
        parsed_home = urlparse(homepage) if isinstance(homepage, str) else None
        if not parsed_home or parsed_home.scheme != "https" or not parsed_home.netloc:
            out.append("homepage must be an https URL")

    lic = manifest.get("license")
    if not isinstance(lic, str) or not lic.strip():
        out.append("license is required")

    keywords = manifest.get("keywords")
    if not isinstance(keywords, list) or not (1 <= len(keywords) <= 10):
        out.append("keywords must be an array of 1-10 tags")
    else:
        if len(set(keywords)) != len(keywords):
            out.append("keywords must not contain duplicates")
        for kw in keywords:
            if not isinstance(kw, str) or not (1 <= len(kw) <= 30) or not KEYWORD_RE.match(kw):
                out.append("invalid keyword: %r" % (kw,))
        if "canvas" in keywords:
            out.append("canvas keyword requires a com.github.copilot/extensions canvas extension")

    out += ["differs from Claude manifest: %s" % k for k in SHARED_FIELDS if manifest.get(k) != claude.get(k)]
    return out


def skill_frontmatter(skill_md):
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ""
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return {}, ""
    fields = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip('"')
    return fields, "\n".join(lines[end + 1:])


def test_root_plugin_json_exists_and_uses_lf_endings():
    raw = AGENT_MANIFEST.read_bytes()
    assert b"\r\n" not in raw
    assert isinstance(json.loads(raw.decode("utf-8")), dict)


def test_root_plugin_json_passes_agent_plugins_and_awesome_copilot_checks():
    assert manifest_faults(load_json(AGENT_MANIFEST), load_json(CLAUDE_MANIFEST)) == []


def test_root_plugin_json_agrees_with_antigravity_and_pyproject():
    root = load_json(AGENT_MANIFEST)
    ag = load_json(AG_MANIFEST)
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert root["version"] == pyproject["version"] == ag["version"]
    assert root["description"] == ag["description"]
    for field in SHARED_FIELDS:
        assert root[field] == ag[field], field


def test_root_plugin_json_leaves_skill_discovery_to_skills_dir():
    """Agent Plugins v1.0.0 discovers skills exclusively from skills/*/SKILL.md; top-level skills is disallowed."""
    root = load_json(AGENT_MANIFEST)
    assert "skills" not in root
    claude_skills = [Path(p).name for p in load_json(CLAUDE_MANIFEST)["skills"]]
    assert len(claude_skills) == 16
    discovered = sorted(p.parent.name for p in SKILLS_DIR.glob("*/SKILL.md"))
    assert set(discovered) == set(claude_skills) | set(BY_NAME_ONLY)


def test_all_discovered_skills_pass_agent_skills_spec_and_valid_refs():
    """Mirrors the static checks vally lint runs across skills/: spec-compliance and valid-refs."""
    faults = []
    for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        folder = skill_md.parent.name
        fm, body = skill_frontmatter(skill_md)
        name = fm.get("name", "")
        desc = fm.get("description", "")
        if name != folder or not (1 <= len(name) <= 64) or not SKILL_NAME_RE.match(name):
            faults.append("%s: invalid frontmatter name %r" % (folder, name))
        if not desc or len(desc) > 1024:
            faults.append("%s: description missing or exceeds 1024 chars (%d)" % (folder, len(desc)))
        is_repo_skill = folder in BY_NAME_ONLY
        flagged = fm.get("disable-model-invocation") == "true"
        if is_repo_skill and not flagged:
            faults.append("%s: repository skill missing %s" % (folder, FLAG_LINE))
        if not is_repo_skill and flagged:
            faults.append("%s: core skill should not carry %s" % (folder, FLAG_LINE))
        # Check relative Markdown links outside fenced and inline code resolve inside the skill directory.
        stripped = re.sub(r"```.*?```", "", body, flags=re.S)
        stripped = re.sub(r"`[^`\n]+`", "", stripped)
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", stripped):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            resolved = (skill_md.parent / target.split("#")[0]).resolve()
            if not resolved.is_relative_to(skill_md.parent.resolve()) or not resolved.exists():
                faults.append("%s: invalid reference %r" % (folder, target))
    assert faults == []


def test_security_and_licensing_controls_are_preserved():
    assert licence_of("plugin.json") == "Apache-2.0"
    assert not (ROOT / ".mcp.json").exists()
    assert not (ROOT / "mcp.json").exists()
    assert not (ROOT / "hooks.json").exists()
    assert (ROOT / "hooks" / "hooks.json").is_file()
    assert (ROOT / ".claude-plugin" / "plugin.json").is_file()
    assert (ROOT / ".claude-plugin" / "marketplace.json").is_file()
    assert (ROOT / ".antigravity-plugin" / "plugin.json").is_file()
    assert (ROOT / ".agents" / "skills.json").is_file()


def test_planted_faults_are_caught():
    base = load_json(AGENT_MANIFEST)
    claude = load_json(CLAUDE_MANIFEST)

    bad_extra = dict(base, skills=["./skills/lt-catalogue"])
    assert any("unknown top-level field: skills" in f for f in manifest_faults(bad_extra, claude))

    bad_schema = dict(base, **{"$schema": "https://example.com/plugin.json"})
    assert any("$schema" in f for f in manifest_faults(bad_schema, claude))

    bad_name = dict(base, name="Latent--Trace")
    assert any("invalid name" in f for f in manifest_faults(bad_name, claude))

    bad_desc = dict(base, description=claude["description"])
    assert any("guardrail" in f for f in manifest_faults(bad_desc, claude))

    bad_canvas = dict(base, keywords=["osint", "canvas"])
    assert any("canvas" in f for f in manifest_faults(bad_canvas, claude))

    bad_author = dict(base, author=dict(base["author"], twitter="@latentrace"))
    assert any("unknown author field: twitter" in f for f in manifest_faults(bad_author, claude))
