"""The README is the first page a stranger reads, and it is written for one who has never seen GitHub: a person who writes
code skips to the technical part, and the reverse does not happen. Its order, its length, its links and its install
lines are held here, because each of them drifts when nobody is looking."""
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
BLOB = "https://github.com/latentrace/financial-osint/blob/main/"
# The order and the walk-through follow the maintainer's rewrite of the README (2026-12-03): "Get started" took the place
# of "Walk me through it", and the Google Doc became the plain-English guide linked from the intro.
ORDER = ["## What you can ask", "## Get started", "## What leaves your computer", "## For technical readers",
         "## Security", "## Licences", "## Acknowledgements", "## Contributing"]
GUIDE = "https://latentrace.org/toolkit/doc"
# the work the toolkit learned from, each credited by name, with a link where one is public
CREDITS = [("FollowTheMoney", "https://followthemoney.tech/", ("OCCRP", "OpenSanctions")),
           ("Open Contracting Data Standard", "https://standard.open-contracting.org/",
            ("Open Contracting Partnership", "OCCRP", "https://github.com/alephdata/followthemoney-ocds")),
           ("auto-ontology", "https://github.com/NVIDIA/auto-ontology", ("NVIDIA",)),
           ("muck", "https://github.com/upascal/muck",
            ("Ulysses Pascal", "hypothesis playbooks", "library of hypotheses")),
           ("Basel Institute on Governance", "https://baselgovernance.org/",
            ("Andrew Dornbierer", "Illicit Enrichment", "five new patterns")),
           ("investigation of a crypto venture's payouts",
            "https://www.propublica.org/?p=118417",
            ("ProPublica", "declared-split pattern")),
           ("zavod", "https://zavod.opensanctions.org/", ("OpenSanctions",)),
           ("Lost in Transliteration", "https://c4ads.org/tech-bulletin/lost-in-transliteration/",
            ("C4ADS", "names, numbers and dates")),
           ("News Atom", "https://newsatom.xyz/", ("Sannuta Raghu", "Reuters Institute for the Study of Journalism")),
           ("Reverse Engineer Anything", "https://github.com/morluto/rea",
            ("morluto", "REA", "reverse-engineering skill")),
           ("Following the Money in Crypto Markets", "https://github.com/0xkleio/following-the-money",
            ("Kleio Kalamaridi", "Catherine Sotirakou", "Constantinos Mourlas", "Coin Laundry")),
           ("Matt Stiles", "https://github.com/stiles", ("flight-tracer", "ezesri", "laspeedcameras.com")),
           ("Gauntlet Loop", "https://somethingbig.ai/gauntlet-loop", ("Matt Shumer",)),
           ("Elephant-Goldfish Model",
            "https://opensource.googleblog.com/2026/10/introducing-elephant-goldfish-model-plugin.html",
            ("Google's", "review loops")),
           ("Data2Story", "https://arxiv.org/abs/2606.11176",
            ("Lin, El, Shi, Lu, Torr and Zou", "checks on figures and identifiers")),
           ("Why is AI-generated language so hard to understand?", "https://arxiv.org/abs/2610.29162",
            ("Clark, Martin and Mahowald", "rules for dense sentences")),
           ("How LLMs Distort Our Written Language", "https://arxiv.org/abs/2603.18161",
            ("Abdulhai, White, Wan, Qureshi, Leibo, Kleiman-Weiner and Jaques", "rules for editing")),
           ("God's Eye View", "https://github.com/bilawalsidhu/gods-eye-view", ("Bilawal Sidhu",))]
# Claude Code for Everyone left the Acknowledgements on 2026-12-04 (the maintainer's edit); the desktop route still
# names the course and its author, and test_the_course_comes_before_the_toolkit_and_is_said_to_be_someone_elses holds it.


def plain():
    return " ".join(README.split())


