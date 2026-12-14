"""The Claude plugin's folder, plugin/: a byte-for-byte copy of the root files tools/plugin_files.txt names.

The marketplace installs this folder, and a plugin directory validates it given the path plugin. Both copy the folder
alone, so it has to hold everything the plugin uses, and nothing a plugin directory refuses from an organization that
is not Verified beyond the hooks and scripts the guardrails are. Nothing here needs a network, a model or a key."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
LISTING = ROOT / "tools" / "plugin_files.txt"
MANIFEST = ".claude-plugin/plugin.json"
SKIPPED_PARTS = {".git", "__pycache__", ".pytest_cache"}
IMAGE = re.compile(r"\.(png|jpe?g|gif|webp|svg)$", re.IGNORECASE)
MAX_FILES = 512
MAX_BYTES = 500 * 1024
NOT_IN_THE_FOLDER = re.compile(r"(^|/)(env\.tpl|\.env[^/]*|CLAUDE\.md|AGENTS\.md|requirements[^/]*\.txt|\.mcp\.json)$|"
                               r"(^|/)\.claude/")
DOC_REF = re.compile(r"(?<![\w./~-])((?:docs|demo|inputs)/[\w./-]+\.(?:md|csv))")


def glob_to_regex(glob):
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def listing():
    keep, leave = [], []
    for line in LISTING.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            (leave if line.startswith("!") else keep).append(line.lstrip("!").strip())
    return keep, leave


def files_under(folder, skip_top=()):
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        rel_dir = Path(dirpath).relative_to(folder).as_posix()
        dirnames[:] = [d for d in dirnames if d not in SKIPPED_PARTS
                       and not (rel_dir == "." and d in skip_top)]
        for name in filenames:
            if not name.endswith(".pyc"):
                out.append((Path(dirpath) / name).relative_to(folder).as_posix())
    return sorted(out)


def root_files():
    proc = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True)
    if proc.returncode == 0 and proc.stdout:
        return sorted(p for p in proc.stdout.decode("utf-8").split("\0") if p and not p.startswith("plugin/"))
    return files_under(ROOT, skip_top=("plugin",))


def carried():
    return files_under(PLUGIN)


def test_every_file_in_the_plugin_folder_is_the_root_file_at_the_same_path():
    for rel in carried():
        twin = ROOT / rel
        assert twin.is_file(), "plugin/%s has no file at the root; the folder holds copies alone" % rel
        assert (PLUGIN / rel).read_bytes() == twin.read_bytes(), \
            "plugin/%s differs from %s: copy the root file to plugin/ at the same path" % (rel, rel)


def test_the_folder_holds_exactly_what_the_list_names():
    keep, leave = listing()
    files = root_files()
    named = set()
    for glob in keep:
        hit = {f for f in files if glob_to_regex(glob).match(f)}
        assert hit, "tools/plugin_files.txt: %s names no file" % glob
        named |= hit
    for glob in leave:
        named = {f for f in named if not glob_to_regex(glob).match(f)}
    assert carried() == sorted(named)


def test_the_folder_is_a_plugin_whose_manifest_is_the_roots():
    manifest = json.loads((PLUGIN / MANIFEST).read_text(encoding="utf-8"))
    assert (PLUGIN / manifest["icon"]).is_file()
    for skill in manifest["skills"]:
        assert (PLUGIN / skill / "SKILL.md").is_file(), skill
    assert sorted(p.name for p in (PLUGIN / "skills").iterdir()) == sorted(Path(s).name for s in manifest["skills"])
    hooks = (PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8")
    for script in set(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", hooks)):
        assert (PLUGIN / script).is_file(), script
    for guard in ("pretooluse_guard.py", "stop_commit_claim_guard.py", "stop_handback_guard.py"):
        assert (PLUGIN / "tools" / "hooks" / guard).is_file(), guard


def test_the_folder_fits_a_plugin_directorys_limits():
    """512 files, 500 KiB a file other than an image, and none of the files the directory refuses outright."""
    files = carried()
    assert len(files) <= MAX_FILES
    for rel in files:
        if not IMAGE.search(rel):
            assert (PLUGIN / rel).stat().st_size <= MAX_BYTES, rel
        assert not NOT_IN_THE_FOLDER.search(rel), rel


def test_the_readme_the_directory_lists_meets_its_rules():
    """At least 40 words outside code blocks, and the disclosure the directory's security scan reads."""
    text = (PLUGIN / "README.md").read_text(encoding="utf-8")
    prose = re.sub(r"```.*?```", " ", text, flags=re.S)
    assert len(re.findall(r"[A-Za-z][A-Za-z'-]*", prose)) >= 40
    assert re.search(r"^## What leaves your computer$", text, re.M)


def test_each_document_a_carried_skill_names_is_carried():
    """A skill reads its documents from the plugin's folder, so a document a skill names travels with it. Code paths
    (tools/, wt/) stay at the root: a step that runs them needs a clone, as the session notice says."""
    files = set(carried())
    for rel in sorted(f for f in files if f.startswith("skills/")):
        for ref in DOC_REF.findall((PLUGIN / rel).read_text(encoding="utf-8")):
            if (ROOT / ref).is_file():
                assert ref in files, "%s names %s, which plugin/ does not carry" % (rel, ref)


def test_the_plugin_zip_is_the_folder_with_its_manifest_at_the_top_and_builds_the_same_twice(tmp_path):
    """tools/plugin_package.py, run on a throwaway commit of this folder: the release builds it three times and stops
    unless the bytes agree."""
    import importlib.util
    import shutil
    import zipfile
    spec = importlib.util.spec_from_file_location("lt_plugin_package", ROOT / "tools" / "plugin_package.py")
    plugin_package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin_package)
    repo = tmp_path / "repo"
    shutil.copytree(PLUGIN, repo / "plugin", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["-c", "core.autocrlf=false", "add", "-A"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "plugin"], check=True)
    first = plugin_package.build(repo, "HEAD", tmp_path / "a")
    second = plugin_package.build(repo, "HEAD", tmp_path / "b")
    assert first[0] == second[0] and first[1].name == second[1].name
    version = json.loads((PLUGIN / MANIFEST).read_text(encoding="utf-8"))["version"]
    assert first[1].name == "latentrace-%s-plugin.zip" % version
    with zipfile.ZipFile(first[1]) as zf:
        assert sorted(zf.namelist()) == carried()
        assert zf.read(MANIFEST) == (PLUGIN / MANIFEST).read_bytes()


def test_the_session_notice_in_the_folder_finds_its_guards_and_says_where_the_code_is():
    env = {k: v for k, v in os.environ.items() if k not in ("LT_HOOKS_OFF", "CLAUDE_PLUGIN_ROOT", "PYTHONPATH")}
    out = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(PLUGIN / "hooks" / "session_notice.py")],
                         capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    assert out.returncode == 0, out.stderr
    notice = json.loads(out.stdout)
    assert "systemMessage" not in notice, notice.get("systemMessage")
    context = notice["hookSpecificOutput"]["additionalContext"]
    assert PLUGIN.as_posix() in context.replace("\\", "/")
    assert "needs a clone of https://github.com/latentrace/financial-osint" in context
