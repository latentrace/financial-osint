"""Build the ZIP a person uploads to Claude (Customize, Plugins, Add, Upload plugin): the plugin's folder, plugin/, with
its manifest at the top of the archive.

The upload takes an archive that holds one .claude-plugin/plugin.json, at the top or inside a single folder, and at
most 5,000 files and 200 MB (Anthropic's plugin pages, read 2026-12-13). GitHub's archive of a tag holds the
repository's own manifest and the plugin folder's copy, so it is not one the upload takes; the release attaches this
ZIP for that route. It reads every file from one commit (HEAD unless --rev names another), sorts the entries and
fixes their dates and modes, so two builds of one commit give the same bytes.

    py -3.13 tools/plugin_package.py                  (python3 on macOS and Linux)
    py -3.13 tools/plugin_package.py --rev v0.2.10 --out dist

Standard library only. It reads the repository and writes the one ZIP; it sends nothing anywhere."""
import argparse
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "plugin/"
MANIFEST = ".claude-plugin/plugin.json"
MAX_FILES = 5000
MAX_BYTES = 200 * 1024 * 1024
ZIP_DATE = (1980, 1, 1, 0, 0, 0)


class PackageError(SystemExit):
    def __init__(self, message):
        super().__init__("plugin_package: " + message)


def git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if proc.returncode != 0:
        raise PackageError("git %s failed: %s" % (" ".join(args[:2]), proc.stderr.decode("utf-8", "replace").strip()))
    return proc.stdout


def entries(root, rev):
    """[(name in the archive, bytes)] for every file under plugin/ at rev, sorted, after the upload's rules pass."""
    paths = sorted(p for p in git(root, "ls-tree", "-r", "-z", "--name-only", rev, "--", FOLDER).decode("utf-8")
                   .split("\0") if p)
    out = [(p[len(FOLDER):], git(root, "cat-file", "blob", "%s:%s" % (rev, p))) for p in paths]
    names = [n for n, _ in out]
    if names.count(MANIFEST) != 1 or sum(n.endswith("/" + MANIFEST) for n in names):
        raise PackageError("%s%s must be the one manifest in the folder at %s" % (FOLDER, MANIFEST, rev))
    if len(out) > MAX_FILES or sum(len(b) for _, b in out) > MAX_BYTES:
        raise PackageError("the folder is over the upload's 5,000 files or 200 MB at %s" % rev)
    return out


def build(root, rev, out_dir):
    """Write latentrace-<version>-plugin.zip into out_dir and return (sha256, path)."""
    files = entries(root, rev)
    version = json.loads(dict(files)[MANIFEST].decode("utf-8")).get("version", "0")
    out = Path(out_dir) / ("latentrace-%s-plugin.zip" % version)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as zf:
        for name, data in files:
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data, compresslevel=9)
    return hashlib.sha256(out.read_bytes()).hexdigest(), out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(ROOT), help="the repository (default: this tool's own)")
    ap.add_argument("--rev", default="HEAD", help="the commit or tag to build from (default HEAD)")
    ap.add_argument("--out", default=None, help="the folder to write the ZIP into (default dist)")
    args = ap.parse_args(argv)
    sha, out = build(args.root, args.rev, args.out or Path(args.root) / "dist")
    print("%s, sha256 %s" % (out, sha))
    return 0


if __name__ == "__main__":
    sys.exit(main())