def paragraphs():
    """The paragraphs above the first section, the title and the badge line under it left out."""
    return [p for p in README.split("\n## ", 1)[0].split("\n\n") if p and not p.startswith(("#", "<!--", "[!["))]


def intro():
    return " ".join(" ".join(paragraphs()).split())


def section(heading):
    return README.split("\n%s\n" % heading, 1)[1].split("\n## ", 1)[0]


def step(number):
    return section("## Get started").split("\n### %d. " % number, 1)[1].split("\n### ", 1)[0]


def desktop():
    """The Claude Code desktop route, folded under Get started."""
    return section("## Get started").split("<details>", 1)[1].split("</details>", 1)[0]


def test_no_status_comment_or_pending_line_is_left():
    assert "<!--" not in README
    assert not re.search(r"\bpending\b", README, re.I)


def test_the_sections_come_in_the_fixed_order():
    assert [h for h in re.findall(r"^## .+$", README, re.M)] == ORDER


def test_the_first_paragraph_says_what_and_for_whom():
    # The maintainer cut the tagline to its middle sentence (2026-12-07, "Update README.md", #9).
    tagline = paragraphs()[0]
    assert tagline == "**Connect the record.**", tagline
    for word in ("journalists", "nonprofits", "public records", "plain English", "don't need to write code"):
        assert word in intro(), word


def test_the_plain_english_guide_is_offered_before_the_first_section():
    """A reader for whom this site is the obstacle gets a way off it before anything else. The address is the project's
    own, so the guide behind it can move without a release."""
    links = re.findall(r"\[plain-English guide\]\((\S+?)\)", README)
    assert links == [GUIDE]
    assert GUIDE in intro()


def test_the_top_of_the_page_offers_the_start_and_the_way_past_it():
    top = intro()
    for link in ("(#get-started)", "(#for-technical-readers)"):
        assert link in top, link
    assert top.index("#get-started") < top.index("#for-technical-readers")


def test_a_reader_who_has_never_used_github_is_told_what_this_page_is():
    for words in ("New to GitHub?", "without an account or installing anything"):
        assert words in intro(), words


def test_each_link_inside_the_page_lands_on_a_heading():
    anchors = {re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-")
               for h in re.findall(r"^#+ (.+)$", README, re.M)}
    inside = re.findall(r"\]\(#([^)]+)\)", README)
    assert inside
    assert [a for a in inside if a not in anchors] == []


def test_the_walk_through_is_numbered_and_needs_no_terminal():
    """A command in the walk-through would send a first-time reader to a terminal, so its blocks hold sentences to type
    to the assistant and nothing else."""
    body = section("## Get started")
    assert [int(n) for n in re.findall(r"^### (\d+)\. ", body, re.M)] == [1, 2, 3, 4]
    blocks = [b.strip() for b in re.findall(r"^ *```(?:text)?\n(.+?)^ *```", body, re.M | re.S)]
    assert len(blocks) == 3
    for block in blocks:
        assert re.match(r"[A-Z]", block) and block.endswith((".", "?")), block
    for command in ("winget", "brew install", "uv tool", "git clone", "pip install", "/plugin ", "lt doctor"):
        assert command not in body, command


def test_the_walk_through_downloads_this_releases_plugin_zip_and_no_branch():
    """The upload takes the plugin ZIP the release attaches (tools/plugin_package.py), not GitHub's archive of the tag,
    which holds the root's manifest and the plugin folder's copy."""
    assert not re.findall(r"\(https://github\.com/latentrace/financial-osint/archive/([^)]+)\)", README)
    zips = re.findall(r"\(https://github\.com/latentrace/financial-osint/releases/download/([^)]+)\)", desktop())
    assert zips == ["v%s/latentrace-%s-plugin.zip" % (VERSION, VERSION)]
    assert "v%s plugin ZIP" % VERSION in desktop()


