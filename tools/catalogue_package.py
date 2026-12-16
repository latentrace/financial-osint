"""Assemble the catalogue server as its own package, latentrace-financial-osint-mcp, for PyPI and GitHub's MCP Registry.

The package holds the server's modules, byte for byte as wt/mcp_catalogue/ has them, and the two public tables in a
`data` folder beside them. It has no dependency and one command, named like the package. It is assembled from one
commit (HEAD unless --rev names another) into a new folder, which a build backend then turns into a wheel, so nothing
untracked can enter it. A table that carries a column beyond the public ones stops the run.

    py -3.13 tools/catalogue_package.py --out <new folder>                  (python3 on macOS and Linux)
    python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist <new folder>

Standard library only. It reads the repository and writes the one folder; it sends nothing anywhere."""
import argparse
import csv
import io
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from wt.mcp_catalogue.table import PUBLIC_FIELDS  # noqa

NAME = "latentrace-financial-osint-mcp"
PACKAGE = NAME.replace("-", "_")
SOURCE = "wt/mcp_catalogue/"
README = "packaging/catalogue/README.md"
# Each table and the columns it must hold, so a wider one never ships.
TABLES = {"docs/sources/data_catalogue.csv": PUBLIC_FIELDS, "docs/sources/catalogue_clients.csv": ["id", "driver"]}
LICENCES = ("LICENSE", "LICENSE-docs")

PYPROJECT = '''[build-system]
requires = ["%(backend)s"]
build-backend = "hatchling.build"

[project]
name = "%(name)s"
version = "%(version)s"
description = "A local MCP server that tells an AI client where a public record lives: registries, courts, sanctions and money-tracing sources."
readme = "README.md"
requires-python = ">=3.13"
license = "Apache-2.0 AND CC-BY-4.0"
license-files = ["LICENSE", "LICENSE-docs"]
authors = [{ name = "Latent Trace", email = "info@latentrace.org" }]
keywords = ["mcp", "osint", "financial-osint", "public-records", "data-catalogue", "corporate-registries", "sanctions", "investigative-journalism", "due-diligence"]
dependencies = []

[project.urls]
Homepage = "https://github.com/latentrace/financial-osint"
Documentation = "https://github.com/latentrace/financial-osint/blob/main/docs/catalogue_server.md"
Security = "https://github.com/latentrace/financial-osint/blob/main/SECURITY.md"

[project.scripts]
%(name)s = "%(package)s.server:main"

# The folder is built inside a checkout, whose .gitignore would otherwise decide what the wheel holds.
[tool.hatch.build]
ignore-vcs = true

[tool.hatch.build.targets.wheel]
only-include = ["%(package)s"]
core-metadata-version = "2.4"
'''


class PackageError(SystemExit):
    def __init__(self, message):
        super().__init__("catalogue_package: " + message)


def git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if proc.returncode != 0:
        raise PackageError("git %s failed: %s" % (" ".join(args[:2]), proc.stderr.decode("utf-8", "replace").strip()))
    return proc.stdout


def blob(root, rev, path):
    return git(root, "cat-file", "blob", "%s:%s" % (rev, path))


def table(root, rev, path):
    """One table's bytes, or a stop when its columns are not the public ones."""
    data = blob(root, rev, path)
    header = next(csv.reader(io.StringIO(data.decode("utf-8"), newline="")), [])
    if header != TABLES[path]:
        raise PackageError("%s at %s does not hold exactly the public columns" % (path, rev))
    return data


def files(root, rev="HEAD"):
    """{path in the package's folder: bytes} at one commit."""
    names = [p for p in git(root, "ls-tree", "-r", "-z", "--name-only", rev, "--", SOURCE).decode("utf-8").split("\0") if p]
    stray = [p for p in names if "/" in p[len(SOURCE):] or not p.endswith(".py")]
    if stray or not names:
        raise PackageError("%s at %s holds more than modules, or nothing: %s" % (SOURCE, rev, ", ".join(stray) or "empty"))
    project = tomllib.loads(blob(root, rev, "pyproject.toml").decode("utf-8"))
    backend = project["build-system"]["requires"]
    if len(backend) != 1:
        raise PackageError("pyproject.toml names %d build requirements, and this package takes the one" % len(backend))
    out = {"%s/%s" % (PACKAGE, p[len(SOURCE):]): blob(root, rev, p) for p in names}
    out.update({"%s/data/%s" % (PACKAGE, p.rsplit("/", 1)[1]): table(root, rev, p) for p in TABLES})
    out["pyproject.toml"] = (PYPROJECT % {"backend": backend[0], "name": NAME, "package": PACKAGE,
                                          "version": project["project"]["version"]}).encode("utf-8")
    out["README.md"] = blob(root, rev, README)
    out.update({p: blob(root, rev, p) for p in LICENCES})
    return out


def assemble(root, rev, out_dir):
    """Write the package's folder, which must be new or empty, and return its paths."""
    found = files(root, rev)
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise PackageError("%s is not empty" % out)
    for name, data in found.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_bytes(data)
    return sorted(found)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(ROOT), help="the repository (default: this tool's own)")
    ap.add_argument("--rev", default="HEAD", help="the commit or tag to assemble from (default HEAD)")
    ap.add_argument("--out", required=True, help="the new folder to write")
    a = ap.parse_args(argv)
    for name in assemble(a.root, a.rev, a.out):
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
