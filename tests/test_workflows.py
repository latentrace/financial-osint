"""What builds the toolkit and what a user installs, held in the tree: every workflow run only on the events in use,
every action pinned to a full commit with its version beside it, every install in CI taken from a hashed lock that agrees with the pins at the root, a release built
only from a v* tag with write access in one approved job, the plugin fetched at the same ref as its marketplace, and
code owners named on the paths that run on a user's machine.

Each check is a function, run once on the tree and once on a planted fault it has to catch, so a check that stopped
seeing anything would fail here rather than pass.
"""
import json
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
LOCKS = ROOT / ".github" / "requirements"
RELEASE = WORKFLOWS / "release.yml"

USES_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)(.*)$")
PINNED_ACTION = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@\s]+)?@[0-9a-f]{40}$")
PINNED_IMAGE = re.compile(r"^docker://[^@\s]+@sha256:[0-9a-f]{64}$")
VERSION_COMMENT = re.compile(r"^\s+#\s+v\d+\.\d+\.\d+\s*$")
PIP_INSTALL_RE = re.compile(r"\bpip3?\s+install\b(.*)$")
HASHED_INSTALL = re.compile(r"--require-hashes\b.*\s-r\s+\S*\.github/requirements/[a-z]+\.txt\b")
LOCK_ENTRY = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)")
HASH_LINE = re.compile(r"^\s+--hash=sha256:[0-9a-f]{64}(?:\s+\\)?$")
# The events the workflows use. pull_request_target and workflow_run run with the base repository's secrets and a
# write token on code a fork wrote, so a workflow that needs one is a decision, made by changing this line.
TRIGGERS = ("push", "pull_request", "workflow_dispatch")
ON_KEY = re.compile(r"""^(["']?)on\1\s*:(.*)$""")
# The paths where one merged change runs on every user's machine or decides what ships (CODEOWNERS says why).
OWNED = ("/.github/", "/plugin/", "/hooks/", "/.claude-plugin/", "/.claude/", "/tools/hooks/", "/tools/security/", "/docs/sources/",
         "/pyproject.toml", "/requirements-test.txt", "/requirements-render.txt", "/CODEOWNERS")


def workflows():
    found = sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml"))
    assert found
    return found


# ---------------------------------------------------------------- the checks

def unpinned(text):
    """Each `uses:` that is not a full commit with `# vX.Y.Z` after it, an image by digest, or a local path."""
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        m = USES_RE.match(line)
        if not m:
            continue
        ref, rest = m.group(1).strip("'\""), m.group(2)
        if ref.startswith("./"):
            continue
        if not ((PINNED_ACTION.match(ref) or PINNED_IMAGE.match(ref)) and VERSION_COMMENT.match(rest)):
            bad.append((n, ref))
    return bad


def unhashed_installs(text):
    """Each pip install that is not --require-hashes from a lock under .github/requirements/, and any pip upgrade. An
    install with --no-index and no --find-links can fetch nothing, so it only checks what is already installed."""
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r"--upgrade\s+pip\b|-U\s+pip\b", line):
            bad.append((n, line.strip()))
            continue
        m = PIP_INSTALL_RE.search(line)
        offline = m and re.search(r"(?:^|\s)--no-index\b", m.group(1)) and not re.search(r"(?:^|\s)(?:-f|--find-links)\b", m.group(1))
        if m and not offline and not HASHED_INSTALL.search(m.group(1)):
            bad.append((n, line.strip()))
    return bad


def spliced(text):
    """Each `${{ ... }}` inside a run script. An event value reaches a script through env, where the shell reads it as
    data; spliced into the script it is part of the program."""
    bad, block = [], None
    for n, line in enumerate(text.splitlines(), 1):
        indent = len(line) - len(line.lstrip())
        if block is not None:
            if line.strip() and indent <= block:
                block = None
            elif "${{" in line:
                bad.append((n, line.strip()))
                continue
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", line)
        if m:
            if m.group(2).strip() in ("|", ">", "|-", ">-", ""):
                block = len(m.group(1))
            elif "${{" in m.group(2):
                bad.append((n, line.strip()))
    return bad