def test_the_plugin_folder_is_one_the_upload_takes():
    """Anthropic's pages on uploads (read 2026-12-13): an archive that holds one .claude-plugin/plugin.json, at its top
    or inside a single folder, at most 5,000 files and 200 MB. The plugin ZIP is the plugin folder with its manifest at
    the top."""
    made = {"__pycache__", ".pytest_cache"}
    folder = ROOT / "plugin"
    files = [p for p in folder.rglob("*") if p.is_file() and not made & set(p.relative_to(folder).parts)]
    manifests = [p for p in files if p.parts[-2:] == (".claude-plugin", "plugin.json")]
    assert manifests == [folder / ".claude-plugin" / "plugin.json"]
    assert not (folder / "bin").exists()
    assert len(files) <= 5000
    assert sum(p.stat().st_size for p in files) <= 200 * 1024 * 1024


def test_the_course_comes_before_the_toolkit_and_is_said_to_be_someone_elses():
    """The course has Claude install a program, which the injection gate refuses once the plugin is in."""
    route = " ".join(desktop().split())
    for words in ("Optional", "https://ccforeveryone.com/", "by Carl Vellotti", "before adding the toolkit",
                  "installs a small program"):
        assert words in route, words
    assert route.index("ccforeveryone.com") < route.index("ZIP")


def test_the_first_question_has_a_known_answer():
    assert "Where can I look up a legal entity identifier?" in step(2) and "**CORP-03**" in step(2)
    catalogue = (ROOT / "docs" / "sources" / "Data_Catalogue.md").read_text(encoding="utf-8")
    assert re.search(r"^\| CORP-03 \| \[GLEIF\]", catalogue, re.M)


def test_the_page_says_what_leaves_the_computer():
    body = section("## What leaves your computer")
    for words in ("sends nothing to Latent Trace", "makes no network connections", "driver", "does not control"):
        assert words in body, words


def test_the_page_says_what_the_plugin_runs_sends_and_fetches():
    """Anthropic's directory reads the README for everything a plugin runs, sends or fetches."""
    bullet = "- **Plugins and skills.** "
    line = next(x for x in section("## What leaves your computer").splitlines() if x.startswith(bullet))
    sentences = re.split(r"(?<=\.) ", line[len(bullet):])
    runs = [s for s in sentences if s.startswith("Claude Code runs ")]
    assert runs and all(h in runs[0] for h in ("three local hooks", "session notice", "injection gate",
                                                "commit-claim guard"))
    assert sentences[sentences.index(runs[0]) + 1] == "These require Python and make no network connections."
    assert "The skills and documents send nothing on their own." in sentences
    client = sentences.index("The skills and documents send nothing on their own.") + 1
    assert sentences[client].startswith("Your AI client sends your questions")
    assert sentences[client + 1] == "The toolkit does not control that model."


def test_the_licences_name_the_mark_as_held_apart():
    """The mark is named as the plugin's icon and not by its file: Anthropic's directory refuses a README that names an
    image it lets through unread (UNREAD_ASSET_REFERENCED, 2026-12-14)."""
    licences = section("## Licences")
    assert "reserves all rights to its icon" in licences and "Neither open licence covers it" in licences
    assert "LICENSES/LicenseRef-LatentTrace-Mark.txt" in licences
    assert "icon.png" not in README


def test_the_acknowledgements_credit_each_project_by_name_and_link():
    """A credit cut to clear a lint is a credit lost, so each one is held here: the project's
    name as its link where a public page exists, and the people or organizations behind it in the same line."""
    lines = [x for x in section("## Acknowledgements").splitlines() if x.startswith("- ")]
    assert len(lines) == len(CREDITS)
    for name, url, behind in CREDITS:
        mark = "[%s](%s)" % (name, url) if url else name
        line = next((x for x in lines if mark in x), None)
        assert line, name
        for words in behind:
            assert words in line, words


def test_the_position_on_sources_and_accuracy_is_stated():
    text = plain()
    for words in ("free, open source and built on open records",
                  "catalogue identifies sources that charge for access or require a key",
                  "no claims about accuracy beyond what our published audits cover",
                  "Check the original records before relying on any finding"):
        assert words in text, words


