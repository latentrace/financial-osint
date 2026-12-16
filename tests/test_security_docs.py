"""The three pages that tell a reader about this toolkit's security: the README's Security section, SECURITY.md and
docs/Security_Review.md. Each claim pairs with a receipt, so the words that carry no receipt are refused here, the
pages print no count of findings, and every install line names a release.

The banned words are the review's own list. An adjective such as "secure" asks the reader to
trust it, and these pages give the reader something to check instead.
"""
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
POLICY = ROOT / "SECURITY.md"
REVIEW = ROOT / "docs" / "Security_Review.md"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
# The severities a findings table would list by. The review page prints no such table (2026-12-04): a count of
# open findings gives a reader nothing to act on, and the limits a user needs are in the threat model and the
# precautions page.
SEVERITIES = ("Critical", "High", "Moderate / Medium", "Moderate", "Medium", "Low")
# A number beside a word for findings that are open, accepted or fixed, in either order.
FINDING_COUNT = re.compile(
    r"\b\d+\s+(?:\w+\s+){0,3}?(?:findings?|issues|vulnerabilit(?:y|ies)|risks?)\b"
    r"|\b(?:findings?|issues|vulnerabilit(?:y|ies)|risks?)\b[^.\n|]{0,40}?\b\d+\b"
    r"|\b\d+\s+(?:are|were|remain|stay)\s+(?:open|fixed|accepted|remediated|outstanding|unresolved)\b",
    re.IGNORECASE,
)

BANNED = re.compile(
    r"\b(secure|secured|securely|safe|safely|safer|safest|hardened|bulletproof|enterprise-grade|fully protected|"
    r"no vulnerabilities|unhackable|impenetrable|guaranteed)\b",
    re.IGNORECASE,
)


def text(path):
    return path.read_text(encoding="utf-8")


def readme_section():
    body = text(README)
    return body.split("\n## Security\n", 1)[1].split("\n## ", 1)[0]


def banned_words(prose):
    return sorted({m.group(0).lower() for m in BANNED.finditer(prose)})


def review_table(body=None):
    """Severity -> (found, fixed, accepted, open), read from a findings table in the page, or in body."""
    rows = {}
    for line in (text(REVIEW) if body is None else body).splitlines():
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] in SEVERITIES + ("Total",):
            rows[cells[0]] = tuple(int(c) for c in cells[1:])
    return rows


# ---- The words ----


@pytest.mark.parametrize("name, prose", [
    ("the README's Security section", lambda: readme_section()),
    ("SECURITY.md", lambda: text(POLICY)),
    ("docs/Security_Review.md", lambda: text(REVIEW)),
])
def test_no_page_uses_a_word_the_review_banned(name, prose):
    assert banned_words(prose()) == [], name


def test_the_word_check_catches_the_planted_overstatement():
    assert banned_words("Each release is attested, and the toolkit is fully secure.") == ["secure"]
    assert banned_words("Hardened and bulletproof, with no vulnerabilities.") == ["bulletproof", "hardened",
                                                                                 "no vulnerabilities"]
    assert banned_words("Security, safety and the hardening of a workflow are topics, and no claim.") == []


# ---- The README's section ----


def test_the_readme_section_stays_about_twelve_lines():
    lines = [line for line in readme_section().splitlines() if line.strip()]
    assert len(lines) <= 14
    assert len(readme_section().split()) <= 400


def test_the_readme_section_links_the_review_and_the_policy():
    section = readme_section()
    assert "(docs/Security_Review.md)" in section
    assert "SECURITY.md" in section


def test_the_readme_section_prints_no_count_of_findings():
    section = " ".join(readme_section().split())
    assert FINDING_COUNT.findall(section) == []


def test_the_readme_section_names_what_to_watch_for():
    section = " ".join(readme_section().split())
    for words in ("release page", "not on PyPI", "latentrace-financial-osint-mcp", "hooks and settings", "Keep keys out", "stop", "Sources see your queries",
                  "security advisories"):
        assert words in section, words


# ---- The review page ----


def test_the_review_page_prints_no_table_of_findings_by_severity():
    assert review_table() == {}
    assert [line for line in text(REVIEW).splitlines() if line.lstrip().startswith("|")] == []
    assert "### Fixed" not in text(REVIEW) and "### Accepted" not in text(REVIEW)


def test_the_review_page_prints_no_count_of_findings():
    assert FINDING_COUNT.findall(text(REVIEW)) == []


