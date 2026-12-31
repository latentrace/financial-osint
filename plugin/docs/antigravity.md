# The toolkit in Antigravity

Google Antigravity installs the toolkit as a plugin, once for every project, from a folder that holds a copy of this repository. The plugin carries the skills, the data catalogue and the method documents. It loads no rule, no hook and no server, so the guardrails are off. A clone opened as a workspace is the second route: it registers 16 skills through `.agents/skills.json` and reads `AGENTS.md` as a rule.

**What has run.** On Windows with Antigravity 2.36.0 and its `agy` command-line tool 1.5.23, `agy plugin validate` passed on an export of this repository and `agy plugin install` installed it with every folder under `skills/`. A new session in an empty folder then answered a known question from the installed plugin's catalogue and a second through the entity-resolution skill. Earlier, with the same Antigravity, a local copy of this repository opened as a folder registered 16 skills and answered the same question. **What has not:** running one of the skills that serve work on this repository, removing the plugin, pinning a release, macOS, the terminal sandbox's defaults, and the plugin and the clone routes together. Installing from this repository's address on GitHub waits for the first public release that carries the plugin's manifest.

## Set it up

**As a plugin.** You need Antigravity, its `agy` tool and a copy of this repository, which needs Git. Google's [getting-started page](https://antigravity.google/docs/getting-started) gives the ways to install `agy`. On Windows the CMD installer put `agy.exe` in `%LOCALAPPDATA%\agy\bin` and said that folder was not on the PATH. The run added it to the PATH for that terminal window. Then, from the folder that holds the clone:

```text
git clone https://github.com/latentrace/financial-osint toolkit
agy plugin validate toolkit
agy plugin install toolkit
```

Validation passes with four warnings. `AGENTS.md` and `hooks/hooks.json` are never loaded by a plugin, and the body of `lt-terminal-jobs` is cut at 24,000 bytes. The logo sits in a folder whose name starts with a dot, so a Marketplace bundle would leave it out and the Marketplace build would fail. None of them stops the install, though `agy plugin validate --strict` exits 1 on them. The installed copy goes to `~/.gemini/config/plugins/latentrace`. Pinning a release by its tag was not tried.

**As a clone.** Open the clone's folder in Antigravity, the one that holds `AGENTS.md` and `.agents/`. `.agents/skills.json` names the skills to register, by folder under `skills/`. Four more in `skills/` serve work on this repository itself and stay off the list, as they stay out of Claude Code's plugin. [The plugin's page](plugin.md) names them.

Pick one route. Installing the plugin and opening a clone together was not tried.

## Check it

After the install, `agy plugin list --json` should show an entry, `latentrace`, enabled, at version 0.2.10, with 20 skills.

Start a new session in a folder that holds no copy of the toolkit and ask where to look up a legal entity identifier. The answer should name CORP-03, GLEIF, from the toolkit's data catalogue, and the catalogue file it read should sit under `~/.gemini/config/plugins/latentrace`. In the run it read `docs/sources/Data_Catalogue.md` from that folder. A clone would answer from its own copy, so ask in an empty folder.

To check a second skill, ask what ceiling an undated third-party copy of a company register carries as an identifier tie, through the entity-resolution skill. The run's answer was corroboration (`registry_mirror_undated`), from `lt-entity-resolution` in the installed copy and the anchor taxonomy it points to.

For the clone, the CORP-03 answer does not prove the skills registered. Without `.agents/skills.json`, a session read six files by hand and named CORP-03 too. Open the project's Customizations, where the run showed `AGENTS.md` under Rules and the `lt-*` skills under Skills. In the run, the session itself listed 16 registered skills, none of them the ones named on the plugin's page.

## What arrives, and what does not

The plugin is the whole toolkit folder, installed. Antigravity installs the 20 folders under `skills/`. In the run's empty folder, Customizations counted the 16 research skills at 3,538 tokens, 17.7% of the 20,000 tokens Customizations shows, and did not list the others. Asked the known question, the session read `lt-catalogue/SKILL.md`, `lt-invisible-writing/SKILL.md` and `docs/sources/Data_Catalogue.md`, the last from the installed copy.

The clone is the same folder, opened as a workspace. Antigravity reads `AGENTS.md` as a rule and registers the 16 skills. In that run, Customizations counted 2,362 tokens for the rule and 4,093 for the skills, and the session also read `docs/PROJECT_INSTRUCTIONS.md`.

[The catalogue server's page](catalogue_server.md) has no Antigravity block. The plugin loads no server, and whether a workspace starts one from the clone was not tried.

The injection gate and the commit-claim guard are Claude Code hooks, written for Claude Code's events and tool names. The plugin loads no hook, and validation says so of `hooks/hooks.json`. Whether a workspace loads anything from `hooks/` was not tried. So treat the guardrails as off in Antigravity. Under the plugin, `AGENTS.md` does not load either, so its rules are kept only by you.

Google's documentation says `agy plugin import claude` translates a Claude Code plugin's supported hook events into Antigravity's. It was not tried here. The injection gate's code acts only on Claude Code's shell tool names, and Google's documentation gives Antigravity's shell tool another, so an imported gate would let every command through while it looked installed. Use the install above.

## What leaves your machine

The skills and documents are text, and they send nothing on their own. Whatever a skill reads into a session reaches the session's model along with your prompts. A driver that a skill runs calls its own source. This page says nothing of what Antigravity itself sends, since none of that was read off the installation that ran.

## Remove it

Google's documentation gives `agy plugin uninstall latentrace` as the command to remove the plugin. The run did not use it. For the clone, delete its folder. To keep the clone without the skills, delete `.agents/skills.json` and start a new session. A second copy opened without that file registered no toolkit skill, and `AGENTS.md` still loaded as a rule.