def keeps_credentials(text):
    """Each checkout step that leaves the job's token in the clone's git config."""
    lines, bad = text.splitlines(), []
    for i, line in enumerate(lines):
        if re.match(r"^\s*-\s+uses:\s*actions/checkout@", line):
            step = len(line) - len(line.lstrip())
            body = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= step:
                    break
                body.append(nxt.strip())
            if "persist-credentials: false" not in body:
                bad.append(i + 1)
    return bad


def _flow_keys(body):
    """The top-level entries of a one-line flow sequence or mapping, `[a, b]` or `{a: {...}, b: x}`, by name."""
    items, depth, cur = [], 0, ""
    for ch in body.strip()[1:-1]:
        depth += (ch in "[{") - (ch in "]}")
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [i.split(":", 1)[0].strip().strip("'\"") for i in items if i.strip()]


def foreign_triggers(text):
    """Each trigger outside TRIGGERS, as (line, name). Reads `on:` as a mapping, a list in either style, a single word
    or a quoted key, without a YAML parser. A workflow where it reads no trigger at all, or a flow list or mapping that
    runs past its line, is reported as well, so a form it cannot read fails here instead of passing."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = ON_KEY.match(line)
        if not m:
            continue
        rest = m.group(2).split(" #", 1)[0].strip()
        if rest[:1] in ("[", "{") and rest[-1:] != {"[": "]", "{": "}"}[rest[0]]:
            return [(i + 1, "<no trigger read>")]
        if rest:
            found = [(i + 1, t) for t in (_flow_keys(rest) if rest[0] in "[{" else [rest.strip("'\"")])]
        else:
            found, child = [], None
            for n, nxt in enumerate(lines[i + 1:], i + 2):
                s = nxt.split(" #", 1)[0].strip()
                if not s or nxt.strip().startswith("#"):
                    continue
                indent = len(nxt) - len(nxt.lstrip())
                if indent == 0:
                    break
                child = indent if child is None else child
                if indent == child:
                    found.append((n, (s[2:] if s.startswith("- ") else s.split(":", 1)[0]).strip().strip("'\"")))
        if not found:
            return [(i + 1, "<no trigger read>")]
        return [(n, t) for n, t in found if t not in TRIGGERS]
    return [(0, "<no on: key>")]


def lock_entries(text):
    """{name: version} from a hashed lock, and the entries that carry no digest."""
    entries, missing, current = {}, [], None
    for line in text.splitlines():
        m = LOCK_ENTRY.match(line)
        if m:
            if current and not current[1]:
                missing.append(current[0])
            current = [m.group(1).lower(), False]
            entries[current[0]] = m.group(2)
        elif current and HASH_LINE.match(line):
            current[1] = True
    if current and not current[1]:
        missing.append(current[0])
    return entries, missing


def root_pins(text):
    return {m.group(1).lower(): m.group(2) for m in re.finditer(r"(?m)^([A-Za-z0-9_.-]+)==(\S+)", text)}


# ---------------------------------------------------------------- the tree

@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_commit(path):
    assert unpinned(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_every_install_is_hashed(path):
    assert unhashed_installs(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_no_expression_is_spliced_into_a_script(path):
    assert spliced(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_every_checkout_drops_the_token(path):
    assert keeps_credentials(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_every_workflow_runs_only_on_the_triggers_in_use(path):
    assert foreign_triggers(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", workflows(), ids=lambda p: p.name)
def test_every_workflow_sets_its_token_permissions(path):
    assert re.search(r"(?m)^permissions:", path.read_text(encoding="utf-8")), path.name


def test_the_suite_lock_agrees_with_the_root_pins():
    entries, missing = lock_entries((LOCKS / "suite.txt").read_text(encoding="utf-8"))
    assert missing == []
    pins = root_pins((ROOT / "requirements-test.txt").read_text(encoding="utf-8"))
    assert pins and {n: entries.get(n) for n in pins} == pins


def test_the_build_lock_pins_the_backend_the_pyproject_names():
    entries, missing = lock_entries((LOCKS / "build.txt").read_text(encoding="utf-8"))
    assert missing == []
    requires = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["build-system"]["requires"]
    assert requires and all(entries.get(n.lower()) == v for n, _, v in (r.partition("==") for r in requires)), requires
    assert root_pins((LOCKS / "build.in").read_text(encoding="utf-8")) == {n.lower(): v for n, _, v in
                                                                          (r.partition("==") for r in requires)}


@pytest.mark.parametrize("name", ["suite.txt", "build.txt"])
def test_each_lock_names_the_command_that_wrote_it(name):
    head = (LOCKS / name).read_text(encoding="utf-8").splitlines()[:2]
    assert "uv pip compile" in head[1] and "--generate-hashes" in head[1] and ("-o .github/requirements/" + name) in head[1]


def test_a_release_comes_only_from_a_version_tag():
    text = RELEASE.read_text(encoding="utf-8")
    on = text.split("\non:\n", 1)[1].split("\n\n", 1)[0]
    assert on.strip() == 'push:\n    tags: ["v*"]'
    assert re.search(r"(?m)^permissions: \{\}$", text)


def test_only_the_approved_job_can_write():
    """The suite and the two builds run with a read token. Write access and the attestation store belong to the one job
    that waits in the `release` environment for a maintainer, and the upload to PyPI, which waits in its own, holds the
    signing token alone."""
    jobs = re.split(r"(?m)^  (?=[a-z][a-z-]*:\n)", RELEASE.read_text(encoding="utf-8").split("\njobs:\n", 1)[1])
    by = {j.split(":", 1)[0]: j for j in jobs if j.strip()}
    assert set(by) == {"build", "publish", "pypi"}
    assert "contents: read" in by["build"] and not re.search(r": write\b", by["build"])
    assert "environment: release" in by["publish"]
    assert sorted(re.findall(r"(?m)^      ([a-z-]+): write$", by["publish"])) == ["attestations", "contents", "id-token"]
    assert "environment: pypi" in by["pypi"] and "needs: [build, publish]" in by["pypi"]
    assert re.findall(r"(?m)^      ([a-z-]+): write$", by["pypi"]) == ["id-token"]


def test_the_upload_takes_the_checked_file_from_the_release_and_no_stored_token():
    """PyPI never lets a file be replaced, so the job builds nothing: it takes the published file, stops unless its digest is
    the one the build job and SHA256SUMS give, and uploads that one file."""
    job = RELEASE.read_text(encoding="utf-8").split("\n  pypi:\n", 1)[1]
    assert "gh release download" in job and 'grep -Fx "$WANT_SHA256  $CATALOGUE" SHA256SUMS | sha256sum -c -' in job
    assert job.index("sha256sum -c") < job.index("pypa/gh-action-pypi-publish@")
    assert "pip wheel" not in job and "checkout" not in job and "password" not in job and "secrets." not in job
    assert "packages-dir: upload" in job and "repository-url" not in job and "skip-existing" not in job


def test_the_release_builds_three_times_and_ships_the_checks():
    text = RELEASE.read_text(encoding="utf-8")
    assert len(re.findall(r"pip wheel --no-deps --no-build-isolation --wheel-dir dist\S* \.\n", text)) == 3
    assert "for n in a b; do" in text and text.count("tools/catalogue_package.py --rev HEAD") == 2
    assert '--wheel-dir "catalogue/$n" "$RUNNER_TEMP/catalogue_$n"' in text and '--wheel-dir dist "$RUNNER_TEMP/catalogue"' in text
    assert "release.py same catalogue/a catalogue/b" in text
    assert "release.py same dist/a dist/b" in text and 'diff - SHA256SUMS' in text
    assert "actions/attest-build-provenance@" in text
    assert re.search(r"gh release create .*--draft", text) and "SHA256SUMS" in text.split("gh release create", 1)[1]


def test_the_plugin_comes_from_the_marketplace_s_own_ref():
    """A marketplace added at a tag (`marketplace add latentrace/financial-osint@v0.2.0`) reads its plugins at that tag. A plugin
    source naming another repository or branch would install from there whatever the person pinned."""
    plugins = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))["plugins"]
    assert [p["source"] for p in plugins] == ["./plugin"]


def test_code_owners_name_the_paths_that_run_on_a_user_s_machine():
    lines = [l.split() for l in (ROOT / "CODEOWNERS").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    owned = {l[0]: l[1:] for l in lines}
    assert owned.get("*"), "the catch-all"
    assert [p for p in OWNED if not owned.get(p)] == []


def test_dependabot_watches_the_pins_and_the_actions_with_a_cooldown():
    text = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert re.findall(r"package-ecosystem: (\S+)", text) == ["pip", "github-actions"]
    assert '"/.github/requirements"' in text
    assert text.count("default-days: 7") == 2


# ---------------------------------------------------------------- planted faults, the known answers

def test_a_tag_reference_is_caught():
    planted = "      - uses: actions/checkout@v4\n      - uses: actions/setup-python@%s\n" % ("a" * 40)
    assert unpinned(planted) == [(1, "actions/checkout@v4"), (2, "actions/setup-python@" + "a" * 40)]
    assert unpinned("        uses: docker://ghcr.io/x/y:v1 # v1.0.0\n") == [(1, "docker://ghcr.io/x/y:v1")]
    assert unpinned("      - uses: actions/checkout@%s # v4.4.0\n" % ("a" * 40)) == []


def test_an_unhashed_install_is_caught():
    assert unhashed_installs("      - run: python3 -m pip install pytest\n") == [(1, "- run: python3 -m pip install pytest")]
    assert len(unhashed_installs("          python -m pip install --upgrade pip\n")) == 1
    assert unhashed_installs("    # a comment that names pip install\n") == []
    assert unhashed_installs("        run: python -m pip install --no-index --no-deps -r requirements-test.txt\n") == []
    assert unhashed_installs("        run: python -m pip install --no-index -f https://x.example/ -r requirements-test.txt\n") != []
    assert unhashed_installs("        run: python -m pip install -r requirements-test.txt\n") != []
    assert unhashed_installs("        run: python -m pip install --require-hashes --no-deps -r .github/requirements/suite.txt\n") == []


def test_a_spliced_expression_is_caught():
    planted = "      - run: |\n          echo ok\n          echo ${{ github.event.issue.title }}\n      - name: next\n"
    assert spliced(planted) == [(3, "echo ${{ github.event.issue.title }}")]
    assert spliced("        run: echo ${{ github.head_ref }}\n") != []
    assert spliced("        env:\n          REF: ${{ github.head_ref }}\n        run: echo \"$REF\"\n") == []


def test_a_foreign_trigger_is_caught():
    """`pull_request_target` runs a fork's pull request with the base repository's secrets and a write token, and
    `workflow_run` runs with them after the workflow it names. Neither is in use, and each way of writing `on:` has to
    show them, by line."""
    for bad in ("pull_request_target", "workflow_run"):
        # str.format, not %s: the lint reads `s:` followed by a backslash as a drive path.
        assert foreign_triggers("on:\n  push:\n    branches: [main]\n  {t}:\n    types: [opened]\n".format(t=bad)) == [(4, bad)]
        assert foreign_triggers("name: x\non: [push, {t}]\n".format(t=bad)) == [(2, bad)]
        assert foreign_triggers("on: {t}\n".format(t=bad)) == [(1, bad)]
        assert foreign_triggers('"on":\n  pull_request:\n  {t}:\n'.format(t=bad)) == [(3, bad)]
    assert foreign_triggers("'on':\n  - push\n  - workflow_run  # a comment\n") == [(3, "workflow_run")]
    assert foreign_triggers("on: {push: {branches: [main]}, pull_request_target: {}}\n") == [(1, "pull_request_target")]
    assert foreign_triggers("on:\n  # a comment\n  push:\n    tags: [\"v*\"]\n  workflow_dispatch:\n\njobs:\n") == []
    assert foreign_triggers("on: [push, pull_request]\n") == []
    assert foreign_triggers("name: no triggers\njobs:\n") == [(0, "<no on: key>")]
    assert foreign_triggers("on:\njobs:\n") == [(1, "<no trigger read>")]
    assert foreign_triggers("on: [push,\n  pull_request_target]\n") == [(1, "<no trigger read>")]


def test_a_kept_token_is_caught():
    planted = "      - uses: actions/checkout@x\n        with:\n          fetch-depth: 0\n      - run: ls\n"
    assert keeps_credentials(planted) == [1]


def test_an_unhashed_lock_entry_is_caught():
    planted = "pytest==9.1.1 \\\n    --hash=sha256:%s\nhidden==1.0\n    # via pytest\n" % ("0" * 64)
    assert lock_entries(planted) == ({"pytest": "9.1.1", "hidden": "1.0"}, ["hidden"])