def test_the_count_checks_catch_a_planted_table_and_a_planted_sentence():
    planted = "| Severity | Identified | Remediated | Accepted | Open |\n|---|---:|---:|---:|---:|\n| High | 3 | 2 | 0 | 1 |\n"
    assert review_table(planted) == {"High": (3, 2, 0, 1)}
    for sentence in ("The review found 9 issues.", "Of these, 4 are fixed.", "Open findings: 2.",
                     "There are 3 open findings.", "One high-severity finding and 2 accepted risks remain."):
        assert FINDING_COUNT.search(sentence), sentence
    assert not FINDING_COUNT.search("The toolkit underwent three security review passes between November and "
                                    "December 2026. Every critical finding identified in review has been remediated.")


def test_the_review_page_says_where_open_findings_and_user_limits_are():
    body = " ".join(text(REVIEW).split())
    assert "Every critical finding identified in review has been remediated." in body
    assert "tracked privately" in body
    assert "(Threat_Model.md)" in body and "(precautions.md)" in body


def test_the_review_does_not_claim_a_setting_it_has_not_read():
    """Each setting row either says in its last cell the date it was read and what that showed, or says plainly that
    it was not read; or the page says plainly that none has been read."""
    body = text(REVIEW)
    if "## The repository's settings" not in body:
        return                              # the rewrite of 2026-12-04 has no settings table
    settings = body.split("## The repository's settings", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in settings.splitlines() if line.startswith("| ") and not line.startswith("| Setting")]
    if "None of these had been read" not in settings:
        for row in rows:
            read = row.strip().strip("|").split("|")[-1].strip()
            assert re.match(r"\d{4}-\d{2}-\d{2}: \S", read) or read.startswith("Not read"), row


def test_the_settings_check_catches_a_row_that_claims_without_a_date():
    row = "| Immutable releases | A published release's files or tag changing afterwards | on |"
    read = row.strip().strip("|").split("|")[-1].strip()
    assert not (re.match(r"\d{4}-\d{2}-\d{2}: \S", read) or read.startswith("Not read"))


def test_the_commands_the_review_prints_name_files_this_tree_holds():
    tests = re.findall(r"\btests/(test_\w+\.py)", text(REVIEW))
    assert [t for t in tests if not (ROOT / "tests" / t).exists()] == []


def test_each_relative_link_on_the_review_page_exists():
    links = [t for t in re.findall(r"\]\(([^)#\s]+)", text(REVIEW)) if not t.startswith(("http://", "https://"))]
    assert [t for t in links if not (REVIEW.parent / t).exists()] == []


# ---- The policy ----


def test_the_policy_offers_private_reporting_on_github_beside_the_mailbox():
    body = text(POLICY)
    assert "https://github.com/latentrace/financial-osint/security/advisories/new" in body
    assert "info@latentrace.org" in body


def test_the_policy_puts_the_toolkit_pages_in_scope():
    scope = text(POLICY).split("## What is in scope", 1)[1].split("\n## ", 1)[0]
    assert "https://latentrace.org/toolkit/" in scope


def test_the_policy_keeps_the_window_and_its_exception():
    body = " ".join(text(POLICY).split())
    assert "ninety days" in body
    assert "already being exploited" in body


def test_the_policy_states_the_maintainers_commitments():
    commitments = " ".join(text(POLICY).split("## What the maintainers commit to", 1)[1].split("\n## ", 1)[0].split())
    for words in ("release workflow", "three times", "SHA256SUMS", "provenance attestation", "pinned to a full commit",
                  "hash", "each minor release", "wave of attacks"):
        assert words in commitments, words


# ---- Every install line names this release ----

PAGES = [README, POLICY, REVIEW, ROOT / "docs" / "plugin.md", ROOT / "docs" / "codex.md"]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_marketplace_line_from_github_names_a_release(page):
    body = text(page)
    adds = re.findall(r"marketplace add latentrace/financial-osint(\S*)", body)
    for suffix in adds:
        assert re.match(r"@v\d+\.\d+\.\d+\b", suffix), (page.name, suffix)
    if adds:
        assert adds[0].startswith("@v" + VERSION), (page.name, adds[0])


@pytest.mark.parametrize("page", [POLICY, REVIEW], ids=lambda p: p.name)
def test_every_release_the_verify_steps_name_is_this_version(page):
    body = text(page)
    tags = set(re.findall(r"\bv(\d+\.\d+\.\d+)\b", body))
    wheels = set(re.findall(r"latentrace_toolkit-([\d.]+)-py3-none-any\.whl", body))
    assert tags <= {VERSION} and wheels <= {VERSION}
    if page == POLICY:
        assert tags and wheels                # the policy prints the verify steps; the review page need not
