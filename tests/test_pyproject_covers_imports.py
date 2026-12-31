"""Every package the tree's code imports is one the install brings. Standard library and pytest only.

An installed tool holds what pyproject.toml names and nothing else. An import the file does not cover passes every check
that never reaches its module, and then raises ModuleNotFoundError on a user's next command. This reads the code that
ships (wt/, tools/ and the root scripts) and goes red as soon as a module arrives whose package nobody declared. An import
inside a try that catches ImportError is the module saying it can do without, so it may stay undeclared."""
import ast
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Declared elsewhere: wt/ftm_export/xref.py runs in its own image, and wt/ftm_export/docker/ pins what that image installs.
OWN_IMAGE = {"followthemoney": "wt/ftm_export/xref.py", "nomenklatura": "wt/ftm_export/xref.py"}
CATCHES_IT = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def normal(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _guards(node):
    """Whether a try statement's body may fail to import."""
    for handler in node.handlers:
        if handler.type is None:
            return True
        types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        if CATCHES_IT & {getattr(t, "id", getattr(t, "attr", "")) for t in types}:
            return True
    return False


def unguarded_imports(text):
    """The top-level names a module imports, at any depth, outside a try that catches ImportError."""
    found = set()

    def walk(node, guarded):
        for child in ast.iter_child_nodes(node):
            inner = guarded or (isinstance(node, ast.Try) and child in node.body and _guards(node))
            if not inner and isinstance(child, ast.Import):
                found.update(alias.name.split(".")[0] for alias in child.names)
            elif not inner and isinstance(child, ast.ImportFrom) and child.level == 0 and child.module:
                found.add(child.module.split(".")[0])
            walk(child, inner)

    walk(ast.parse(text), False)
    return found


def declared(pyproject_text):
    """Every package the pyproject names, its extras included: an extra is a route the file documents."""
    project = tomllib.loads(pyproject_text).get("project", {})
    specs = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        specs += group
    return {normal(re.match(r"[A-Za-z0-9._-]+", spec).group()) for spec in specs}


def code_in(root):
    """{relative path: text} for the code that ships."""
    root = Path(root)
    paths = list(root.glob("*.py"))
    for directory in ("wt", "tools"):
        paths += (root / directory).rglob("*.py")
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in sorted(paths)}


def uncovered(sources, covered):
    """[(package, a module that needs it)] for each third-party import nothing declares. sources is {path: text}. A name
    with a file or a package in the tree is the tree's own, whichever way the module finds it."""
    local = {Path(path).stem for path in sources} | {path.split("/")[0] for path in sources if "/" in path}
    for path in sources:
        local.update(part for part in path.split("/")[:-1])
    out = {}
    for path, text in sources.items():
        for name in sorted(unguarded_imports(text)):
            if name in sys.stdlib_module_names or name in local or normal(name) in covered:
                continue
            if OWN_IMAGE.get(name) == path:
                continue
            out.setdefault(name, path)
    return sorted(out.items())


def test_the_pyproject_covers_every_import_the_tree_ships():
    missing = uncovered(code_in(ROOT), declared((ROOT / "pyproject.toml").read_text(encoding="utf-8")))
    assert missing == [], "add each package's pin from requirements-test.txt to pyproject.toml: %s" % missing


def loaded_at_import(text):
    """The module's text with every function body emptied: what runs when pytest collects the file."""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.body = [ast.Pass()]
    return ast.unparse(tree)


def locked(lock_text):
    return {normal(name) for name in re.findall(r"(?m)^([A-Za-z0-9._-]+)==", lock_text)}


def test_the_suites_lock_covers_every_import_that_collecting_the_tests_needs():
    """The release job runs the suite on this lock alone. A test file that imports another package at its top stops the
    whole run there, on a machine that has the package it passes, and 0.2.9 was tagged and not released for it."""
    tests = {p.relative_to(ROOT).as_posix(): loaded_at_import(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "tests").rglob("*.py"))}
    code = {path: "" for path in code_in(ROOT)}
    lock = locked((ROOT / ".github" / "requirements" / "suite.txt").read_text(encoding="utf-8"))
    assert "pytest" in lock and uncovered({**code, **tests}, lock) == []


