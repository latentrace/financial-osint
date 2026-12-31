# The toolkit in Codex

OpenAI's Codex reads this toolkit's plugin as it stands: the same repository, the same manifests and the same `lt-*` skills that Claude Code installs. Two commands add it. The catalogue server is a separate block, and the guardrails stay with Claude Code.

**What has run.** On Windows, with the Codex command-line tool 0.160.0 and a local copy of this repository: both commands, the skills' listing, and a session where the catalogue skill answered a known question. **What has not:** macOS, this repository's address on GitHub, which waits for the first public release, the plugin browser in the ChatGPT desktop app, the IDE extension, and Codex's elevated Windows sandbox.

## Set it up

You need the Codex command-line tool, and Git, since adding a GitHub address clones the repository. With Git off the PATH, the same command failed for another GitHub repository. Then run:

```text
codex plugin marketplace add latentrace/financial-osint@v0.2.10
codex plugin add latentrace@latentrace
```

The `@v0.2.10` pins the plugin to that release: Codex 0.160.0 checked out a tag's commit, and not the branch head, in a test on a public repository. Without it you get the default branch as it stands that day. To move to a newer release, read its notes on hooks and settings, then run `codex plugin marketplace remove latentrace` and add the marketplace again at the new tag.

Start a new Codex session. The skills appear as `latentrace:lt-catalogue`, `latentrace:lt-research-triage` and so on, 16 in all. Four more in this repository's `skills/` serve work on this repository itself and stay out of the plugin, as [the plugin's page](plugin.md) lists.

From a clone of this repository, give its folder in place of the address: `codex plugin marketplace add <your clone>`, then the same `codex plugin add`.

## Check it

Ask where to look up a legal entity identifier. The answer should name CORP-03, GLEIF, from the toolkit's data catalogue.

On Windows, Codex reads a skill's files with a shell command. In a fresh Codex setup with no Windows sandbox, a run that could not ask for approval had that read refused, and Codex answered from memory and said so. With Codex's `unelevated` Windows sandbox on, the same question read the skill and the catalogue and named CORP-03. If your answer says the skill could not be read, turn on Codex's Windows sandbox and ask again.

## What arrives, and what does not

The plugin brings a copy of the plugin's folder, `plugin/` in this repository: the skills, the data catalogue and the method documents the skills read. Codex lists each skill with its folder, and a path inside a skill is relative to the plugin's folder, two levels above it. The toolkit's code and `AGENTS.md` stay in the repository, so a step that runs that code needs a clone.

It does not bring the catalogue server. Setting that up is one block in `~/.codex/config.toml`, in [the catalogue server's page](catalogue_server.md).

It does not bring the guardrails. The injection gate and the commit-claim guard are Claude Code hooks, written for Claude Code's events and tool names. With the plugin installed and its hooks not trusted, a command the injection gate refuses in Claude Code ran in Codex. A run after trusting the hooks was not tried. So treat the guardrails as off in Codex: the rules in `AGENTS.md` are kept by the model reading them and by you, and Codex's own sandbox and approval settings decide what a command may do.

## What leaves your machine

The skills and documents are text, and they send nothing on their own. Codex sends your prompts, and whatever a skill reads into the session, to the model your Codex account uses. A driver that a skill runs calls its own source, and the catalogue server's first start downloads packages, as [its page](catalogue_server.md) says.

## Remove it

```text
codex plugin remove latentrace@latentrace
codex plugin marketplace remove latentrace
```