def test_the_licences_no_warranty_terms_are_stated():
    text = plain()
    assert "Apache-2.0 sections 7 and 8" in text and "CC BY 4.0 section 5" in text


def test_the_case_and_its_names_are_said_to_be_invented_here_and_on_the_case_page():
    assert "people, organizations and events in the case are fictional" in step(3)
    assert "Every name, number and event is invented." in (ROOT / "demo" / "CASE.md").read_text(encoding="utf-8")


def test_the_word_targets_hold():
    """1,550 words for what a first-time reader reads, and 1,200 for the rest but the Security section, which the
    security review added and holds to its own length in tests/test_security_docs.py, and the Acknowledgements, which
    hold to 415 of their own so a credit never costs another section its words. The first two caps
    were 950 and 1,000 until the maintainer's rewrite of 2026-12-03, which ran to 1,220 and 1,085; they were raised to
    1,250 and 1,100 from 2026-12-04. The first cap was raised to 1,300 on 2026-12-09 (#13) and to 1,550 after
    expanding What you can ask to six rows and adding the 16-skill summary table, which brought that section to
    1,478 words. The Acknowledgements cap was raised from 350 to 375 on 2026-12-09 after adding Reverse Engineer
    Anything (#17) and linking the intro to the Method page, which brought that section to 356 words.
    It was raised to 405 on 2026-12-15 for the Open Contracting Data Standard and followthemoney-ocds, whose codes and
    mapping the contract crosswalk uses, which brought that section to 404 words. The cap for the rest was raised
    from 1,100 to 1,160 on 2026-12-16 for the web capture's line in What leaves your computer, which brought those
    sections to 1,156 words, and to 1,175 on 2026-12-19 for the maintainer's sentence on the Zenodo archive in
    Licences (#35), which brought them to 1,175. It was raised to 1,200 on 2026-12-23 for the maintainer's plain-English
    rewrite, which splits long sentences and lists the licences one to a line, and brought them to 1,198. The same
    rewrite writes each credit as a full sentence, so the Acknowledgements cap went from 405 to 415 that day, for a
    section of 413 words. It was raised to 455 on 2026-12-24 for How LLMs Distort Our Written Language, which the
    maintainer asked to credit, and which brought that section to 452 words, and to 490 the same day for the
    Elephant-Goldfish Model, also at the maintainer's request, which brought it to 485. It was raised to 550 on
    2026-12-29 for the investigation the declared-split pattern comes from and the bulletin whose examples led to three
    matching fixes, which brought it to 545."""
    assert len(README.split("\n## What leaves your computer\n")[0].split()) <= 1550
    assert sum(len(section(h).split()) for h in ORDER[2:] if h not in ("## Security", "## Acknowledgements")) <= 1200
    assert len(section("## Acknowledgements").split()) <= 550


def test_the_technical_part_names_each_route():
    body = section("## For technical readers").split("### Project tree")[0]
    assert re.findall(r"^### (.+)$", body, re.M) == ["Plugins", "Command-line tools (CLI)", "Catalogue server (MCP)",
                                                     "Clone the repository"]


def test_the_install_lines_are_the_decided_ones():
    for line in ("/plugin marketplace add latentrace/financial-osint", "/plugin install latentrace@latentrace",
                 "winget install astral-sh.uv", "brew install uv", "uv tool install --python 3.13 ",
                 "lt doctor --profile solo", "git clone https://github.com/latentrace/financial-osint",
                 "python3 tools/lt.py doctor --profile solo", "python3 orient.py",
                 'python3 -m pytest -q -m "not live_graph"', "py -3.13"):
        assert line in README, line


def test_the_wheel_address_is_this_version():
    addresses = re.findall(r"releases/download/v([\d.]+)/latentrace_toolkit-([\d.]+)-py3-none-any\.whl", README)
    assert addresses and set(addresses) == {(VERSION, VERSION)}


