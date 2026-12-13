"""Build the project bundle: one ZIP a reader unpacks and adds to a ChatGPT project or a Claude project, with no
terminal. It holds the skills tools/directory_skills.txt lists, each as one project file with the files it reads
inside it, the guide (docs/project.md, as START-HERE.txt), the instructions to paste (the guide's first `text`
block, as instructions.txt), and the licence files.

A project has no folders and runs no code, so each skill's file opens with a note that maps the toolkit's paths to
sections of the same file and says what the skill's own steps become there (the list's `@project` lines). The build
stops on a skill with no note, a local command other than the one aside its line allows, a path that is neither a
section of the file nor named in its note, and anything the OpenAI package refuses: hooks, MCP configuration,
workflows, .env files and keys. It reads every file from one commit (HEAD unless --rev names another), sorts the
entries and fixes their dates and modes, so two builds of one commit give the same bytes.

This is a separate tool from tools/directory_package.py because the outputs differ in shape: OpenAI's importer reads
a plugin's tree and manifest, and a project takes a few flat files and no manifest. The checks are the package's,
imported from it, so the two cannot drift apart.

    py -3.13 tools/project_bundle.py                     (python3 on macOS and Linux)
    py -3.13 tools/project_bundle.py --out <file.zip or folder> --rev v0.2.0

Standard library only. It reads the repository and writes the one ZIP; it sends nothing anywhere."""
import argparse
import hashlib
import importlib.util
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("lt_directory_package", Path(__file__).with_name("directory_package.py"))
dp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dp)
PackageError = dp.PackageError

GUIDE = "docs/project.md"
REUSE = "REUSE.toml"
HOME = "https://github.com/latentrace/financial-osint"
# The smallest file allowance either vendor publishes for a project, ChatGPT's Free plan (help.openai.com article
# 10169521, read 2026-11-29), and Claude's cap on one project file (support.claude.com article 8241126, same day).
MAX_PROJECT_FILES = 5
MAX_FILE_BYTES = 30 * 2**20
NOTE_START = "=== Read this first: this skill is running in a ChatGPT or Claude project ==="
NOTE_END = "=== End of the note ==="
# A path into the toolkit's own folders. In a project it names nothing unless it is a section of the same file.
PATH_RE = re.compile(r"(?<![\w./-])((?:docs|tools|wt|skills|inputs|work|data|tests|demo|schema|hooks|reference|"
                     r"references)/(?:[\w.<>*-]+/)*[\w.<>*-]*)")
SKILL_RE = re.compile(r"(?<![\w-])lt-[a-z0-9]+(?:-[a-z0-9]+)*")
SECTION_RE = re.compile(r"^=== Begin file: (\S+) ===$", re.M)


def bundle_name(version):
    return "latentrace-%s-project.zip" % version


def begin_marker(path):
    return "=== Begin file: %s ===" % path


def end_marker(path):
    return "=== End file: %s ===" % path


def read_notes(text):
    """{skill: note} from the list's `@project <skill> | <note>` lines."""
    notes = {}
    for line in text.splitlines():
        if line.startswith("@project"):
            head, _, note = line.partition("|")
            name = head[len("@project"):].strip()
            if not re.fullmatch(r"lt-[a-z0-9-]+", name) or not note.strip():
                raise PackageError("%s: %r is not `@project <skill> | <note>`" % (dp.SKILL_LIST.as_posix(), line))
            notes[name] = note.strip()
    return notes


def instructions_from(guide):
    """The guide's first block fenced as ```text: what the reader pastes into the project's instructions."""
    m = re.search(r"^```text\n(.*?)^```$", guide, re.M | re.S)
    if not m:
        raise PackageError("%s has no ```text block of instructions to paste" % GUIDE)
    return m.group(1)


def _note_of(text):
    if NOTE_START in text and NOTE_END in text:
        return text.split(NOTE_START, 1)[1].split(NOTE_END, 1)[0]
    return ""


def skill_text(text):
    """The text a skill's file speaks in its own voice: the note left out, since the note is where a path or a command
    is explained, and the sections of files from outside the skill's folder left out, since those are data it reads (a
    catalogue's rows), not steps it gives."""
    body = text.split(NOTE_START, 1)[0] + text.split(NOTE_END, 1)[1] if NOTE_END in text else text
    for path in set(SECTION_RE.findall(text)):
        if not path.startswith("skills/"):
            start = body.find(begin_marker(path))
            if start >= 0:
                end = body.find(end_marker(path), start)
                body = body[:start] + (body[end + len(end_marker(path)):] if end >= 0 else "")
    return body


