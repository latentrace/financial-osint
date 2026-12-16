"""The catalogue server as its own package (tools/catalogue_package.py): the same bytes as the tree's server, only the
listed files, and, run alone with the network refused, the same answers. A build backend is not needed here."""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from tools import catalogue_package as cp
from wt.mcp_catalogue import table

ROOT = Path(__file__).resolve().parents[1]
SCAFFOLD = ROOT / "docs" / "oss" / "scaffold"
PUBLIC = SCAFFOLD if SCAFFOLD.is_dir() else ROOT
FIXTURE = ROOT / "tests" / "fixtures" / "mcp_catalogue" / "catalogue_public.csv"
MODULES = sorted(p.name for p in (ROOT / "wt" / "mcp_catalogue").glob("*.py"))

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="no git on this machine")


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.org", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(repo), *args], env=env, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    """A small public tree at one commit, with the fixture as its table."""
    root = tmp_path / "repo"
    for name in MODULES:
        (root / "wt" / "mcp_catalogue").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "wt" / "mcp_catalogue" / name, root / "wt" / "mcp_catalogue" / name)
    for name in ("pyproject.toml", "LICENSE", "LICENSE-docs", cp.README, "docs/sources/catalogue_clients.csv"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PUBLIC / name, root / name)
    shutil.copyfile(FIXTURE, root / "docs" / "sources" / "data_catalogue.csv")
    git(root, "init", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "one")
    return root


@pytest.fixture
def package(repo, tmp_path):
    cp.assemble(repo, "HEAD", tmp_path / "package")
    return tmp_path / "package"


def test_the_package_holds_the_listed_files_and_no_other(package):
    want = {"pyproject.toml", "README.md", "LICENSE", "LICENSE-docs"}
    want |= {cp.PACKAGE + "/" + n for n in MODULES}
    want |= {cp.PACKAGE + "/data/data_catalogue.csv", cp.PACKAGE + "/data/catalogue_clients.csv"}
    assert {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()} == want


def test_every_module_is_the_tree_s_own_bytes(package):
    for name in MODULES:
        assert (package / cp.PACKAGE / name).read_bytes() == (ROOT / "wt" / "mcp_catalogue" / name).read_bytes(), name


def test_the_package_s_project_has_one_command_and_no_dependency(package):
    data = tomllib.loads((package / "pyproject.toml").read_text(encoding="utf-8"))
    root = tomllib.loads((PUBLIC / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == cp.NAME and project["version"] == root["project"]["version"]
    assert project["dependencies"] == [] and "optional-dependencies" not in project
    assert project["scripts"] == {cp.NAME: cp.PACKAGE + ".server:main"}
    assert data["build-system"]["requires"] == root["build-system"]["requires"]
    assert data["tool"]["hatch"]["build"]["ignore-vcs"] is True
    assert data["tool"]["hatch"]["build"]["targets"]["wheel"]["only-include"] == [cp.PACKAGE]


def test_a_table_with_a_private_column_stops_the_run(repo, tmp_path):
    path = repo / "docs" / "sources" / "data_catalogue.csv"
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([r + ["value"] for r in rows])
    git(repo, "commit", "-q", "-am", "wider")
    with pytest.raises(SystemExit, match="public columns"):
        cp.assemble(repo, "HEAD", tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_an_untracked_file_never_enters_and_a_stray_one_stops(repo, tmp_path):
    (repo / "wt" / "mcp_catalogue" / "notes.txt").write_text("x", encoding="utf-8")
    assert "notes.txt" not in " ".join(cp.assemble(repo, "HEAD", tmp_path / "a"))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "stray")
    with pytest.raises(SystemExit, match="notes.txt"):
        cp.assemble(repo, "HEAD", tmp_path / "b")


def test_a_folder_that_holds_files_is_refused(repo, tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "x").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="not empty"):
        cp.assemble(repo, "HEAD", tmp_path / "out")


def test_the_readme_proves_the_name_pins_the_version_and_links_absolutely():
    text = (PUBLIC / cp.README).read_text(encoding="utf-8")
    version = tomllib.loads((PUBLIC / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    name = json.loads((PUBLIC / "server.json").read_text(encoding="utf-8"))["name"]
    assert "<!-- mcp-name: %s -->" % name in text.splitlines()
    assert re.findall(re.escape(cp.NAME) + r"@([\w.]+)", text) == [version]
    assert all(link.startswith("https://") for link in re.findall(r"\]\(([^)]+)\)", text))


RUN = """
import sys
def refuse(event, args):
    if event.startswith("socket.") or event in ("subprocess.Popen", "os.system"):
        raise RuntimeError("refused: " + event)
    if event == "open" and isinstance(args[1], str) and set(args[1]) & set("wax+"):
        raise RuntimeError("refused a write: %r" % (args[0],))
sys.addaudithook(refuse)
from latentrace_financial_osint_mcp.server import main
raise SystemExit(main([]))
"""


def talk(package, cwd, *messages):
    payload = "".join(json.dumps(m) + "\n" for m in messages).encode("utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    proc = subprocess.run([sys.executable, "-B", "-P", "-c", RUN], input=payload, capture_output=True, cwd=str(cwd),
                          timeout=60, env=dict(env, PYTHONPATH=str(package)))
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines()]


def call(i, name, **arguments):
    return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": arguments}}


def test_the_package_alone_answers_as_the_tree_does_and_writes_nothing(package, tmp_path):
    from wt.mcp_catalogue import server
    here = tmp_path / "elsewhere"
    here.mkdir()
    before = sorted(p.as_posix() for p in package.rglob("*"))
    answers = talk(package, here, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                   call(2, "find_sources", query="company"), call(3, "catalogue_info"))
    tree = server.Catalogue.load(FIXTURE, PUBLIC / "docs" / "sources" / "catalogue_clients.csv")
    assert answers[0]["result"]["tools"] == server.TOOLS
    assert json.loads(answers[1]["result"]["content"][0]["text"]) == tree.find_sources("company")
    assert json.loads(answers[2]["result"]["content"][0]["text"]) == tree.catalogue_info()
    assert sorted(p.as_posix() for p in package.rglob("*")) == before and list(here.iterdir()) == []


def test_the_table_s_folder_is_the_package_s_own_when_there_is_one(package):
    code = "from latentrace_financial_osint_mcp import table; print(table.CSV_PATH)"
    out = subprocess.run([sys.executable, "-B", "-P", "-c", code], capture_output=True, text=True, check=True,
                         env=dict(os.environ, PYTHONPATH=str(package)))
    assert Path(out.stdout.strip()) == package / cp.PACKAGE / "data" / "data_catalogue.csv"
    assert table.CSV_PATH == ROOT / "docs" / "sources" / "data_catalogue.csv"