def test_each_relative_link_sits_in_the_published_set_and_exists():
    """The site publishes the README and docs/ alone, so a relative link anywhere else would die there."""
    links = [t for t in re.findall(r"\]\(([^)#\s]+)", README) if not t.startswith(("http://", "https://", "mailto:"))]
    assert links
    assert [t for t in links if not t.startswith("docs/")] == []
    assert [t for t in links if not (ROOT / t).exists()] == []


def test_each_file_view_link_names_a_real_file():
    targets = re.findall(r"\]\(%s([^)#\s]+)" % re.escape(BLOB), README)
    assert targets
    assert [t for t in targets if not (ROOT / t).exists()] == []


def test_the_project_tree_names_what_exists():
    block = README.split("### Project tree")[1].split("```")[1]
    names = [line.split()[0] for line in block.splitlines() if line.strip()]
    assert names
    top = None
    for name in names:
        if name.startswith("./"):
            continue
        indented = next(l for l in block.splitlines() if l.strip().startswith(name)).startswith(" ")
        path = (top / name) if indented and top else ROOT / name
        assert path.exists(), name
        if not indented:
            top = ROOT / name


def test_agents_names_only_documents_in_this_tree():
    """A directory or a dated path in AGENTS.md is one a job creates, and a plain file must exist already."""
    named = re.findall(r"`(docs/[^`\s<]+\.md)`", (ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    assert named
    assert [n for n in named if not (ROOT / n).exists()] == []


def test_the_clone_route_installs_before_it_reads_the_graph():
    """orient.py runs state.py, which needs pandas, so on a clean machine the install comes first."""
    assert README.index("python3 -m pip install -r requirements-test.txt") < README.index("python3 orient.py")


def test_the_scale_down_note_is_there():
    assert "You can work alone without setting up an approval key." in plain()


def test_the_skills_guide_lists_every_shipped_skill_and_every_link_resolves():
    """docs/skills.md indexes every skill in skills/ (the 16 plugin skills plus the 4 invoked by name),
    and README.md names all 16 plugin skills so visitors do not have to browse folders to see what ships."""
    guide_path = ROOT / "docs" / "skills.md"
    guide = guide_path.read_text(encoding="utf-8")
    assert "](docs/skills.md)" in README
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    plugin_skills = [Path(p).name for p in plugin["skills"]]
    all_skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    for name in plugin_skills:
        assert "`%s`" % name in README, name
    for name in all_skills:
        link = "%sskills/%s/SKILL.md" % (BLOB, name)
        assert link in guide, name
    rel_links = [t for t in re.findall(r"\]\(([^)#\s]+)", guide) if not t.startswith(("http://", "https://", "mailto:"))]
    assert rel_links
    assert [t for t in rel_links if not (guide_path.parent / t).exists()] == []
    blob_targets = re.findall(r"\]\(%s([^)#\s]+)" % re.escape(BLOB), guide)
    assert blob_targets
    assert [t for t in blob_targets if not (ROOT / t).exists()] == []


def test_the_readme_guardrail_hooks_match_hooks_json():
    """Both README.md and docs/skills.md list the exact hook scripts wired in hooks/hooks.json: the name run-hook.sh is
    given, or the gate its own launcher starts."""
    hooks_cfg = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    gate = re.search(r"/hooks/(\w+)\.py", (ROOT / "hooks" / "run-gate.sh").read_text(encoding="utf-8")).group(1)
    names = []
    for entries in hooks_cfg.values():
        for entry in entries:
            for hook in entry["hooks"]:
                command = hook["command"]
                names.append(gate if "/hooks/run-gate.sh" in command else command.split()[-1])
    assert names == ["session_notice", "injection_gate", "commit_claim"]
    guide = (ROOT / "docs" / "skills.md").read_text(encoding="utf-8")
    for name in names:
        assert "`%s`" % name in README, name
        assert "`%s`" % name in guide, name