def data_text(text):
    """The sections of files from outside the skill's folder: the data it reads."""
    parts = []
    for path in set(SECTION_RE.findall(text)):
        if not path.startswith("skills/"):
            parts.append(text.split(begin_marker(path), 1)[1].split(end_marker(path), 1)[0])
    return "\n".join(parts)


def clone_paths(text, name, note=None):
    """The paths a skill's file names that a project cannot open: each one, in the skill's own text (skill_text), that
    is neither a section of the file nor named in its note."""
    if note is None:
        note = _note_of(text)
    carried = set(SECTION_RE.findall(text))
    body = skill_text(text)
    own = "skills/%s/" % name
    found = set()
    for m in PATH_RE.finditer(body):
        path = m.group(1).rstrip(".")
        if path in carried or (path.startswith("references/") and (own + path) in carried):
            continue
        if path.endswith("/") and any(c.startswith(path) or c.startswith(own + path) for c in carried):
            continue
        if path.rstrip("/") in note:
            continue
        found.add(path)
    return sorted(found)


def _licences(source):
    """[(regex, SPDX)] from REUSE.toml, later entries winning, or [] when it maps nothing."""
    try:
        data = tomllib.loads(source.read(REUSE).decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise PackageError("%s does not parse: %s" % (REUSE, exc))
    rules = []
    for ann in data.get("annotations", []):
        globs = ann.get("path", [])
        for glob in [globs] if isinstance(globs, str) else globs:
            rx = "".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
                         for part in re.split(r"(\*\*|\*)", glob))
            rules.append((re.compile(rx + r"\Z"), ann.get("SPDX-License-Identifier", "")))
    return rules


def _licence_of(rules, path):
    found = ""
    for rx, spdx in rules:
        if rx.match(path):
            found = spdx
    return found


def _text(source, path):
    try:
        return source.read(path).decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise PackageError("%s is not UTF-8 text, and a project file carries text only" % path)


def skill_file(source, name, reads, note, version, held, rules):
    """One skill's project file: its description, the note, the skill's text, then each file it reads as a section."""
    folder = "skills/%s/" % name
    own = sorted(p for p in source.under(folder) if "/evals/" not in p and p != folder + "SKILL.md")
    if folder + "SKILL.md" not in source.paths:
        raise PackageError("skill %s has no SKILL.md at %s" % (name, source.rev))
    for path in reads:
        if path not in source.paths:
            raise PackageError("skill %s reads %s, which is not in the repository at %s" % (name, path, source.rev))
    sections = own + list(reads)
    for path in [folder + "SKILL.md"] + sections:
        if any(r.search(path) for r in dp.REFUSED):
            raise PackageError("%s would enter the bundle, and it cannot" % path)
    skill = _text(source, folder + "SKILL.md")
    if skill.startswith("---\n") and "\n---\n" in skill[4:]:
        front, body = skill.split("\n---\n", 1)
        front += "\n---\n"
    else:
        front, body = "", skill
    texts = [body] + [_text(source, p) for p in own]
    others = sorted({s for t in texts for s in SKILL_RE.findall(t)} - set(held) - {name})
    lines = [NOTE_START,
             "This project file is the skill %s from the Latent Trace toolkit, release %s, with the files it reads "
             "inside it. A project has no folders and runs no code." % (name, version)]
    if sections:
        mapping = ("Paths in the skill are the toolkit's own folders. Each file the skill reads is a section of "
                   "this file, between the lines \"%s\" and \"%s\"." % (begin_marker("<path>"), end_marker("<path>")))
        if own:
            mapping += (" A path written from the skill's own folder, such as references/<name>.md, is the section "
                        "for %sreferences/<name>.md, and where a section says SKILL.md it means this file." % folder)
        lines.append(mapping + " Sections: %s." % ", ".join(sections))
    if others:
        lines.append("Skills it names that this project does not hold (%s) are in the full toolkit, %s. Say so "
                     "where one would be needed, rather than act as it." % (", ".join(others), HOME))
    lines.append(note)
    mine = {_licence_of(rules, p) for p in [folder + "SKILL.md"] + own}
    theirs = [(p, _licence_of(rules, p)) for p in reads]
    if len(mine) == 1 and "" not in mine and all(s for _, s in theirs):
        parts = ["the skill's own text is %s" % mine.pop()] + ["the section for %s is %s" % (p, s) for p, s in theirs]
        lines.append("Licence: " + "; ".join(parts) + ". The licence folder of the download holds the texts.")
    else:
        lines.append("Licence: the licence folder of the download says which licence covers each part.")
    lines.append(NOTE_END)
    out = front + "\n" + "\n\n".join(lines) + "\n\n" + body.strip("\n") + "\n"
    for path in sections:
        out += "\n%s\n\n%s\n\n%s\n" % (begin_marker(path), _text(source, path).strip("\n"), end_marker(path))
    return out


