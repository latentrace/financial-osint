# Security

## Reporting a vulnerability

Report privately, in either of two ways:

- On GitHub, from this repository's Security tab: **Report a vulnerability** ([the form](https://github.com/latentrace/financial-osint/security/advisories/new)), which works once private vulnerability reporting is on. The report stays between you and the maintainers until an advisory is published.
- By email to info@latentrace.org, with the word SECURITY in the subject.

Say what you found, where it is, how to reproduce it and what you think it allows. Do not open a public issue for a vulnerability.

You will get an acknowledgement within seven days and a first assessment within fourteen. We ask for ninety days from your report before details are published, extended by agreement when a fix needs longer. If the flaw is already being exploited, or its details are already public, we publish a fix and an advisory as soon as we can, before the ninety days are up, and we tell you first. We will credit you in the release notes and the advisory unless you ask us not to.

There is no bounty programme.

## What is in scope

- The code, the guardrails (the hooks, the deny rules, the scanners), the workflows and the release process in this repository.
- The toolkit's pages at <https://latentrace.org/toolkit/>, including any command or link on them that differs from this repository's.
- Any way a document or a skill here could lead an agent or a person to act on fetched content as if it were an instruction.

The guardrails are published on purpose. Their strength must not rest on their secrecy, and a report that shows it does is what this file is for.

## What is out of scope

The private newsroom systems this toolkit is exported from are not reachable through this repository. The public record sources the catalogue names are run by their custodians, so report a problem with one of them to that custodian. For the rest of latentrace.org, write to the same address.

## What the maintainers commit to

- Every release is built by this repository's release workflow from a `v*` tag, three times, and published only when the three builds match. The publish step runs in a `release` environment that waits for a maintainer's approval, and the upload of the catalogue server's package to PyPI runs after it in a `pypi` environment that waits for another.
- Each release carries the toolkit's wheel, the catalogue server's wheel, the project ZIP, the plugin ZIP, a `SHA256SUMS` file and a provenance attestation that ties both wheels and both ZIPs to the workflow and the commit that built them.
- Latent Trace publishes one package to PyPI, `latentrace-financial-osint-mcp`, the catalogue server alone. The workflow takes that file from the release, checks it against `SHA256SUMS` and uploads it through PyPI's Trusted Publishing, so no upload token is stored anywhere. The toolkit itself is not on PyPI.
- Every action in every workflow is pinned to a full commit, and continuous integration installs from lock files checked by hash.
- A pull request from outside the maintainers is read as text and is never run on a maintainer's own machine or under `lt run`, the command that hands keys to a process. Its code runs only in this repository's continuous integration, whose workflows name no secret, or in a disposable environment that holds no credential and no access to the maintainers' accounts. Dependabot's pull requests run the same way.
- A release lists in its notes every changed file under `hooks/`, `tools/hooks/`, `.claude-plugin/` and `.claude/`, which decide what runs at each session start, each shell command and each stop.
- A security review at each minor release, after any wave of attacks on software suppliers, and no later than six months after the last, published in [docs/Security_Review.md](https://github.com/latentrace/financial-osint/blob/main/docs/Security_Review.md).

## How to verify a release

You need the GitHub CLI (`gh`), signed in with `gh auth login`. In an empty folder:

```
gh release download v0.2.10 --repo latentrace/financial-osint
sha256sum -c SHA256SUMS
gh attestation verify latentrace_toolkit-0.2.10-py3-none-any.whl --repo latentrace/financial-osint
gh release verify v0.2.10 --repo latentrace/financial-osint
```

On macOS, `shasum -a 256 -c SHA256SUMS` takes the place of `sha256sum`. On Windows, `sha256sum` comes with Git Bash. Each checksum line should report its file as OK, and the last two should report the wheel and the release as verified. The catalogue server's wheel, the project ZIP and the plugin ZIP carry the same attestation. A copy of any of the four downloaded from anywhere else, Zenodo included, is checked the same way, with `gh attestation verify <file> --repo latentrace/financial-osint`, and a file that fails is not Latent Trace's. Then install the file you checked:

```
uv tool install --python 3.13 ./latentrace_toolkit-0.2.10-py3-none-any.whl
```

To check the catalogue server's package on PyPI, compare the SHA-256 that PyPI lists for `latentrace_financial_osint_mcp-0.2.10-py3-none-any.whl` with that file's line in the release's `SHA256SUMS`. They are the same file. A package of any other name on PyPI is not Latent Trace's.

The plugin is pinned when you add it at a tag, and the pin holds only while the repository's tag ruleset keeps tags from moving. `/plugin marketplace add latentrace/financial-osint@v0.2.10` in Claude Code, or `codex plugin marketplace add latentrace/financial-osint@v0.2.10` in Codex, checks out that release, and Claude Code's update keeps it there. To move to a new release, read its note on hooks and settings, remove the marketplace, and add it again at the new tag.

## Supported versions

The most recent release and the main branch.
