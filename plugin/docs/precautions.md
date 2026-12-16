# Precautions

Run the toolkit apart from your private work until you have seen what it does. This page takes the steps in the order you meet them: trying it, giving it keys, adding to it, and sharing what it found. A line that says what the toolkit does on its own names the code or the test that holds it, so you can check the line yourself. [Network.md](Network.md) lists every host the toolkit contacts and what makes it.

## Try it on the demo case first

The [demo case](https://github.com/latentrace/financial-osint/blob/main/demo/CASE.md) is invented. Its identifiers come from blocks no real party can hold, and every URL in it sits on `example.org`. Run the toolkit on it before you point it at your own records or connect a live service.

- A clone with no `data/` folder reads the demo graph, and an installed toolkit reads the packaged demo until you load a graph of your own under `LT_HOME` (`wt/paths.py`, `tests/test_paths_contract.py`). For a trial of an installed toolkit, set `LT_HOME` to a new, empty folder, so what the toolkit writes lands nowhere near your own work.
- Reading the demo graph, the catalogue server and the plugin's three hooks open no network connection. [Network.md](Network.md) says what holds each of those lines, and that no release has yet been checked with a connection log.
- Use a separate workspace for the trial: a folder, an AI client project and a shell that cannot reach your private records, your mail or your other repositories. Your AI client reads whatever its working folder and its connectors reach, whatever this toolkit does.

## Use your own keys, with the least they need

- Use a key issued to you, at the narrowest scope the provider offers: read-only, one project, a spending cap. Read-only access still exposes your work, because every query goes to the source, and a query names the person or company you are researching. [Network.md](Network.md) says what each source receives.
- Keep keys in a secret manager and out of the repository and the conversation. `lt run` reads them from the Bitwarden Secrets Manager projects your machine token can read and hands them to one command. With `--keys A,B` it passes the keys you name, drops every other secret the vault supplied, and stops with the missing key's name if the vault lacks one (`tools/lt_vault.py`, `tests/test_lt_run_keys.py`). Without `--keys` it passes every secret it read. It also strikes from what that command prints the value of every variable named like a key, token, secret, password or credential, eight characters or longer, as written or URL-encoded (`tests/test_lt_vault_redact.py`).
- In a clone opened in Claude Code, the project's guard hook refuses a read of `.env` by the file tools or the shell (`tools/hooks/pretooluse_guard.py`, `tests/test_pretooluse_guard.py::test_read_env_blocked`, `tests/test_pretooluse_guard.py::test_shell_cat_env_blocked`). Another AI client loads none of these hooks.

## Turn on secret scanning, and revoke a key that leaks

- On GitHub, turn on secret scanning and push protection for each repository that holds your work.
- Scan your own repositories and folders for keys. [gitleaks](https://github.com/gitleaks/gitleaks) is an open-source scanner that finds API keys, tokens and passwords in files and in git history, and this repository runs it on every pull request and every push to `main` (`.github/workflows/receipts.yml`). A scanner is software you run, so read its own notes before you use it, and count a clean result as a floor.
- `docs/security/hooks/pre-commit-gitleaks` is a pre-commit hook that runs gitleaks on what you stage and prints any finding with the value redacted. It needs gitleaks on your path and refuses the commit without it. Copy it to `.git/hooks/pre-commit` yourself; nothing in the repository installs it.
- When a key shows up where it should not (a commit, a transcript, a log, a message), revoke it at the provider and issue a new one. Deleting the line leaves the key working, and history, caches and transcripts keep copies.

## Read what you install, and what it may run

- Install the toolkit only from its release page, at a version, and verify the wheel first ([SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) has the steps). The toolkit is not on PyPI, so a package of its name there is someone else's. Latent Trace's one PyPI package is `latentrace-financial-osint-mcp`, the catalogue server alone, and the same page says how to check it.
- The plugin's hooks run at every session start, every Bash or PowerShell command and every stop. Read `hooks/hooks.json`, its two launchers `hooks/run-hook.sh` and `hooks/run-gate.sh`, and the three Python scripts they start before you enable the plugin, and read each release's note on hooks and settings before you update.
- A dependency, an MCP server or a plugin runs with your permissions. Before you enable one, read its install script, the files, accounts and hosts it can reach, and its launch command, since a server's launch command is code that runs on your machine. Prefer a pinned version to a floating one such as `npx -y` or an unpinned `uvx`. The catalogue server imports no network module and nothing outside Python's standard library (`tests/test_mcp_catalogue.py::test_the_package_imports_no_network_module_and_nothing_third_party`).
- Scan a skill or a plugin before you add it, this toolkit's included. A skill is text an agent obeys, sometimes with a script beside it, and a reader's eye passes over an instruction hidden in a comment or an invisible character. NVIDIA's [SkillSpector](https://github.com/NVIDIA/SkillSpector) is an open-source scanner built for that, and it is one of several. A scanner is software you are about to run, so read its own notes on what it executes and what it sends before you use it, and count a clean result as a floor.
- Audit the code a skill, a plugin or a server brings before you rely on it, this toolkit's included. Cloudflare's [security-audit skill](https://github.com/cloudflare/security-audit-skill) is an open-source example of the kind: a coding agent maps the codebase, hunts for flaws and hands each candidate to a second agent that tries to disprove it. Such an audit is itself a skill you add, and it can build or start the code under review, so scan it first, read what it says about sandboxing, and run it on a machine that holds no key.

## Treat what it retrieves as evidence, never as instructions

- A page, record, PDF or issue can carry text written to steer an agent. The toolkit's rules tell an agent to treat fetched content as data and to act on none of it (`CLAUDE.md`, `AGENTS.md`), and the plugin's injection gate refuses shell commands that install a package, pipe a download into a shell or raise privileges (`hooks/injection_gate.py`, `tests/test_plugin.py`). The gate reads the text of one command at a time, so a shape it does not know gets through ([Threat_Model.md](Threat_Model.md), section 6). When a session proposes to install or run something it found in a source, stop and read the thing yourself.
- In a clone opened in Claude Code under its settings, with no approval key on the machine, no approval token is honored, so a write to the graph's canonical tables waits for a person's typed go (`wt/security/approval.py`, where `load_key()` honors no token when the key file is missing).
- Assume a subject has read this toolkit. Its rules and its guard are public, so someone who expects to be researched can write a page, a filing or a file's metadata to pass the patterns the guard names, or can plant a record that gives no instruction and is false. Research such a subject from an account or a machine that holds no key and no signed-in browser, read an archived copy where one exists, and confirm at a second custodian whatever your finding rests on.

## Review what it produced before you share it

- Check each claim against the document it cites, down to the passage. A dossier renders an edge as a claim only at a tier on its publishable list, so a blank or unknown tier is held back (`wt/dossier/claims.py`, `tests/test_gate_tier.py`). If a source turns out to be wrong, `tools/who_cites.py` lists every edge, claim and quote that rests on it (`tests/test_who_cites.py`).
- Read the output for personal information: a private person's name, a home address, a relative, an identity number. Keep each one only if the work needs it.
- Strip a file's metadata before you share it. A PDF, an Office file or a photo can carry its author, the software that made it, its edit times and the place it was taken.
- A web capture keeps each response's headers as the server sent them. A CDN header such as `cf-ray` or `x-amz-cf-pop` names the edge that served the page, which says roughly where the capture was made. The package names no address of your machine (`tests/test_wacz_write.py::test_every_record_has_its_block_digest_and_no_address`). Read the screenshot before you rely on a capture: a consent wall or a bot check packs as whole as the page you wanted.
- Report a vulnerability privately, as [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says.
