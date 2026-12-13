# Skills and hooks

The toolkit ships 16 research skills that load automatically in Claude Code, OpenAI Codex, and Google Antigravity plugins or workspaces. Four of those skills also ship in the no-terminal [project bundle](project.md) for ChatGPT and Claude projects, and `lt-catalogue` is available standalone through `skills.sh` as [`find-public-records`](https://github.com/latentrace/follow-the-money).

Four additional repository skills serve work on this tree itself (`lt-deck`, `lt-machine-setup`, `lt-session-wrap`, `lt-terminal-jobs`). They carry `disable-model-invocation: true` so they run only when you invoke them by name.

## Research skills (16)

### Find sources and records

| Skill | What it does | Included in | Example prompt |
|---|---|---|---|
| [lt-catalogue](https://github.com/latentrace/financial-osint/blob/main/skills/lt-catalogue/SKILL.md) | Searches the [reviewed public-records catalogue](sources/Data_Catalogue.md) (200+ sources) to name which custodian holds a record and how to reach it. Holds no records and fetches none. | Plugin, Clone, [Project](project.md), [`skills.sh`](https://www.skills.sh/latentrace/follow-the-money/find-public-records) | "Which free company registries cover Delaware and Luxembourg?" |
| [lt-research-triage](https://github.com/latentrace/financial-osint/blob/main/skills/lt-research-triage/SKILL.md) | Routes web discovery, document retrieval, and flight-tracking lookups, manages free-tier limits, and decides when a batch belongs in a script rather than chat. | Plugin, Clone | "Plan how to fetch these 40 municipal PDFs without burning API credits." |
| [lt-legal-research](https://github.com/latentrace/financial-osint/blob/main/skills/lt-legal-research/SKILL.md) | Looks up caselaw, statutes, regulations, and dockets across CourtListener and Descrybe, checks case treatment, and verifies citations and quotations. | Plugin, Clone | "Verify this citation and check whether the holding still stands." |
| [lt-courtlistener-litigation](https://github.com/latentrace/financial-osint/blob/main/skills/lt-courtlistener-litigation/SKILL.md) | Resolves a target to a CourtListener RECAP docket or opinion and extracts structured parties, counsel, and case records for the graph. | Plugin, Clone | "Resolve this federal docket on CourtListener and list all parties and counsel." |
| [lt-registry-kit](https://github.com/latentrace/financial-osint/blob/main/skills/lt-registry-kit/SKILL.md) | Pulls company filings from official registries that require your signed-in browser (currently the Turkish Trade Registry Gazette and Luxembourg Business Registers), hashing saved PDFs and checking identifiers without printing sensitive numbers. | Plugin, Clone | "Pull the latest filings for this B-number from Luxembourg Business Registers." |

### Scope, ingest, and model the graph

| Skill | What it does | Included in | Example prompt |
|---|---|---|---|
| [lt-investigation-scoping](https://github.com/latentrace/financial-osint/blob/main/skills/lt-investigation-scoping/SKILL.md) | Turns a research question into a falsifiable investigation brief, names the attainable evidence tier, and sets disconfirming checks before any lookup runs. | Plugin, Clone | "Scope a testable hypothesis brief for whether this donor won a contract after giving." |
| [lt-hydration-kickoff](https://github.com/latentrace/financial-osint/blob/main/skills/lt-hydration-kickoff/SKILL.md) | Writes the pre-run kickoff document that gates any new source ingestion or refresh batch before live fetches or canonical writes begin. | Plugin, Clone | "Write a hydration kickoff brief before we pull the next OpenFEC batch." |
| [lt-ftm-schema](https://github.com/latentrace/financial-osint/blob/main/skills/lt-ftm-schema/SKILL.md) | Maps entities, relationships, assets, and identifiers to the FollowTheMoney (FtM) ontology and aligns terms with the toolkit's graph projector. | Plugin, Clone | "How should we model a real estate holding LLC and its mortgage in FollowTheMoney?" |
| [lt-entity-resolution](https://github.com/latentrace/financial-osint/blob/main/skills/lt-entity-resolution/SKILL.md) | Runs the gated deduplication procedure (cluster, risk-tier, verify, pick survivor, fold, rewire, verify) so a name match alone never merges parent and subsidiary entities. | Plugin, Clone | "Check whether these two similarly named holdings entities share a verified LEI or filing." |
| [lt-graph-mutation](https://github.com/latentrace/financial-osint/blob/main/skills/lt-graph-mutation/SKILL.md) | Stages append-only changes to the five canonical graph CSVs (`nodes`, `edges` core, `edges` leaf, `documents`, `deals`) with provenance tags, backups, and diffs for human approval. | Plugin, Clone | "Stage a diff to add these verified board memberships to the graph." |

### Legal, editorial, and technical review

| Skill | What it does | Included in | Example prompt |
|---|---|---|---|
| [lt-editorial-judge](https://github.com/latentrace/financial-osint/blob/main/skills/lt-editorial-judge/SKILL.md) | Runs an adversarial editorial pass over reader-facing drafts to check source-strength labels, the line between leads and findings, numbers, as-of dates, and counter-arguments. | Plugin, Clone | "Run an editorial judge pass on this briefing before we share it." |
| [lt-prepublication-review](https://github.com/latentrace/financial-osint/blob/main/skills/lt-prepublication-review/SKILL.md) | Flags sentences, records, or acquisition routes that carry legal exposure and notes what closes each issue, modeled on the Reporters Committee pre-publication review guide. Checklist only, not legal advice. | Plugin, Clone, [Project](project.md) | "Flag any defamation or privacy exposure in this draft before it goes to our partner." |
| [lt-legal-desk](https://github.com/latentrace/financial-osint/blob/main/skills/lt-legal-desk/SKILL.md) | Triages operational legal documents (contracts, NDAs, compliance checks, vendor agreements, e-signature routing) and routes pre-publication and caselaw checks to their dedicated skills. Operator support only, not legal advice. | Plugin, Clone | "Triage this partner NDA and list clauses counsel should review." |
| [lt-reverse-engineering](https://github.com/latentrace/financial-osint/blob/main/skills/lt-reverse-engineering/SKILL.md) | Inspects apps, registry-portal APIs, HAR captures, SQLite databases, smart-contract bytecode, and binaries using standard-library checks or a user-connected REA server, writing a source-tagged finding ledger without running unapproved targets. | Plugin, Clone | "Inspect this saved HAR capture and list every third-party endpoint the portal calls." |

### Writing and workflow discipline

| Skill | What it does | Included in | Example prompt |
|---|---|---|---|
| [lt-invisible-writing](https://github.com/latentrace/financial-osint/blob/main/skills/lt-invisible-writing/SKILL.md) | Edits prose into plain declarative sentences and strips patterns that mark text as machine-generated (hedges, banned words, em dashes, dense noun stacks). | Plugin, Clone, [Project](project.md) | "Edit this summary to cut hedges, em dashes, and machine phrasing." |
| [lt-task-cards](https://github.com/latentrace/financial-osint/blob/main/skills/lt-task-cards/SKILL.md) | Writes standalone work items with a verb-plus-object title and structured fields (`WHY`, `DONE WHEN`, `NEXT`, `LINKS`, `STATE`) so another person or session can pick up the task cold. | Plugin, Clone, [Project](project.md) | "Rewrite these three backlog items as standalone task cards." |

## Repository and operator skills (4, invoked by name)

These four skills stay out of automatic skill loading because they manage this repository or build presentations. Invoke one by name in a clone or plugin workspace.

| Skill | What it does |
|---|---|
| [lt-terminal-jobs](https://github.com/latentrace/financial-osint/blob/main/skills/lt-terminal-jobs/SKILL.md) | Writes a scoped job brief and paste prompt for a long-running or unattended session without executing the job itself. |
| [lt-session-wrap](https://github.com/latentrace/financial-osint/blob/main/skills/lt-session-wrap/SKILL.md) | Runs the end-of-session close-out ritual (handoff with a loose-ends sweep, task reconciliation, `ops_check`, and scoped commit command). |
| [lt-machine-setup](https://github.com/latentrace/financial-osint/blob/main/skills/lt-machine-setup/SKILL.md) | Walks through machine onboarding, `lt doctor` checks, secrets-vault setup, and keyed driver runs. |
| [lt-deck](https://github.com/latentrace/financial-osint/blob/main/skills/lt-deck/SKILL.md) | Builds presentation decks for newsrooms, editors, funders, or partner walkthroughs using the toolkit's template and editorial rules. |

## Guardrail hooks (Claude Code plugin)

Claude Code runs three local hooks when Python 3.9 or later is available. OpenAI Codex, Google Antigravity, ChatGPT projects, and Claude web projects do not run these hooks. See [the plugin guide](plugin.md) for what each hook refuses and how to disable one with `LT_HOOKS_OFF`, and [the threat model](Threat_Model.md) for limits.

| Hook | Event | What it checks |
|---|---|---|
| `session_notice` | `SessionStart` | Prints the plugin folder path and warns when Python is missing or a guardrail is off. |
| `injection_gate` | `PreToolUse` (`Bash`, `PowerShell`) | Refuses package runners, shell installs, piped downloads, privilege commands, and full-environment network uploads so untrusted text cannot trigger them. |
| `commit_claim` | `Stop` | Sends a reply back once if it claims git commit state without running `git status`, `log`, or `diff` that turn. |

## Installation guides

- [ChatGPT or Claude projects](project.md) (4 skills, no terminal)
- [OpenAI Codex plugin](codex.md) (16 research skills)
- [Anthropic Claude Code plugin](plugin.md) (16 research skills plus 3 guardrail hooks)
- [Google Antigravity plugin or workspace](antigravity.md) (16 research skills)
- [Catalogue server (MCP)](catalogue_server.md) (search the source catalogue from compatible clients)
