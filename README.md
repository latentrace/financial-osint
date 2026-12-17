# Latent Trace toolkit

[![FollowTheMoney Project](https://img.shields.io/badge/FollowTheMoney-Project-52675F)](https://followthemoney.tech/community/projects/)
[![DOI: 10.5281/zenodo.25301514](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25301514-52675F)](https://doi.org/10.5281/zenodo.25301514)

[![Latent Trace open-source investigative toolkit. Three questions: Who owns it? Who paid whom? Who decided? A three-layer diagram: on top, a company tower, a government building, a factory and a yacht; in the middle, a brass path linking four numbered points; at the base, the records the path rests on: a company register extract, a campaign finance schedule, a contract and a court filing, each with one brass line.](https://latentrace.org/img/share/toolkit-readme-v1.png)](https://latentrace.org/toolkit/)

**Connect the record.**

The Latent Trace toolkit brings open-source intelligence and AI to public accountability work. It helps journalists, nonprofits, and independent researchers find public records, follow leads, and trace findings back to evidence.

Use the AI assistant you already work with: OpenAI's ChatGPT or Codex, Anthropic's Claude or Claude Code, Google Antigravity (Gemini), or another compatible assistant. Ask questions in plain English. The toolkit is free and open source; no coding experience is required.

New to GitHub? View the [plain-English guide](https://latentrace.org/toolkit/doc). Reading this page installs nothing, and you don't need an account to browse the toolkit.

[Get started](#get-started) · [16 research skills](docs/skills.md) · [200+ public-records sources](docs/sources/Data_Catalogue.md) · [Technical setup](#for-technical-readers)

Latent Trace is an independent nonprofit research and civic-education organization. [Learn more](https://latentrace.org/toolkit/).

Latent Trace builds on [FollowTheMoney](https://followthemoney.tech/), the open data standard developed by OCCRP and OpenSanctions. We combine this standard with AI to help investigators uncover relationships, test hypotheses and trace findings back to original records.

[FollowTheMoney project](https://followthemoney.tech/community/projects/)

## What you can ask

| You ask | The toolkit helps you |
|---|---|
| Which company registers can I search for free, with no sign-up? | Search 200+ reviewed public-records sources to find the right registries, what they cover, and how to access them (`lt-catalogue`). |
| Did a contractor give to an official's campaign before a contract was awarded? | Turn the question into a testable investigation brief, name the records to pull, and plan disconfirming checks (`lt-investigation-scoping`). |
| Are these two similarly named companies the same entity or parent and subsidiary? | Check shared registry IDs and primary filings under a gated deduplication rule so a name match alone never merges two entities (`lt-entity-resolution`). |
| Find federal court dockets, parties, and counsel involving this company. | Search CourtListener and Descrybe for dockets, opinions, and citations, and extract structured litigation records (`lt-legal-research`, `lt-courtlistener-litigation`). |
| Check this draft for legal risk before I send it. | Flag sentences, records, or acquisition routes that carry legal exposure and note what closes each issue. This is not legal advice (`lt-prepublication-review`). |
| Cut AI phrasing and check whether this draft overstates its evidence. | Run an adversarial editorial pass on source strength and numbers, and rewrite prose in plain declarative sentences (`lt-editorial-judge`, `lt-invisible-writing`). |

The toolkit points to records and helps you work with them. The data catalogue is not a collection of the records themselves. The system leverages guardrails, instructions, and source-linked claims as foundational units, and while that is the core philosophy, AI can still make mistakes. Latent Trace shares [methods](https://latentrace.org/operating-model) openly and makes no claim about the accuracy of any component's output outside of the open audits published [here](https://latentrace.org/ledger) and [here](https://latentrace.org/ledger-pass-01). Check the underlying sources before relying on any finding.

### What the 16 skills cover

| Workflow | Skills |
|---|---|
| **Find sources and records** | `lt-catalogue`, `lt-research-triage`, `lt-legal-research`, `lt-courtlistener-litigation`, `lt-registry-kit` |
| **Scope, ingest, and model** | `lt-investigation-scoping`, `lt-hydration-kickoff`, `lt-ftm-schema`, `lt-entity-resolution`, `lt-graph-mutation` |
| **Legal, editorial, and technical review** | `lt-editorial-judge`, `lt-prepublication-review`, `lt-legal-desk`, `lt-reverse-engineering` |
| **Writing and task hygiene** | `lt-invisible-writing`, `lt-task-cards` |

See [the skills and hooks guide](docs/skills.md) for descriptions, availability by assistant, example prompts, and the 4 repository skills invoked by name.

<a id="walk-me-through-it"></a>

## Get started

### 1. Choose your assistant

Choose the route that fits how you already work. The toolkit is free; some AI services and data sources charge separately.

**Just getting started?** A ChatGPT or Claude project is the simplest way to try four of the skills without installing software. For broader investigative workflows, use Codex, Claude Code, Antigravity or another coding assistant. These tools can work with files and run programs; you can still give them instructions in plain English.

| If you use | Setup | What you get |
|---|---|---|
| **ChatGPT or Claude** | [Add the toolkit to a project](docs/project.md) | Four skills: finding public records, reviewing drafts for legal risk, writing research task cards and editing prose. No software installation or terminal. |
| **OpenAI Codex** | [Install the plugin](docs/codex.md) | 16 research skills, the source catalogue and method documents. |
| **Anthropic Claude Code** | [Install the plugin](docs/plugin.md) or use the desktop steps below | 16 research skills, the catalogue and method documents, plus local guardrail hooks when Python is available. |
| **Google Antigravity (Gemini)** | [Install the plugin or open a workspace](docs/antigravity.md) | Research skills, the catalogue and method documents. A workspace also loads the project rules. |
| **VS Code, Cursor, Claude Desktop or another compatible MCP client** | [Connect the catalogue server](docs/catalogue_server.md) | Search the source catalogue directly from your assistant. |
| **Just the source catalogue (`skills.sh`)** | `npx skills add latentrace/follow-the-money` ([repo](https://github.com/latentrace/follow-the-money), [skills.sh](https://www.skills.sh/latentrace/follow-the-money/find-public-records)) | One standalone skill (`find-public-records`) bundling the reviewed public-records catalogue. Holds no records, fetches nothing, and runs no toolkit hooks or drivers. |
| **Another AI coding assistant** | [Open a local copy of the toolkit](#clone-the-repository) | Access the toolkit's files, skills and methods through [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md). Automatic skill loading depends on the assistant. |

The toolkit's own command-blocking and commit-claim guardrails are specific to Claude Code. Do not assume they are active in other assistants. The platform guides explain what has been tested, what is supported and what must be installed separately.

Installation commands and downloads that name a release require that version to be available on the [releases page](https://github.com/latentrace/financial-osint/releases). If it is not available, use a local repository copy where the setup guide supports that route.

### 2. Ask your first question

Start a new session in your chosen assistant or a new chat in your toolkit project. If your coding assistant asks for a working folder, choose an empty folder unless you are using the toolkit itself as a workspace. Ask:

```text
Where can I look up a legal entity identifier?
```

A legal entity identifier (LEI) is a globally recognized identifier for an organization. The answer should cite **CORP-03**, the Global Legal Entity Identifier Foundation (GLEIF), from the toolkit's source catalogue.

If it doesn't, ask again, starting with `Use lt-catalogue.` If you connected the catalogue server instead, ask your assistant to search it. Allow the assistant to read the relevant toolkit files if prompted. If the answer still doesn't cite CORP-03, check your installation or project uploads.

### 3. Practice on a fictional investigation

The [demo case](https://github.com/latentrace/financial-osint/blob/main/demo/CASE.md) follows a harbor, a contract and a vote. All people, organizations and events in the case are invented. In a coding assistant with access to the toolkit's files, ask:

```text
Open demo/CASE.md in the Latent Trace toolkit. Walk me through the case as a beginner, one question at a time.
```

You can also read the [worked hypothesis brief](docs/worked_hypothesis_brief.md) to see how a research question becomes a testable investigation.

### 4. Start your own investigation

Describe what you want to find out. Leave out confidential information and anything that could identify a protected source. See [What leaves your computer](#what-leaves-your-computer) before working with sensitive material.

### Other ways to get started

**No installation or account:** Browse the [public-records catalogue](docs/sources/Data_Catalogue.md) directly. If your assistant can open web pages, you can also ask it:

```text
Read https://github.com/latentrace/financial-osint and explain how it could help me with my research. Then ask what I'm trying to find out.
```

Reading the README gives the assistant an overview; it does not install the toolkit or load its skills. The catalogue is too long for many ordinary chats. Use a project, plugin or catalogue server to work with it.

<details>
<summary><strong>Claude Code: desktop installation without a terminal</strong></summary>

Allow about 20 minutes. You need a Windows or Mac computer and a Claude plan that includes Code ([current pricing](https://claude.com/pricing)).

1. Install the [Claude desktop app](https://claude.com/download), sign in and select **Code** in the left sidebar.
2. Optional: try [Claude Code for Everyone](https://ccforeveryone.com/), a free, game-like course by Carl Vellotti. The first part takes about three hours; stop whenever you like. Complete it before adding the toolkit, because the course installs a small program that the toolkit's guardrail would otherwise block. On a work computer, check with your administrator first.
3. Download the [v0.2.8 plugin ZIP](https://github.com/latentrace/financial-osint/releases/download/v0.2.8/latentrace-0.2.8-plugin.zip) when the release is available. Leave it compressed. If your Mac extracts it automatically, right-click the resulting folder, choose **Compress**, and use the ZIP it creates.
4. In Claude, select **Customize → Plugins → Add → Upload plugin** and choose the ZIP. If the upload option is missing on a work account, check with your administrator. This installation does not update itself; remove it from the plugin's menu when needed.
5. Open a new **Code** session and ask the first question above. If Code asks you to upgrade, check whether your plan includes it. If the guardrails are off, the skills still work; the [plugin guide](docs/plugin.md) explains how to enable them.

</details>

Need help? Email [info@latentrace.org](mailto:info@latentrace.org) with the assistant you use, what you asked and what happened. Omit confidential information.

## What leaves your computer

The toolkit sends nothing to Latent Trace. That said, what you type and send in any AI chat program goes to the company that runs it. And websites where you run a search can see what you looked for.

The following describes the toolkit’s own components and the external services they use. What is sent, to which company, depends on your setup.

- **Plugins and skills.** The skills and documents send nothing on their own. Your AI client sends your questions, and what a skill reads, to its model, which this toolkit does not control. Claude Code runs three local hooks, a session notice, the injection gate and the commit-claim guard, which need Python and open no connection. Those hooks do not run in the other documented assistants.
- **ChatGPT and Claude projects.** The files you upload and your prompts go to the company that runs the project. Projects run no toolkit programs or guardrails.
- **A driver**, the toolkit's program for one source, sends what you ask, such as a name, to that source, with your key if it needs one.
- **The catalogue server** opens no network connection, needs no key and keeps no log of what you ask.
- **The web capture**, in a clone, opens the page you name in your own Chrome, in a fresh profile with no cookies, and keeps what the browser was served as a WACZ file on your machine. The page's servers see your network address, as on any visit. The tool's own connections stay on your machine.
- **Installers.** uv, a Python installer, downloads the toolkit, its dependencies and, if the machine lacks it, Python. git, pip, your installer and your browser reach their own sources. On macOS and Linux, `orient.py` asks your git remote for its default branch and fetches it when your copy differs.

## For technical readers

The repository contains the investigative method, schema, source catalogue, hypothesis pattern library, agent skills, guardrails and Python package behind Latent Trace's knowledge graph. Choose an installation route based on what you need. Commands are written for Windows and macOS unless noted; Linux is untested, and individual guides document platform-specific testing limits.

### Plugins

The research skills and method documents are available across Claude Code, Codex and Antigravity. The catalogue server and Python CLI are separate components. Only Claude Code runs the toolkit's documented guardrail hooks.

**OpenAI Codex** — [installation guide](docs/codex.md)

```sh
codex plugin marketplace add latentrace/financial-osint@v0.2.8
codex plugin add latentrace@latentrace
```

**Anthropic Claude Code** — [installation guide](docs/plugin.md)

Run these inside Claude Code:

```text
/plugin marketplace add latentrace/financial-osint@v0.2.8
/plugin install latentrace@latentrace
```

**Google Antigravity** — [installation guide](docs/antigravity.md)

With Git and Google's `agy` command-line tool installed:

```sh
git clone https://github.com/latentrace/financial-osint toolkit
agy plugin validate toolkit
agy plugin install toolkit
```

The Codex and Claude Code commands require the named release. Antigravity's commands clone the default branch; consult its guide for versioning, validation warnings and workspace setup.

### Command-line tools (CLI)

Install uv with `winget install astral-sh.uv` on Windows or `brew install uv` on macOS. Once the named release is available, install the CLI:

```sh
uv tool install --python 3.13 https://github.com/latentrace/financial-osint/releases/download/v0.2.8/latentrace_toolkit-0.2.8-py3-none-any.whl
lt doctor --profile solo
```

Run `lt source list` to see the available source drivers. `lt run` passes your key to a driver and runs committed files only, so keyed runs require a repository clone.

### Catalogue server (MCP)

For Codex, Claude Code, Claude Desktop, VS Code, Cursor and other clients that can start a local Model Context Protocol server. Install uv as above, add the configuration for your client from the [catalogue server guide](docs/catalogue_server.md), and restart the client. This server searches the catalogue; it does not fetch the underlying records.

### Clone the repository

For developers and AI coding assistants that can work directly with a local repository. This route needs Git and Python 3.13. Open the folder in your assistant and have it read [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md). Antigravity also registers 16 skills from a workspace clone.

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

One person working alone, with no approval key, is a supported way to run this. `--profile solo` skips the vault and write-approval checks, says why, and exits 0 when nothing else fails. With no key file, a Claude Code session under this repository's settings holds every canonical write for a person's typed go.

Other AI coding assistants do not run these hooks. Where the assistant reads [AGENTS.md](https://github.com/latentrace/financial-osint/blob/main/AGENTS.md), its compliance depends on the model and the operator; Antigravity’s plugin does not load that file automatically. Use your assistant’s own approval and sandbox settings and retain human control over writes.

### Guardrail hooks (Claude Code)

| Hook | Event | What it checks |
|---|---|---|
| `session_notice` | `SessionStart` | Prints the plugin path and warns if Python is missing or hooks are off. |
| `injection_gate` | `PreToolUse` (`Bash`, `PowerShell`) | Refuses shell installs, piped fetches, privilege commands, and full-environment uploads. |
| `commit_claim` | `Stop` | Sends a reply back once if it claims commit state without `git status`, `log`, or `diff`. |

See [the plugin guide](docs/plugin.md) for exact rules and `LT_HOOKS_OFF`.

## Security

Before its first public release, the toolkit was reviewed on 2026-11-07, again from 2026-11-13 to 2026-11-16, and on 2026-12-04: what runs on your machine and the chain that builds and delivers it. [docs/Security_Review.md](docs/Security_Review.md) gives the scope, the method and the checks run on a release candidate.

To check what you install, verify the wheel with `gh attestation verify <wheel> --repo latentrace/financial-osint`; a copy of either wheel or either release ZIP downloaded from anywhere else, Zenodo included, is checked the same way, and one that fails is not Latent Trace's. For Claude Code and Codex, pin the plugin to a published release tag, such as `latentrace/financial-osint@v0.2.8`, so you get that release rather than the current default branch, for as long as that tag is not moved. For Antigravity, see its installation guide for versioning limitations. [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) has the full steps.

What to watch for ([docs/precautions.md](docs/precautions.md) has each step in full, and [docs/Network.md](docs/Network.md) every host the toolkit contacts):

- Install from this repository's release page, at a version. The toolkit is not on PyPI, so a package of its name there is not this toolkit. Latent Trace's one PyPI package is `latentrace-financial-osint-mcp`, the catalogue server alone.
- Read each release's note on hooks and settings before you update. A release that changes what runs at session start, on each command or at each stop lists those files.
- Keep keys out of the repository and the conversation. Keep them in a secrets vault (Bitwarden Secrets Manager is one example), cap each provider key's spend, and rotate a key when a tool you use reports a breach.
- When a session proposes to install or run something it found in a page, a record, an issue or a pull request, stop. That is the attack the injection gate exists for, and the gate reads the text of one command at a time, so a shape it does not know gets through.
- Sources see your queries. A subject who watches access to their own records, or a service that logs lookups, can learn who is looking.
- Watch this repository's security advisories, and report a vulnerability privately, as SECURITY.md says.

## Licences

Copyright 2026 Latent Trace. The toolkit is free, open source and built on open records. Some sources charge or need a key; the catalogue says which. Apache-2.0 sections 7 and 8 and CC BY 4.0 section 5 give the work as is, with no warranty and limited liability. Documents, the catalogue and the pattern library are licensed under Creative Commons Attribution 4.0 International ([LICENSE-docs](https://github.com/latentrace/financial-osint/blob/main/LICENSE-docs)). Everything else, code and skills included, is licensed under the Apache License, Version 2.0 ([LICENSE](https://github.com/latentrace/financial-osint/blob/main/LICENSE)). [REUSE.toml](https://github.com/latentrace/financial-osint/blob/main/REUSE.toml) maps each path, and [NOTICE](https://github.com/latentrace/financial-osint/blob/main/NOTICE) lists third-party material. The icon is the mark, all rights reserved, under neither licence ([its terms](https://github.com/latentrace/financial-osint/blob/main/LICENSES/LicenseRef-LatentTrace-Mark.txt)). Data a source hands over keeps its own terms and is not in this repository. Releases are archived on Zenodo (DOI: 10.5281/zenodo.25301514); use GitHub's Cite this repository menu or CITATION.cff to cite a release.

## Acknowledgements

The toolkit learned from the people and projects below, ordered along our [Method](https://latentrace.org/operating-model) from intake to handoff.

- [FollowTheMoney](https://followthemoney.tech/), developed by OCCRP and OpenSanctions, is the basis of our investigative ontology and graph exports. Latent Trace is listed among the [projects using FollowTheMoney](https://followthemoney.tech/community/projects/).
- The Open Contracting Partnership's [Open Contracting Data Standard](https://standard.open-contracting.org/) supplies the procurement codes and field names in the toolkit's contract crosswalk. OCCRP's [followthemoney-ocds](https://github.com/alephdata/followthemoney-ocds) showed how they map to FollowTheMoney.
- NVIDIA's [auto-ontology](https://github.com/NVIDIA/auto-ontology) shaped how a scoping brief names each kind of link before research starts, and four checks the toolkit runs on its own answers.
- [muck](https://github.com/upascal/muck), by Ulysses Pascal of the Large Language Lab at UCLA. Its [hypothesis playbooks](https://docs.google.com/presentation/d/10Zv7EfsNfFC89LDAxtigwZ20YchEDYQV/edit?slide=id.p8#slide=id.p8) seeded the pattern library, the toolkit's bank of hypotheses to test.
- [Basel Institute on Governance](https://baselgovernance.org/) asset-recovery case studies and Andrew Dornbierer's *Illicit Enrichment* gave the pattern library five shapes and widened five.
- OpenSanctions' [zavod](https://zavod.opensanctions.org/) turns public sources into FollowTheMoney data. It informed how the toolkit decides which data from public research goes into the graph.
- [News Atom](https://newsatom.xyz/), a research prototype by Sannuta Raghu at the Reuters Institute for the Study of Journalism. The claim ledger uses its News Atom Lite format, plus a field tying each claim to the passage of the record behind it.
- morluto's [Reverse Engineer Anything](https://github.com/morluto/rea) (REA) shaped the toolkit's reverse-engineering skill for data reconnaissance across apps, portal APIs, captures, databases and binaries.
- Kleio Kalamaridi, Catherine Sotirakou and Constantinos Mourlas published [Following the Money in Crypto Markets](https://github.com/0xkleio/following-the-money), a reproducible blockchain-forensics workflow for journalists that builds on ICIJ's [Coin Laundry](https://www.icij.org/investigations/coin-laundry/). The toolkit's crypto wallet checks were informed by their methodology.
- Computational journalist [Matt Stiles](https://github.com/stiles) has published several helpful geospatial and auto-update-gate tools, among them [flight-tracer](https://github.com/stiles/flight-tracer), [ezesri](https://github.com/stiles/ezesri) and the gate that keeps [laspeedcameras.com](https://laspeedcameras.com/) current. The toolkit's flight-track checks, Esri driver and publish gate were built after them.
- Matt Shumer's [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop) never lets the builder grade its own work, and the toolkit's review loops were checked against it.
- [Data2Story](https://arxiv.org/abs/2606.11176), by Lin, El, Shi, Lu, Torr and Zou. The toolkit's figure and identifier checks were built after it.
- [Why is AI-generated language so hard to understand?](https://arxiv.org/abs/2610.29162), by Clark, Martin and Mahowald, shaped the writing skill's dense-sentence rules.
- Bilawal Sidhu's [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view), first released as ["open source Palantir"](https://www.youtube.com/watch?v=GRJaKcXZS94), puts live public data, such as aircraft transponders and ship beacons, on one globe. Reference for combining data pipelines and visual storytelling layers.

## Contributing

Open an issue for anything beyond a fix, then a pull request signed off under the Developer Certificate of Origin ([CONTRIBUTING.md](https://github.com/latentrace/financial-osint/blob/main/CONTRIBUTING.md)). The Contributor Covenant applies ([CODE_OF_CONDUCT.md](https://github.com/latentrace/financial-osint/blob/main/CODE_OF_CONDUCT.md)). Report a vulnerability as [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says. [GOVERNANCE.md](https://github.com/latentrace/financial-osint/blob/main/GOVERNANCE.md) names the maintainers and how a change reaches the private repository this tree is exported from.

Contact: info@latentrace.org.