def test_an_import_at_a_test_files_top_is_caught_and_one_inside_a_test_is_not():
    lock = locked("numpy==2.5.5 \\\n    --hash=sha256:0\n")
    assert uncovered({"tests/a.py": loaded_at_import("import numpy\nfrom PIL import Image\n")}, lock) == [("PIL", "tests/a.py")]
    assert uncovered({"tests/a.py": loaded_at_import("def test_x():\n    import PIL\n")}, lock) == []


def wheel_gaps(root_names, directories, pyproject_text):
    """What the wheel's list and the tree disagree on: (listed and absent, shipped and unlisted). root_names is the
    tree's top level, directories the ones among them, and a root script or a code directory must be listed."""
    listed = tomllib.loads(pyproject_text)["tool"]["hatch"]["build"]["targets"]["wheel"]["only-include"]
    ships = {n for n in root_names if n.endswith(".py")} | ({"wt", "tools"} & set(directories))
    return sorted(set(listed) - set(root_names)), sorted(ships - set(listed))


def test_the_wheel_lists_what_ships_and_nothing_else():
    tops = [p.name for p in ROOT.iterdir()]
    dirs = [p.name for p in ROOT.iterdir() if p.is_dir()]
    assert wheel_gaps(tops, dirs, (ROOT / "pyproject.toml").read_text(encoding="utf-8")) == ([], [])


def test_a_root_script_the_wheel_omits_is_caught():
    text = '[tool.hatch.build.targets.wheel]\nonly-include = ["wt", "gone"]\n'
    assert wheel_gaps(["wt", "state.py", "LICENSE"], ["wt"], text) == (["gone"], ["state.py"])


PYPROJECT = '[project]\nname = "x"\ndependencies = [%s]\n[project.optional-dependencies]\nrender = [%s]\n'


def test_an_uncovered_import_is_caught_however_deep():
    source = {"state.py": "import os\ndef main():\n    import pandas as pd\n    return pd\n"}
    assert uncovered(source, declared(PYPROJECT % ("", ""))) == [("pandas", "state.py")]


def test_a_pin_or_an_extra_covers_it():
    source = {"state.py": "import pandas\n"}
    assert uncovered(source, declared(PYPROJECT % ('"pandas==2.3.3"', ""))) == []
    assert uncovered(source, declared(PYPROJECT % ("", '"pandas==2.3.3"'))) == []


def test_a_name_spelled_differently_still_matches():
    assert uncovered({"a.py": "import ruamel_x\n"}, declared(PYPROJECT % ('"Ruamel.X==1"', ""))) == []


def test_a_guarded_import_may_stay_undeclared():
    guarded = "try:\n    import pymupdf\nexcept ImportError:\n    try:\n        import fitz\n    except ImportError:\n        fitz = None\n"
    assert uncovered({"a.py": guarded}, declared(PYPROJECT % ("", ""))) == []


def test_a_guard_that_cannot_catch_it_does_not_count():
    source = {"a.py": "try:\n    import pandas\nexcept KeyError:\n    pass\n"}
    assert uncovered(source, declared(PYPROJECT % ("", ""))) == [("pandas", "a.py")]


def test_the_trees_own_modules_and_the_standard_library_need_nothing():
    source = {"wt/x.py": "import json\nfrom wt import y\nimport sibling\n", "wt/y.py": "", "tools/loops/sibling.py": ""}
    assert uncovered(source, declared(PYPROJECT % ("", ""))) == []


def test_the_image_only_packages_are_excused_only_where_they_run():
    source = {"wt/ftm_export/xref.py": "import followthemoney\n"}
    assert uncovered(source, set()) == []
    assert uncovered({"wt/other.py": "import followthemoney\n"}, set()) == [("followthemoney", "wt/other.py")]
