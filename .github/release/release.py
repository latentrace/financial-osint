"""The release workflow's own steps, kept here so the tests can run them (tests/test_release.py).

    python3 .github/release/release.py check-tag v0.2.0
    python3 .github/release/release.py same dist/a dist/b
    python3 .github/release/release.py same bundle/a bundle/b '*-project.zip'
    python3 .github/release/release.py sums dist SHA256SUMS
    python3 .github/release/release.py notes v0.2.0 notes.md

Standard library only, so the release job installs nothing to run it.
"""
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAG_RE = re.compile(r"v(\d+)\.(\d+)\.(\d+)", re.ASCII)
# What runs on a person's machine without a command from them, or decides what does: the plugin's hooks, the guard
# files they load by path, its manifests, and any project settings. A release that changes one of these says so first.
WATCHED = ("plugin/", "hooks/", "tools/hooks/", ".claude-plugin/", ".claude/")


def _git(*args, root=ROOT):
    out = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise SystemExit("git %s: %s" % (" ".join(args), out.stderr.strip()))
    return out.stdout


def versions(root=ROOT):
    """The version each manifest declares; a release needs them to agree with each other and with the tag. CITATION.cff
    joins them when it stands, read by its one top-level version line, so the release job needs no YAML parser, and so
    does server.json, whose package entry names the version a client installs."""
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    plugin = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    found = {"pyproject.toml": project, ".claude-plugin/plugin.json": plugin}
    cff = root / "CITATION.cff"
    if cff.is_file():
        m = re.search(r'^version:[ \t]*"?([^"\s]+)"?[ \t]*$', cff.read_text(encoding="utf-8"), re.M)
        found["CITATION.cff"] = m.group(1) if m else "no version line"
    listing = root / "server.json"
    if listing.is_file():
        server = json.loads(listing.read_text(encoding="utf-8"))
        found["server.json"] = server["version"]
        for package in server.get("packages", []):
            found["server.json, %s" % package["identifier"]] = package.get("version", "no version")
    return found


def check_tag(tag, root=ROOT):
    """A list of problems, empty when the tag is a plain v<major>.<minor>.<patch> naming the version the tree declares."""
    if not TAG_RE.fullmatch(tag):
        return ["the tag %r is not v<major>.<minor>.<patch>" % tag]
    return ["%s says %s, the tag says %s" % (name, v, tag[1:]) for name, v in versions(root).items() if v != tag[1:]]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


# What a release attaches and SHA256SUMS lists: the toolkit's wheel and the catalogue server's, the project bundle (tools/project_bundle.py) a reader adds
# to a ChatGPT or Claude project, and the plugin ZIP (tools/plugin_package.py) a reader uploads to Claude.
ASSETS = ("*.whl", "*-project.zip", "*-plugin.zip")


def wheel_in(folder, pattern="*.whl"):
    found = sorted(Path(folder).glob(pattern))
    if len(found) != 1:
        raise SystemExit("expected one %s in %s, found %d" % (pattern, folder, len(found)))
    return found[0]


def same(a, b, pattern="*.whl"):
    """Two builds from one commit agree byte for byte, or the release stops. The pattern picks the wheel or the
    bundle."""
    wa, wb = wheel_in(a, pattern), wheel_in(b, pattern)
    ha, hb = sha256(wa), sha256(wb)
    if wa.name != wb.name or ha != hb:
        raise SystemExit("the builds differ: %s %s and %s %s" % (wa.name, ha, wb.name, hb))
    return wa.name, ha


def sums(folder):
    """SHA256SUMS in the form `sha256sum -c` reads: the digest, two spaces, the file name, for every asset, by name."""
    found = sorted({p for pattern in ASSETS for p in Path(folder).glob(pattern)}, key=lambda p: p.name)
    return "".join("%s  %s\n" % (sha256(p), p.name) for p in found)


def previous_tag(tag, root=ROOT):
    out = subprocess.run(["git", "-C", str(root), "describe", "--tags", "--abbrev=0", "--match", "v*", tag + "^"],
                         capture_output=True, text=True, encoding="utf-8")
    return out.stdout.strip() if out.returncode == 0 else None


def watched_changes(tag, root=ROOT):
    """The files under WATCHED that differ from the previous release, or every such file on a first release."""
    prev = previous_tag(tag, root)
    if prev:
        names = _git("diff", "--name-status", prev, tag, "--", *WATCHED, root=root).splitlines()
    else:
        names = ["A\t" + p for p in _git("ls-tree", "-r", "--name-only", tag, "--", *WATCHED, root=root).splitlines()]
    return prev, [n.replace("\t", " ") for n in names if n.strip()]


def notes(tag, root=ROOT):
    prev, changes = watched_changes(tag, root)
    since = "since %s" % prev if prev else "in this first release"
    lines = ["## What runs on your machine", ""]
    if changes:
        lines.append("Files under `plugin/`, `hooks/`, `tools/hooks/`, `.claude-plugin/` and `.claude/` that changed %s. These decide "
                     "what runs at each session start, each shell command and each stop, so read them before you "
                     "update:" % since)
        lines.append("")
        lines += ["- `%s`" % c for c in changes]
    else:
        lines.append("No file under `plugin/`, `hooks/`, `tools/hooks/`, `.claude-plugin/` or `.claude/` changed %s." % since)
    lines += ["", "## Check what you downloaded", "",
              "```",
              "sha256sum -c SHA256SUMS",
              "gh attestation verify <a wheel, the project bundle or the plugin ZIP> --repo latentrace/financial-osint",
              "```", ""]
    return "\n".join(lines)


def main(argv):
    cmd, args = argv[0], argv[1:]
    if cmd == "check-tag":
        problems = check_tag(args[0])
        for p in problems:
            print("::error::" + p)
        return 1 if problems else 0
    if cmd == "same":
        name, digest = same(*args[:3])
        print("%s  %s" % (digest, name))
        return 0
    if cmd == "sums":
        Path(args[1]).write_text(sums(args[0]), encoding="utf-8", newline="\n")
        return 0
    if cmd == "notes":
        Path(args[1]).write_text(notes(args[0]), encoding="utf-8", newline="\n")
        return 0
    raise SystemExit("unknown command %r" % cmd)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
