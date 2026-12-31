# Latent Trace toolkit

[![FollowTheMoney Project](https://img.shields.io/badge/FollowTheMoney-Project-52675F)](https://followthemoney.tech/community/projects/)
[![DOI: 10.5281/zenodo.25301514](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25301514-52675F)](https://doi.org/10.5281/zenodo.25301514)

[![Latent Trace open-source investigative toolkit. Three questions: Who owns it? Who paid whom? Who decided? A three-layer diagram: on top, a company tower, a government building, a factory and a yacht; in the middle, a brass path linking four numbered points; at the base, the records the path rests on: a company register extract, a campaign finance schedule, a contract and a court filing, each with one brass line.](https://latentrace.org/img/share/toolkit-readme-v1.png)](https://latentrace.org/toolkit/)

**Connect the record.**

The Latent Trace toolkit gives journalists, nonprofits, and independent researchers free, open source tools for public accountability work. Use AI to find public records, follow the money, test hypotheses, and link your findings to primary evidence.

Use the AI assistant you already know: ChatGPT, Codex, Claude, Claude Code, Google Antigravity (Gemini), or another compatible assistant. Ask questions in plain English. You don't need to write code.

New to GitHub? Start with the [plain-English guide](https://latentrace.org/toolkit/doc). You can browse the toolkit without an account or installing anything.

[Get started](#get-started) · [16 research skills](docs/skills.md) · [200+ public-records sources](docs/sources/Data_Catalogue.md) · [Technical setup](#for-technical-readers)

Latent Trace is an independent nonprofit research and civic-education organization. [Learn more](https://latentrace.org/toolkit/).

We build on [FollowTheMoney](https://followthemoney.tech/), an open data standard that OCCRP and OpenSanctions developed. It gives investigators a common way to describe people, companies, and their relationships across sources.

[FollowTheMoney project](https://followthemoney.tech/community/projects/) · [Reviewed and listed by OSINTtools.io, December 24, 2026](https://osinttools.io/tools/latent-trace-financial-osint/) · [GitHub MCP Registry](https://github.com/mcp/org.latentrace/financial-osint)

## What you can ask

| You ask | The toolkit helps you |
|---|---|
| Which company registers can I search for free, with no sign-up? | Search 200+ reviewed public-records sources. Find relevant registries, what they cover and how to access them (`lt-catalogue`). |
| Did a contractor give to an official's campaign before a contract was awarded? | Write a brief that names the records to request and the evidence that would disprove the hypothesis (`lt-investigation-scoping`). |
| Are these two similarly named companies the same entity or parent and subsidiary? | Compare registry IDs and primary filings. A name match alone is never enough to merge two entities (`lt-entity-resolution`). |
| Find federal court dockets, parties, and counsel involving this company. | Search CourtListener and Descrybe for dockets, opinions and citations. Extract structured litigation records (`lt-legal-research`, `lt-courtlistener-litigation`). |
| Check this draft for legal risk before I send it. | Flag legal risks in the draft, its sources or the way you obtained them. Identify what would resolve each issue. This is not legal advice (`lt-prepublication-review`). |
| Cut AI phrasing and check whether this draft overstates its evidence. | Challenge the draft's claims and check its numbers against the sources. Rewrite dense sentences in plain English (`lt-editorial-judge`, `lt-invisible-writing`). |

The catalogue lists sources and how to reach them. It contains no copies of the underlying records. The toolkit uses instructions and safeguards to help you link claims to evidence. AI can still make mistakes.

We publish our [methods](https://latentrace.org/operating-model) and make no claims about accuracy beyond what our published audits cover ([ledger](https://latentrace.org/ledger) and [audit pass 01](https://latentrace.org/ledger-pass-01)). Check the original records before relying on any finding.

### What the 16 skills cover

| Workflow | Skills |
|---|---|
| **Find sources and records** | `lt-catalogue`, `lt-research-triage`, `lt-legal-research`, `lt-courtlistener-litigation`, `lt-registry-kit` |
| **Plan investigations, import and model records** | `lt-investigation-scoping`, `lt-hydration-kickoff`, `lt-ftm-schema`, `lt-entity-resolution`, `lt-graph-mutation` |
| **Legal, editorial, and technical review** | `lt-editorial-judge`, `lt-prepublication-review`, `lt-legal-desk`, `lt-reverse-engineering` |
| **Write and organize research tasks** | `lt-invisible-writing`, `lt-task-cards` |

The [skills and hooks guide](docs/skills.md) describes each skill, which assistants support it, and example prompts. It also describes the four repository skills you must call by name.

<a id="walk-me-through-it"></a>

## Get started

### 1. Choose your assistant

Use the assistant that fits your work. The toolkit is free. Some AI services and data sources charge separately.

**Just getting started?** Add the toolkit to a ChatGPT or Claude project to try four of the skills without installing software. If you need to work with files and run programs, use Codex, Claude Code, Antigravity, or another coding assistant. You can still give it instructions in plain English.

| If you use | Setup | What you get |
|---|---|---|
| **ChatGPT or Claude** | [Add the toolkit to a project](docs/project.md) | Four skills for finding public records, checking drafts for legal risks, planning research tasks, and editing prose. No installation or terminal required. |
| **OpenAI Codex** | [Install the plugin](docs/codex.md) | 16 research skills, the source catalogue, and method documents. |
| **Anthropic Claude Code** | [Install the plugin](docs/plugin.md) or use the desktop steps below | 16 research skills, the catalogue and method documents. Claude Code also runs local guardrail hooks when Python is available. |
| **Google Antigravity (Gemini)** | [Install the plugin or open a workspace](docs/antigravity.md) | Research skills, the catalogue, and method documents. A workspace also loads the project rules. |
| **VS Code, Cursor, Claude Desktop or another compatible MCP client** | [Connect the catalogue server](docs/catalogue_server.md) | Search the source catalogue directly from your assistant. |
| **Just the source catalogue (`skills.sh`)** | `npx skills add latentrace/follow-the-money` ([repo](https://github.com/latentrace/follow-the-money), [skills.sh](https://www.skills.sh/latentrace/follow-the-money/find-public-records)) | One standalone skill (`find-public-records`) with the reviewed catalogue. It contains no records, fetches nothing, and runs no toolkit hooks or drivers. |
| **Another AI coding assistant** | [Open a local copy of the toolkit](#clone-the-repository) | Use [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md) to introduce your assistant to the toolkit's files, skills, and methods. Automatic skill loading depends on the assistant. |

Only Claude Code runs the toolkit's own hooks for blocking commands and checking claims about commits. Other assistants do not run these hooks. The platform guides explain what we tested, what each assistant supports, and what you need to install separately.

Before you install a specific version, check that it is available on the [releases page](https://github.com/latentrace/financial-osint/releases). If it isn't, use a local copy of the repository when the setup guide supports it.

### 2. Ask your first question

Start a new session in your assistant or a new chat in your toolkit project. If your coding assistant asks for a working folder, choose an empty folder or open the toolkit itself as a workspace. Ask:

```text
Where can I look up a legal entity identifier?
```

A legal entity identifier (LEI) is a globally recognized identifier for an organization. Your assistant should cite **CORP-03** from the toolkit's catalogue, the entry for the Global Legal Entity Identifier Foundation (GLEIF).

If you don't see that source, ask again with `Use lt-catalogue.` Or ask your assistant to search the catalogue server if you connected it. Allow the assistant to read the relevant toolkit files if prompted. If CORP-03 still doesn't appear, check your installation or the files you uploaded to your project.

### 3. Practice on a fictional investigation

The [demo case](https://github.com/latentrace/financial-osint/blob/main/demo/CASE.md) follows a harbor contract and a vote. All people, organizations and events in the case are fictional. In a coding assistant with access to the toolkit's files, ask:

```text
Open demo/CASE.md in the Latent Trace toolkit. Walk me through the case as a beginner, one question at a time.
```

Read the [worked hypothesis brief](docs/worked_hypothesis_brief.md) for an example of how to turn a research question into a testable investigation.

### 4. Start your own investigation

Describe what you want to find out. Leave out confidential information and anything that could identify a protected source. See [What leaves your computer](#what-leaves-your-computer) before working with sensitive material.

### Other ways to get started

**No installation or account:** Browse the [public-records catalogue](docs/sources/Data_Catalogue.md) directly. If your assistant can open web pages, you can also ask it:

```text
Read https://github.com/latentrace/financial-osint and explain how it could help me with my research. Then ask what I'm trying to find out.
```

Reading the README gives your assistant an overview. It does not install the toolkit or load the skills. The catalogue is too long for many ordinary chats. Use a project, plugin or catalogue server to work with it.

<details>
<summary><strong>Claude Code: desktop installation without a terminal</strong></summary>

Allow about 20 minutes. You need a Windows or Mac computer and a Claude plan that includes Code ([current pricing](https://claude.com/pricing)).

1. Install the [Claude desktop app](https://claude.com/download), sign in and select **Code** in the left sidebar.
2. Optional: try [Claude Code for Everyone](https://ccforeveryone.com/), a free, game-like course by Carl Vellotti. The first part takes about three hours; stop whenever you like. Complete the course before adding the toolkit. It installs a small program that the toolkit's guardrail would otherwise block. On a work computer, check with your administrator first.
3. Download the [v0.2.10 plugin ZIP](https://github.com/latentrace/financial-osint/releases/download/v0.2.10/latentrace-0.2.10-plugin.zip) when the release is available. Leave it compressed. If your Mac extracts it automatically, right-click the folder and choose **Compress**. Use the resulting ZIP.
4. In Claude, select **Customize → Plugins → Add → Upload plugin** and choose the ZIP. If the upload option is missing on a work account, check with your administrator. This installation does not update automatically. You can remove it from the plugin's menu.
5. Open a new **Code** session and ask the first question above. If Code asks you to upgrade, check whether your plan includes it. If the guardrails are off, the skills still work; the [plugin guide](docs/plugin.md) explains how to enable them.

</details>

Need help? Email [info@latentrace.org](mailto:info@latentrace.org). Tell us which assistant you use, what you asked, and what happened. Leave out confidential information.

## What leaves your computer

The toolkit sends nothing to Latent Trace. Your AI provider receives what you submit to its chat service. Websites you search can see your queries.

Which information leaves your computer depends on how you use the toolkit.

- **Plugins and skills.** The skills and documents send nothing on their own. Your AI client sends your questions and any material a skill reads to its model. The toolkit does not control that model. Claude Code runs three local hooks: the session notice, injection gate and commit-claim guard. These require Python and make no network connections. The other documented assistants do not run these hooks.
- **ChatGPT and Claude projects.** The files you upload and your prompts go to the company that runs the project. Projects run no toolkit programs or guardrails.
- **Source drivers.** Each driver is a program for a particular source. It sends your query (such as a name) and your key if the source requires one.
- **The catalogue server** runs locally, makes no network connections, requires no key and keeps no record of your queries.
- **Web capture.** In a local copy of the repository, this tool opens the page you request in Chrome with a fresh profile and no cookies. It saves what the browser received in a WACZ archive on your machine. The website's servers see your network address, as on any visit. The capture tool's own connections stay on your machine.
- **Installers.** uv downloads the toolkit, its dependencies and Python if you don't already have it. Git, pip, your installer and browser contact their respective sources. On macOS and Linux, `orient.py` checks the default branch on your git remote and fetches it if your local copy differs.

## For technical readers

This repository contains the research methods, data schemas, source catalogue, hypothesis library, agent skills, guardrails, and Python package behind Latent Trace's knowledge graph. Choose the installation that fits what you need. Unless a guide says otherwise, the commands are for Windows and macOS. We have not tested Linux. See each guide for its testing limits.

### Plugins

Claude Code, Codex and Antigravity support the research skills and method documents. Install the catalogue server and Python CLI separately. Only Claude Code runs the toolkit's documented guardrail hooks.

**OpenAI Codex** ([installation guide](docs/codex.md))

```sh
codex plugin marketplace add latentrace/financial-osint@v0.2.10
codex plugin add latentrace@latentrace
```

**Anthropic Claude Code** ([installation guide](docs/plugin.md))

Run these inside Claude Code:

```text
/plugin marketplace add latentrace/financial-osint@v0.2.10
/plugin install latentrace@latentrace
```

**Google Antigravity** ([installation guide](docs/antigravity.md))

With Git and Google's `agy` command-line tool installed:

```sh
git clone https://github.com/latentrace/financial-osint toolkit
agy plugin validate toolkit
agy plugin install toolkit
```

The Codex and Claude Code commands require the named release. The Antigravity commands clone the default branch. See its guide for versioning, validation warnings and workspace setup.

### Command-line tools (CLI)

Install uv with `winget install astral-sh.uv` on Windows or `brew install uv` on macOS. Once the named release is available, install the CLI:

```sh
uv tool install --python 3.13 https://github.com/latentrace/financial-osint/releases/download/v0.2.10/latentrace_toolkit-0.2.10-py3-none-any.whl
lt doctor --profile solo
```

Run `lt source list` to see which drivers are available. The `lt run` command passes your key to a driver and runs only committed files. Runs that use a key require a local clone of the repository.

### Catalogue server (MCP)

Connect the catalogue server to Codex, Claude Code, Claude Desktop, VS Code, Cursor or any client that can start a local Model Context Protocol (MCP) server. Install uv as above. Add the configuration for your client from the [catalogue server guide](docs/catalogue_server.md), then restart the client. The server searches the catalogue only. It does not fetch the underlying records. [PyPI downloads](https://extops.dev/plugins/mcp/org.latentrace/financial-osint).

### Clone the repository

Clone the repository if you are a developer or use an assistant that works directly with local files. You need Git and Python 3.13. Open the folder in your assistant and have it read [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md). Antigravity also registers 16 skills when you open the clone as a workspace.

```sh
git clone https://github.com/latentrace/financial-osint
cd financial-osint
python3 -m pip install -r requirements-test.txt
python3 tools/lt.py doctor --profile solo
python3 orient.py
python3 -m pytest -q -m "not live_graph"
```

On Windows, use `py -3.13` in place of `python3`. `orient.py` writes reports under `work/` and updates any installed Claude desktop skill of the same name.

### Project tree

```
docs/              the rules and the guides
  PROJECT_INSTRUCTIONS.md   the rules
  Threat_Model.md           what the guardrails stop
  sources/           the catalogue and a note per source
  antigravity.md
  catalogue_server.md
  codex.md
  Network.md
  plugin.md
  precautions.md
  project.md
  skills.md
  worked_hypothesis_brief.md
demo/              the invented case and its five CSVs
schema/            the five storage schemas
skills/            the agent skills
inputs/            patterns, screens and vocabulary
wt/                the Python package and its drivers
tools/             lt, the hooks and the job tooling
hooks/             the plugin's guardrails
tests/             the public suite
AGENTS.md          where any AI coding agent starts
CLAUDE.md          the rules for Claude Code
orient.py          prints the state of the graph
```

### Running it alone

You can work alone without setting up an approval key. `--profile solo` skips the vault and write-approval checks and explains why. It exits with code 0 if all other checks pass. Without a key file, Claude Code waits for you to approve every write to the canonical graph when you use this repository's settings.

Other AI coding assistants do not run these hooks. When an assistant reads [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md), compliance depends on the model and the person using it. The Antigravity plugin does not load that file automatically. Use your assistant's own approval and sandbox settings to retain human control over writes.

### Guardrail hooks (Claude Code)

| Hook | Event | What it checks |
|---|---|---|
| `session_notice` | `SessionStart` | Prints the plugin path and warns if Python is missing or hooks are off. |
| `injection_gate` | `PreToolUse` (`Bash`, `PowerShell`) | Refuses shell installs, piped fetches, privilege commands, and full-environment uploads. |
| `commit_claim` | `Stop` | Prompts Claude Code to check once if it claims a commit state without running `git status`, `log`, or `diff`. |

See [the plugin guide](docs/plugin.md) for exact rules and `LT_HOOKS_OFF`.

## Security

Security reviews on November 7, November 13-16 and December 4, 2026, examined what runs on a local machine and how the toolkit is built and distributed. These reviews took place before the first public release. [The security review](docs/Security_Review.md) documents the scope, method and checks we ran on a release candidate.

Verify the wheel with `gh attestation verify <wheel> --repo latentrace/financial-osint`. Use the same check for either wheel or either release ZIP, including copies from Zenodo. If verification fails, do not treat the file as a Latent Trace release.

In Claude Code and Codex, pin the plugin to a published tag such as `latentrace/financial-osint@v0.2.10`. This installs the named release rather than the current default branch, provided the tag has not moved. See the Antigravity guide for its versioning limits. [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) has the complete verification steps.

Follow these precautions. [The precautions guide](docs/precautions.md) explains each one in full. [The network guide](docs/Network.md) lists every host the toolkit contacts.

- Install a specific version from this repository's release page. The full toolkit is not on PyPI. Latent Trace publishes only `latentrace-financial-osint-mcp` there, which contains the catalogue server alone.
- Before you update, read the release notes on hooks and settings. If a release changes what runs at session start, on each command or when a session stops, its notes list the changed files.
- Keep keys out of the repository and your conversations. Store them in a secrets vault such as Bitwarden Secrets Manager. Set a spending limit for each provider key and rotate it when a tool you use reports a breach.
- Stop if your assistant proposes to install or run something it found in a web page, record, issue, or pull request. The injection gate checks for these attacks one command at a time. It can miss commands that use patterns it does not recognize.
- Sources see your queries. Someone monitoring access to their own records or a service logging lookups can learn who is searching.
- Watch this repository's security advisories, and report a vulnerability privately, as SECURITY.md says.

## Licences

Copyright 2026 Latent Trace. The toolkit is free, open source and built on open records. The catalogue identifies sources that charge for access or require a key.

- The documents, catalogue and pattern library use the Creative Commons Attribution 4.0 International licence ([LICENSE-docs](https://github.com/latentrace/financial-osint/blob/main/LICENSE-docs)).
- The rest of the toolkit, including code and skills, uses the Apache License, Version 2.0 ([LICENSE](https://github.com/latentrace/financial-osint/blob/main/LICENSE)), except for the Latent Trace mark.
- Latent Trace reserves all rights to its icon. Neither open licence covers it ([its terms](https://github.com/latentrace/financial-osint/blob/main/LICENSES/LicenseRef-LatentTrace-Mark.txt)).

[REUSE.toml](https://github.com/latentrace/financial-osint/blob/main/REUSE.toml) maps each path to its licence. [NOTICE](https://github.com/latentrace/financial-osint/blob/main/NOTICE) lists third-party material. Apache-2.0 sections 7 and 8 and CC BY 4.0 section 5 provide the work as is, with no warranty and limited liability. Data from the sources retains its own terms and is not included in this repository.

We archive releases on Zenodo (DOI: 10.5281/zenodo.25301514). To cite a release, use GitHub's Cite this repository menu or CITATION.cff.

## Acknowledgements

These people and projects informed the toolkit. They appear in the order of our [Method](https://latentrace.org/operating-model), from intake to handoff.

- [FollowTheMoney](https://followthemoney.tech/), developed by OCCRP and OpenSanctions, is the basis of our investigative ontology and graph exports. Latent Trace is listed among their [FollowTheMoney community projects](https://followthemoney.tech/community/projects/).
- The Open Contracting Partnership's [Open Contracting Data Standard](https://standard.open-contracting.org/) supplies the procurement codes and field names in the toolkit's contract crosswalk. OCCRP's [followthemoney-ocds](https://github.com/alephdata/followthemoney-ocds) showed how they map to FollowTheMoney.
- NVIDIA's [auto-ontology](https://github.com/NVIDIA/auto-ontology) informed how we define relationships in an investigation brief before research begins. It also informed four checks on the toolkit's answers.
- Ulysses Pascal of UCLA's Large Language Lab developed [muck](https://github.com/upascal/muck). Its [hypothesis playbooks](https://docs.google.com/presentation/d/10Zv7EfsNfFC89LDAxtigwZ20YchEDYQV/edit?slide=id.p8#slide=id.p8) provided the starting point for the toolkit's library of hypotheses to test.
- Asset recovery case studies from the [Basel Institute on Governance](https://baselgovernance.org/) and Andrew Dornbierer's *Illicit Enrichment* informed five new patterns and helped us extend five existing ones.
- ProPublica's public [investigation of a crypto venture's payouts](https://www.propublica.org/?p=118417) is the inspiration behind the toolkit's declared-split pattern.
- OpenSanctions' [zavod](https://zavod.opensanctions.org/) turns public sources into FollowTheMoney data. It informed our rules for adding data from public research to the graph.
- C4ADS's public [Lost in Transliteration](https://c4ads.org/tech-bulletin/lost-in-transliteration/) tipsheet explains how to match records across Chinese and Iranian data, where names change in translation and ID numbers do not. We ran its example patterns through the toolkit and improved three methods in how it compares names, numbers and dates.
- Sannuta Raghu at the Reuters Institute for the Study of Journalism developed [News Atom](https://newsatom.xyz/) as a research prototype. The toolkit's claim ledger uses News Atom Lite and adds a field that links each claim to the relevant passage in the original record.
- morluto's [Reverse Engineer Anything](https://github.com/morluto/rea) (REA) informed the toolkit's reverse-engineering skill. Researchers use it to examine apps, portal APIs, captures, databases, and binaries.
- Kleio Kalamaridi, Catherine Sotirakou and Constantinos Mourlas published [Following the Money in Crypto Markets](https://github.com/0xkleio/following-the-money). Their reproducible blockchain-forensics workflow for journalists builds on ICIJ's [Coin Laundry](https://www.icij.org/investigations/coin-laundry/). We used their methods to develop the toolkit's crypto wallet checks.
- Computational journalist [Matt Stiles](https://github.com/stiles) published [flight-tracer](https://github.com/stiles/flight-tracer), [ezesri](https://github.com/stiles/ezesri) and the gate that keeps [laspeedcameras.com](https://laspeedcameras.com/) current. We used these as references for the toolkit's flight-track checks, Esri driver, and publish gate.
- Matt Shumer's [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop) separates building from grading the work. We checked the toolkit's review loops against it.
- Google's [Elephant-Goldfish Model](https://opensource.googleblog.com/2026/10/introducing-elephant-goldfish-model-plugin.html) builds on the same idea, with AI reviewers that see the draft but not the conversation behind it. It informed how our review loops resolve the issues they raise.
- [Data2Story](https://arxiv.org/abs/2606.11176), by Lin, El, Shi, Lu, Torr and Zou, informed the toolkit's checks on figures and identifiers.
- In [Why is AI-generated language so hard to understand?](https://arxiv.org/abs/2610.29162), Clark, Martin and Mahowald examine linguistic features that make prose harder to read. Their work informed the writing skill's rules for dense sentences.
- In [How LLMs Distort Our Written Language](https://arxiv.org/abs/2603.18161), Abdulhai, White, Wan, Qureshi, Leibo, Kleiman-Weiner and Jaques find that models change a writer's meaning even when asked only to fix grammar. Their work informed the writing skill's rules for editing.
- Bilawal Sidhu's [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view), first released as ["open source Palantir"](https://www.youtube.com/watch?v=GRJaKcXZS94), puts live public data on a globe, including aircraft transponders and ship beacons. We used it as a reference for combining data pipelines and visual storytelling.

## Contributing

Open an issue before proposing any change beyond a fix. Submit a pull request with commits signed off under the Developer Certificate of Origin ([CONTRIBUTING.md](https://github.com/latentrace/financial-osint/blob/main/CONTRIBUTING.md)). The Contributor Covenant applies ([CODE_OF_CONDUCT.md](https://github.com/latentrace/financial-osint/blob/main/CODE_OF_CONDUCT.md)). Report vulnerabilities privately as described in [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md). [GOVERNANCE.md](https://github.com/latentrace/financial-osint/blob/main/GOVERNANCE.md) identifies the maintainers and explains how changes reach the private repository from which we export this toolkit.

Contact: info@latentrace.org.