def plan(source, skills, notes):
    """{path in the ZIP: bytes}, after every check passes."""
    for name in notes:
        if name not in {s[0] for s in skills}:
            raise PackageError("%s has a project note for %s, which it does not list" % (dp.SKILL_LIST.as_posix(), name))
    manifest = ".claude-plugin/plugin.json"
    version = json.loads(_text(source, manifest)).get("version", "0") if manifest in source.paths else "0"
    if GUIDE not in source.paths:
        raise PackageError("%s is missing" % GUIDE)
    guide = source.read(GUIDE)
    instructions = instructions_from(guide.decode("utf-8"))
    held = [s[0] for s in skills]
    rules = _licences(source) if REUSE in source.paths else []
    top = "latentrace-%s-project/" % version
    files = {top + "START-HERE.txt": guide, top + "instructions.txt": instructions.encode("utf-8")}
    for name, _, reads, aside in skills:
        if name not in notes:
            raise PackageError("%s has no `@project %s | <note>` line, and the skill's file needs one"
                               % (dp.SKILL_LIST.as_posix(), name))
        text = skill_file(source, name, reads, notes[name], version, held, rules)
        found = dp.local_commands(skill_text(text), aside)
        if found:
            raise PackageError("skill %s names a local command (%s), and a project runs none" % (name, ", ".join(found)))
        if dp.local_commands(data_text(text)) and "full toolkit" not in notes[name]:
            raise PackageError("a file skill %s reads names a local command, and its note does not say such a command "
                               "needs the full toolkit" % name)
        paths = clone_paths(text, name)
        if paths:
            raise PackageError("skill %s names %s, which a project cannot open; carry the file or explain it in its "
                               "note" % (name, ", ".join(paths)))
        data = text.encode("utf-8")
        if len(data) > MAX_FILE_BYTES:
            raise PackageError("skill %s's file is %d bytes, over a project file's %d" % (name, len(data), MAX_FILE_BYTES))
        files[top + "project-files/%s.txt" % name] = data
    if len(skills) > MAX_PROJECT_FILES:
        raise PackageError("%d project files, over the %d a ChatGPT Free project holds" % (len(skills), MAX_PROJECT_FILES))
    for path in dp.LICENCE_FILES:
        if path not in source.paths:
            raise PackageError("licence file %s is missing" % path)
    for path in list(dp.LICENCE_FILES) + source.under(dp.LICENCE_DIR):
        files[top + "licence/" + path] = source.read(path)
    for path in files:
        if any(r.search(path[len(top):]) for r in dp.REFUSED):
            raise PackageError("%s would enter the bundle, and it cannot" % path)
    return dict(sorted(files.items()))


def build(source, skills, notes, out):
    """Write the ZIP to out and return (sha256, [paths])."""
    files = plan(source, skills, notes)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as zf:
        for path, data in files.items():
            info = zipfile.ZipInfo(path, dp.ZIP_DATE)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data, compresslevel=9)
    return hashlib.sha256(out.read_bytes()).hexdigest(), list(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(ROOT), help="the repository (default: this tool's own)")
    ap.add_argument("--rev", default="HEAD", help="the commit or tag to build from (default HEAD)")
    ap.add_argument("--out", help="the ZIP to write, or a folder to write it into (default dist/)")
    args = ap.parse_args(argv)
    source = dp.Source(args.root, args.rev)
    listing = _text(source, dp.SKILL_LIST.as_posix())
    version = json.loads(_text(source, ".claude-plugin/plugin.json")).get("version", "0")
    out = Path(args.out) if args.out else Path(args.root) / "dist"
    if out.suffix != ".zip":
        out = out / bundle_name(version)
    sha, paths = build(source, dp.read_skill_list(listing), read_notes(listing), out)
    for path in paths:
        print(path)
    print("%d files, sha256 %s, %s" % (len(paths), sha, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
