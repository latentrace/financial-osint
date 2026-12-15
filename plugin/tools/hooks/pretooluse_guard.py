#!/usr/bin/env python3
"""Latent Trace PreToolUse guard. Deterministic backstop UNDER the prose gates.

Reads the tool-call JSON on stdin. Exit 2 = block the tool call (reason to stderr);
exit 0 = no objection (normal permission flow still applies). FAIL-OPEN: any error
(bad input, internal bug) exits 0, so a guard defect never blocks legitimate work.
Authored from the Claude Code hooks docs, NOT from any external report.

Invoked via the portable launcher tools/hooks/pretooluse_guard.sh, wired into
.claude/settings.json by tools/security/apply_pretooluse_hook.py. Claude Code runs
hook commands via git-bash on Windows (CLAUDE_CODE_GIT_BASH_PATH), cwd = project root.

What it blocks (the shell-string vectors a path-based deny rule cannot see):
  - secret-file access via the Read/Edit/Write tools, or a read verb TARGETING a
    secret path in a shell command (cat/sed/xxd/... <...>.env|.pem|.key|id_rsa|credentials)
  - pipe-to-shell / Invoke-Expression
  - destructive/broad git (force-push, reset --hard, add -A/., clean -f)
  - deletes targeting data/ or archive/backups/
  - [enforce] an AI-attribution trailer in a `git commit` command string (the no-trailer
    hard rule)
  - [enforce] bare `python`/`pip` as a command word (the interpreter hard rule is `py -3.13`
    for everything)
  - [enforce] the gh/hub CLI, except one `gh pr create --repo latentrace/financial-osint` (or latentrace/financial-osint,
    the same repository since the 2026-12-04 rename; GH_REPOS) from a claude/* head
    into main or one `gh pr edit <n>` of title/body (_safe_gh), or the
    same two acts as one `gh api` REST call, with every other `gh api` call refused in
    every mode (_safe_gh_api, _names_gh_api), reads of this
    repository's pull requests, issues, CI runs and `gh api` GET endpoints (_safe_gh_read), and the acts that carry a pull request to its merge: comment,
    reply, resolve a thread, ready or draft, close or reopen, rerun CI (_safe_gh_act)
  - [enforce] a patch or a restore that writes the root of trust without naming it after a write
    verb: `git apply`, `git am`, `patch`, `git checkout <ref> -- <path>`, `git restore`. The guard
    reads each patch itself; one whose only root-of-trust change adds permissions.deny entries
    passes (_f39_refusal)
The shell-secret match requires the read verb and the secret path in the SAME command
segment (no |, ;, & or newline between them), so it does NOT fire on a command that
merely mentions a secret path incidentally (e.g. an echo elsewhere in the script). It
never blocks the gated Python apply scripts (they run via Bash `py -3.13 -m wt...`),
so the gated pipeline keeps working. Logic lives in decide() for unit testing
(tests/test_pretooluse_guard.py)."""
import sys
import os
import json
import posixpath
import re
import shlex
import shutil

SECRET = re.compile(r"(^|[\s\\/])\.env($|[\s.\\/])|id_rsa|\.pem\b|\.key\b|credentials", re.I)

_VERB = r"(cat|type|sed|xxd|less|more|head|tail|Get-Content|gc)"
_SECRET_TARGET = r"(\.env\b|\.env\.|id_rsa|\.pem\b|\.key\b|credentials|/\.ssh/)"
# read verb + secret path within the SAME command segment (no separator/newline between)
SHELL_SECRET_RE = re.compile(r"\b" + _VERB + r"\b[^|;&\n]{0,200}?" + _SECRET_TARGET, re.I)
PIPE_SHELL_RE = re.compile(
    r"\|\s*(bash|sh|powershell|iex)\b|\bInvoke-Expression\b"
    # A shell named by its path or behind env or sudo, the other shells (zsh, dash, ksh, fish,
    # PowerShell 7), and an interpreter that reads its program
    # from the pipe, which is an interpreter with nothing after it but an optional dash. `| python3
    # tools/x.py` and `| py -3.13 -c "..."` read data from the pipe, not a program, and still pass.
    r"|\|\s*(?:sudo\s+(?:-\S+\s+)*)?(?:(?:\S*/)?env\s+(?:-\S+\s+)*)?(?:\S*/)?(?:ba|z|da|k|c|tc|fi)?sh(?:\.exe)?\b(?![.\-])"
    r"|\|\s*(?:\S*[\\/])?pwsh\b"
    r"|\|\s*(?:\S*[\\/])?(?:python[0-9.]*|py(?:\s+-[0-9.]+)?|node|perl|ruby|php)(?:\.exe)?(?:\s+-)?\s*(?=$|[;&|)\n])",
    re.I)
# A `|` in a quoted search pattern (an alternation) is data to the tool that reads it. A `|`
# inside quotes is no pipe for THIS shell, but it is one for any shell the string is handed to
# (`bash -c '... | sh'`, `ssh host '... | sh'`, `eval "..."`, `watch`, `su -c`), so quoted text is
# not exempt in general. The exemption is the narrow case: every match lies wholly inside one quoted
# word of a command whose command word is a search tool that only reads its input (grep, egrep,
# fgrep, or rg without --pre, which runs a program). Bash only. Fail closed: a heredoc, a command
# substitution or backtick anywhere, an unbalanced quote, a leading VAR=val, sudo or env, or a
# match outside quotes keeps the block.
_PIPE_SHELL_DATA_CMDS = {"grep", "egrep", "fgrep", "rg"}


def _pipe_shell_quoted_data(cmd):
    """True iff every PIPE_SHELL_RE match in cmd is text inside one quoted word of a grep, egrep,
    fgrep or rg command, which reads that text as a pattern and never runs it."""
    if not cmd or "<<" in cmd or "`" in cmd or "$(" in cmd:
        return False
    quote, esc, qstart, regions, seg_starts = None, False, 0, [], [0]
    for i, ch in enumerate(cmd):
        if esc:
            esc = False
        elif quote == "'":
            if ch == "'":
                regions.append((qstart, i))
                quote = None
        elif ch == "\\":
            esc = True
        elif quote == '"':
            if ch == '"':
                regions.append((qstart, i))
                quote = None
        elif ch in "'\"":
            quote, qstart = ch, i + 1
        elif ch in "|;&\n()":
            seg_starts.append(i + 1)
    if quote or esc:
        return False
    matches = list(PIPE_SHELL_RE.finditer(cmd))
    if not matches:
        return False
    for m in matches:
        if not m.group(0).startswith("|"):
            return False                            # Invoke-Expression: never exempt
        region = next((r for r in regions if r[0] <= m.start() and m.end() <= r[1]), None)
        if region is None:
            return False                            # the pipe is a real one
        seg_start = max(s for s in seg_starts if s <= region[0])
        seg_end = min([s - 1 for s in seg_starts if s > region[1]] + [len(cmd)])
        words = cmd[seg_start:region[0]].split()
        tool = words[0].rsplit("/", 1)[-1].lower() if words else ""
        if tool not in _PIPE_SHELL_DATA_CMDS:
            return False
        if tool == "rg" and "--pre" in cmd[seg_start:seg_end]:
            return False
    return True
# Tier D, executable or actionable content. Never run, at any
# tier, under any instruction. The guard cannot know a command's provenance, so it refuses
# the shapes that fetch-and-execute in one step or take privilege, and refuses a package
# install unless it comes from a requirements file already in the repo. Unconditional, not
# behind the enforce flag: "never" was the instruction.
TIER_D_RUNNER_RE = re.compile(r"(?:^|[;&|\n]\s*)\s*(?:npx|uvx)\s+\S|\bpipx\s+run\b", re.I)
TIER_D_PRIV_RE = re.compile(r"(?:^|[;&|\n]\s*)\s*sudo\s+\S|\bchmod\s+\+x\b", re.I)
TIER_D_INSTALL_RE = re.compile(
    r"\b(?:pip3?|npm|pnpm|yarn|gem|cargo|brew|apt|apt-get|yum|dnf|apk|choco|winget)\b"
    r"[^;&|\n]{0,20}\b(?:install|add)\b", re.I)
# More installer shapes. Runners that fetch a package and run it in one step; installs through the
# managers and the forms the first install pattern did not name (npm's `i`, pipx, uv, bun, poetry, conda,
# go, dotnet, the PowerShell Gallery); and code built from text: Invoke-Expression's alias `iex` as a
# command word, a script block made from a string, PowerShell's -EncodedCommand in any prefix it accepts,
# `sh -c "$(...)"`, and a shell or `source` reading a process substitution.
# A command word may sit behind `env`, its options, or VAR=value assignments; each of these anchors allows
# that prefix, at the start, after a separator, or at the start of a command substitution.
_LEAD = r"(?:^|[;&|\n(`]\s*|\$\(\s*)(?:(?:\S*/)?env\s+(?:-\S+\s+)*)?(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*"
TIER_D_PRIV2_RE = re.compile(
    _LEAD + r"(?:sudo|doas|pkexec)\s+\S"
    r"|" + _LEAD + r"su(?:\s+\S+)*?\s+-c\b"
    r"|\brunas\s+/user:|-Verb\s+RunAs\b"
    r"|\bchmod\s+(?:-\S+\s+)*(?:[ugoa]*[+=][rwxXst]*[xX]|[0-7]?(?:[1357][0-7]{2}|[0-7][1357][0-7]|[0-7]{2}[1357]))\b", re.I)
# `claude mcp add` joins the runners (it writes a server whose launch command later runs
# outside this hook) and `cargo binstall` the installs.
# One token of the gap between `claude` and a write verb: a bare character that is no separator and opens no
# quote, or a whole quoted string (double quotes with a backslash or backtick escape, bash $'...' with a
# backslash escape, plain single quotes). Each quoted form may span lines.
_CLAUDE_GAP = (r"(?:[^;&|\n\"'$]|\$(?!')|\"(?:[^\"\\`]|[\\`][\s\S])*\"|\$'(?:[^'\\]|\\[\s\S])*'"
               r"|'[^']*')")
TIER_D_RUNNER2_RE = re.compile(
    _LEAD + r"(?:npx|uvx)\s+\S"
    # A `claude` call that writes an MCP server or installs a plugin, whatever stands between the binary and
    # the verb: add, add-json, add-from-claude-desktop, a flag before mcp, a path-qualified binary and both
    # plugin installs. The verb must stand outside every quoted string. The gap between
    # the binary and the verb is bare characters or whole quoted strings, so `claude -p "how does mcp add
    # work"` passes, and a quoted value with spaces, a newline or an escaped quote before a real
    # `mcp add` is still refused.
    r"|" + _LEAD + r"(?:\S*[/\\])?claude(?:\.exe)?\b" + _CLAUDE_GAP + r"*?\s"
    r"(?:mcp\s+add(?:-json|-from-claude-desktop)?|plugins?\s+(?:install|marketplace\s+add))\b"
    r"|\b(?:npm\s+exec|pnpm\s+dlx|yarn\s+dlx|bunx|bun\s+x|uv\s+tool\s+run)\s+\S"
    r"|\buv\s+run\b[^;&|\n]*\s--with\b"
    r"|\bgo\s+run\s+\S+@\S"
    r"|\bdeno\s+(?:run|install|x)\b[^;&|\n]*\bhttps?://", re.I)
TIER_D_INSTALL2_RE = re.compile(
    r"\bnpm\s+(?:-\S+\s+)*(?:i|in|ins|inst|insta|instal|isnt|isnta|isntal|isntall)\b(?![.\-])"
    r"|\bpipx\s+install\b|\buv\s+(?:-\S+\s+)*(?:add|tool\s+install)\b|\bbun\s+(?:add|install|i)\b"
    r"|\b(?:poetry|pdm)\s+add\b|\bpipenv\s+install\b|\b(?:conda|mamba|micromamba)\s+install\b"
    r"|\bpnpm\s+(?:-\S+\s+)*(?:i|in)\b(?![.\-])|\bsetup\.py\s+(?:install|develop)\b"
    r"|\bcargo\s+binstall\b|\bgo\s+(?:install|get)\b|\bdotnet\s+tool\s+install\b|\bdotnet\s+add\s+(?:\S+\s+)*?package\b"
    r"|\b(?:Install-Module|Install-Package|Install-Script|Install-PSResource)\b", re.I)
TIER_D_EVAL_RE = re.compile(
    r"(?<![\w.$/\\-])iex(?![\w.\-])"
    r"|\[scriptblock\]::create\s*\("
    r"|\b(?:powershell|pwsh)(?:\.exe)?\b[^;&|\n]*\s-(?:ec|e(?:n(?:c(?:o(?:d(?:e(?:d(?:c(?:o(?:m(?:m(?:a(?:n(?:d)?)?)?)?)?)?)?)?)?)?)?)?)?)(?=\s|$)"
    r"|\b(?:ba|z|da|k)?sh\s+(?:-\S+\s+)*-c\s+[\"']?\$\("
    r"|\beval\s+[\"']?(?:\$\(|`)"
    r"|\b(?:(?:ba|z|da|k)?sh|source)\s+(?:-\S+\s+)*<\("
    r"|(?:^|[;&|\n]\s*)\.\s+<\(", re.I)
# The carve-out, per install: the whole install is pip's, its one source is
# a requirements file named by a relative path inside the repository (no scheme, no drive, no leading
# slash, no `..`), and it names no package beside it. Each install is judged on
# its own, and `-r` with a web address is no file in the repository.
_PIP_QUIET = r"(?:-q|-qq|--quiet|--user|-U|--upgrade|--no-deps|--require-hashes|--no-input|--no-cache-dir|--disable-pip-version-check)"
TIER_D_REQFILE_RE = re.compile(
    r"^\s*(?:(?:py(?:\.exe)?\s+-[0-9.]+|python[0-9.]*(?:\.exe)?)\s+-m\s+)?pip3?(?:\.exe)?\s+install\s+"
    r"(?:" + _PIP_QUIET + r"\s+)*(?:-r|--requirement)\s+(?![A-Za-z][A-Za-z0-9+.-]*:)(?![\\/~])(?![^\s]*\.\.)"
    r"[^\s]*requirements[^\s/\\]*\.txt(?:\s+" + _PIP_QUIET + r")*\s*$", re.I)


def _tier_d(cmd):
    """The Tier D refusal, with one carve-out: an install from a repo requirements file."""
    if TIER_D_RUNNER_RE.search(cmd) or TIER_D_PRIV_RE.search(cmd):
        return True
    if TIER_D_RUNNER2_RE.search(cmd) or TIER_D_PRIV2_RE.search(cmd) or TIER_D_EVAL_RE.search(cmd):
        return True
    if _names_claude_write(cmd):
        return True
    for seg in re.split(r"[;&|\n]", cmd):
        if (TIER_D_INSTALL_RE.search(seg) or TIER_D_INSTALL2_RE.search(seg)) and not TIER_D_REQFILE_RE.match(seg):
            return True
    return False


# TIER_D_RUNNER2_RE reads the raw text, and the shell removes quotes and backslashes before claude reads its
# words. This reads each command as shell words, as _names_gh_api does for gh: a
# command whose first word (after VAR=value, env, timeout and their kind) names claude, then mcp and a word add or
# add-*, or plugin(s) and install or i, or marketplace and add. A shell's -c (or -Command, or cmd's /c) string is read
# the same way, and bash's $'...' is decoded first, so a quoted prompt that only mentions a write stays one word and
# passes. Text that names such a call and cannot be lexed refuses.
_CLAUDE_BINS = {"claude", "claude.exe", "claude.cmd", "claude.ps1"}
_SHELL_BINS = {"bash", "sh", "zsh", "dash", "ksh", "pwsh", "pwsh.exe", "powershell", "powershell.exe", "cmd",
               "cmd.exe"}
_CMD_WRAPPERS = {"env", "command", "builtin", "exec", "nohup", "time", "nice", "timeout", "stdbuf", "xargs", "sudo",
                 "doas", "then", "do", "else", "elif", "if", "while", "until", "!", "{"}
_CMD_PREFIX_RE = re.compile(r"^(?:-.*|\d+[smhd]?|[a-z_][a-z0-9_]*=.*)$", re.S)
_CLAUDE_WRITE_TEXT_RE = re.compile(r"\bclaude\b.*\b(?:mcp\b.*\badd|plugins?\b.*\b(?:install|i|add))\b", re.S)
_ANSI_C_RE = re.compile(r"\$'((?:[^'\\]|\\[\s\S])*)'")


def _ansi_c_word(m):
    """bash's $'...' as the single-quoted word bash makes of it; an escape Python cannot decode raises ValueError."""
    return shlex.quote(m.group(1).encode("latin-1", "backslashreplace").decode("unicode_escape"))


def _claude_write_words(words):
    """True when words, one command read as shell words, run claude to write an MCP server or install a plugin."""
    i = 0
    while i < len(words) and (words[i] in _CMD_WRAPPERS or _CMD_PREFIX_RE.match(words[i])):
        i += 1
    if i == len(words):
        return False
    head, rest = words[i].replace("\\", "/").rsplit("/", 1)[-1], words[i + 1:]
    if head in _SHELL_BINS:
        return any(rest[j - 1] in ("-c", "-command", "/c") and _names_claude_write(rest[j])
                   for j in range(1, len(rest)))
    if head not in _CLAUDE_BINS:
        return False
    if "mcp" in rest and any(w == "add" or w.startswith("add-") for w in rest[rest.index("mcp") + 1:]):
        return True
    for verb in ("plugin", "plugins"):
        if verb in rest:
            after = rest[rest.index(verb) + 1:]
            if "install" in after or "i" in after:
                return True
            if "marketplace" in after and "add" in after[after.index("marketplace") + 1:]:
                return True
    return False


def _names_claude_write(cmd):
    """True when cmd, read as shell words, runs claude to write an MCP server or install a plugin."""
    s = re.sub(r"\\\r?\n", "", cmd or "").replace("`", "")
    bare = re.sub(r"[\"'\\]", "", s).lower()
    if "claude" not in bare:
        return False
    try:
        s = _ANSI_C_RE.sub(_ansi_c_word, s)
        lex = shlex.shlex(s.replace("\r", "").replace("\n", " ; "), posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        words = [w.lower() for w in lex]
    except ValueError:
        return bool(_CLAUDE_WRITE_TEXT_RE.search(bare))
    seg = []
    for w in words + [";"]:
        if w and set(w) <= set("();<>|&"):
            if seg and _claude_write_words(seg):
                return True
            seg = []
        else:
            seg.append(w)
    return False


# The environment sent to the network. The environment is where a session's keys live, so a command that dumps the whole of it into a
# program that sends over the network is refused, unconditionally, like Tier D. Three shapes, each read inside
# one command segment (no `;`, `&` or newline between the dump and the send):
#   a pipeline whose earlier stage dumps the environment and whose later stage sends (`env | base64 | curl ...`),
#   or a dump redirected to /dev/tcp or /dev/udp;
#   a sender given the dump by substitution (`curl -d "$(env)" ...`, `curl -d @<(printenv) ...`,
#   `iwr -Body (gci env: | Out-String) ...`);
#   a sender in a segment that names the process's environment file or .NET's GetEnvironmentVariables().
# A dump is the WHOLE environment: `env` with no command after it, `printenv` with no name, bare `set`,
# `export -p`, `declare -p` or `-x`, `compgen -e` or `-v`, PowerShell's Env: drive listed whole. One named
# variable (`printenv HOME`, `$USER`, `gci env:PATH`) is ordinary work and passes, and so does `env VAR=x curl`,
# which runs curl.
_ENV_DUMP = (
    r"(?:\S*/)?env(?:\.exe)?(?:\s+(?:-u\s+\S+|-\S+))*"
    r"|(?:\S*/)?printenv(?:\.exe)?(?:\s+-\S+)*"
    r"|set"
    r"|(?:export|declare|typeset)\s+-[A-Za-z]*[px][A-Za-z]*"
    r"|compgen\s+-[A-Za-z]*[ev][A-Za-z]*"
    r"|(?:Get-ChildItem|gci|dir|ls|Get-Item|gi)\s+(?:-(?:Lit(?:eral)?)?Path\s+)?env:[\\/]?\*?(?:\s+-\S+)*"
    r"|cmd(?:\.exe)?\s+/c\s+set"
)
ENV_DUMP_STAGE_RE = re.compile(r"^[\s({\\]*(?:" + _ENV_DUMP + r")[\s)}]*$", re.I)
ENV_DUMP_SUBST_RE = re.compile(r"(?:\$\(|`|[<>]\(|@?\()\s*(?:" + _ENV_DUMP + r")\s*(?=[|)`]|$)", re.I)
ENV_FILE_RE = re.compile(
    r"/proc/(?:self|thread-self|[0-9]+|\$\$|\$\{?[A-Za-z_]\w*\}?)/environ\b"
    r"|\[(?:System\.)?Environment\]::GetEnvironmentVariables\s*\(", re.I)
NET_SEND_RE = re.compile(
    r"(?:^|[\s|;&({`\\/])(?:curl|wget|nc|ncat|netcat|socat|telnet|ssh|scp|sftp|ftp|rsync|http|https|xh|iwr|irm"
    r"|Invoke-WebRequest|Invoke-RestMethod|Start-BitsTransfer|sendmail|mailx?)(?:\.exe)?(?=\s|$)"
    r"|\bopenssl\s+s_client\b|/dev/(?:tcp|udp)/|\bNet\.(?:WebClient|Http|Sockets)\b", re.I)
_DEV_NET_RE = re.compile(r"/dev/(?:tcp|udp)/", re.I)
_REDIRECT_RE = re.compile(r"\s*[0-9]*(?:>>?|<)&?\s*[^\s|)]+")


def _env_upload(cmd):
    """True when one command segment sends the whole environment to the network."""
    for seg in re.split(r"\|\||&&|[;&\n]", cmd):
        if not NET_SEND_RE.search(seg):
            continue
        if ENV_FILE_RE.search(seg) or ENV_DUMP_SUBST_RE.search(seg):
            return True
        stages = seg.split("|")
        for i, stage in enumerate(stages):
            bare = _REDIRECT_RE.sub("", stage.replace('"', "").replace("'", ""))
            if not ENV_DUMP_STAGE_RE.match(bare):
                continue
            if _DEV_NET_RE.search(stage) or any(NET_SEND_RE.search(later) for later in stages[i + 1:]):
                return True
    return False

DESTRUCTIVE_GIT_RE = re.compile(
    r"git\s+push\s+[^|;&\n]*(--force|-f)\b|git\s+reset\s+--hard|"
    r"git\s+add\s+(-A|--all|\.)(\s|$)|git\s+clean\s+-\w*f", re.I)
DELETE_PROTECTED_RE = re.compile(
    r"\b(rm|del|Remove-Item)\b[^|;&\n]{0,80}(data[\\/]|archive[\\/]backups)", re.I)

# --- the canon-write approval model Part B command-string blocks (active only when WT_ADR018_ENFORCE=1; see
# decide(enforce=...)). The harness-layer deny rules
# (wt.security.staged_config) are the other half. ---
# git push is Tier-C (commit is the agent's hard ceiling; push is never autonomous)
PUSH_RE = re.compile(r"\bgit\s+push\b", re.I)
# The ONE permitted agent push shape -- the session's own claude/*
# branch to origin. Full-segment anchored: no colon refspec, no extra flags/refs survive.
SAFE_PUSH_RE = re.compile(
    r"^\s*git\s+push\s+(?:(?:-u|--set-upstream)\s+)?origin\s+claude/[A-Za-z0-9._-]+\s*$",
    re.I)


def _unsafe_push(cmd):
    """True iff any statement in cmd is a `git push` that is NOT the one safe shape.
    Segment-split like the other checks, so a chained `cd x; git push ...` is judged on
    its own segment."""
    for seg in re.split(r"[;&|\n]", _strip_heredoc_bodies(cmd)):
        if PUSH_RE.search(seg) and not SAFE_PUSH_RE.match(seg.strip()):
            return True
    return False


# gh / hub CLI = authenticated GitHub API write path (pr merge, api -X, release) -> Tier-C
GH_RE = re.compile(r"\b(?:gh|hub)\s", re.I)
# The ONE permitted gh shape family -- a single
# `gh pr create` from the session's own claude/* branch into main, or a single `gh pr edit <n>`
# that changes only the title or body, on this repository. A pull request is a proposal; merge,
# close, review, api, auth, secret, repo, release, workflow and every other subcommand stay
# Tier-C, and hub stays blocked. Same construction as SAFE_PUSH_RE: the guard parses and decides.
GH_REPO = "latentrace/financial-osint"
# Both owner names reach this one repository and pass alike.
GH_REPOS = (GH_REPO, "latentrace/financial-osint")
GH_REPO_RX = "(?:%s)" % "|".join(re.escape(r) for r in GH_REPOS)
GH_API_REPO = r"^/?repos/" + GH_REPO_RX
GH_HEAD_RE = re.compile(r"^claude/[A-Za-z0-9._-]+$")
# any expansion the shell would perform before gh sees the text: command substitution ($(...),
# backticks) and variable expansion ($VAR, ${VAR}, $env:VAR), which could carry an environment
# value into a PR body. Text with a dollar amount goes in the body file, which no shell expands.
GH_SUBST_RE = re.compile(r"`|\$[A-Za-z0-9_{(]")
_GH_FLAGS = {"--title": "title", "-t": "title", "--body": "body", "-b": "body",
             "--body-file": "file", "-F": "file", "--repo": "repo", "-R": "repo",
             "--base": "base", "-B": "base", "--head": "head", "-H": "head",
             "--draft": "draft", "-d": "draft"}
_GH_EDIT_KINDS = {"title", "body", "file", "repo"}
_GH_BODY_MAX = 262144


# The shell rewrites some text before gh sees it and shlex does
# not, so one word the guard checked can reach gh as several, or a value as a flag.
# Bash: brace expansion turns `--title {T,--repo=other/x}` into `--title T --repo=other/x` (a second
# --repo, which gh takes); a glob or a leading `~` becomes file names; `$'...'` decodes escapes the
# guard read as plain text; `$@`, `$$`, `$?`, `$[...]` and their kind expand, inside double quotes
# too; a word that starts with `#` drops the rest of the line.
# PowerShell: an unquoted comma list becomes separate arguments and `@name` splats; after `--%` gh
# gets the rest of the line raw, quotes and all, with `%VAR%` expanded; the curly quotes are quote
# characters (U+2018 to U+201E), so `'x<U+2019> --repo other/y <U+2018>b'` is three arguments to
# PowerShell and one to shlex; and
# Windows PowerShell 5.1 builds gh's command line without escaping, so a `"` or a backslash in a
# quoted argument, or an empty argument (which it drops), shifts what gh reads as a flag.
# Any of these refuses; Bash's are literal inside single quotes. Checked in _gh_tokens, so it holds
# for the write carve-outs as well as for the reads.
GH_PS_ARGV_RE = re.compile(r"--%|''|\"\"|[\u2018-\u201e]")


def _shell_expands(s, ps=False):
    """True when the shell would rewrite part of s before the command sees it (see above)."""
    if re.search(r"\$['\"]", s) or (ps and GH_PS_ARGV_RE.search(s)):
        return True
    quote, esc, prev, quoted, slash = None, False, " ", False, False
    for i, ch in enumerate(s):
        if esc:
            esc = False
        elif ch == "\\" and quote != "'" and not ps:
            esc = True
        elif ch == "$" and quote != "'" and s[i + 1:i + 2].strip():
            return True
        elif quote:
            if ch == quote:
                quote = None
            elif ps and ch in "\"\\":
                return True
        elif ch in "'\"":
            if slash:
                return True
            quote, quoted = ch, True
        elif ch in " \t":
            quoted = slash = False
        elif ch in "{}*?[" or (ch == "~" and prev in " \t=:") or (ch == "#" and prev in " \t"):
            return True
        elif ps and (ch == "," or (ch == "@" and prev in " \t")):
            return True
        elif ps and ch == "\\":
            if quoted:
                return True
            slash = True
        prev = ch
    return False


def _gh_tokens(cmd, posix=True):
    """The tokens of cmd when it is ONE simple command, else None: a line break, command
    substitution, a shell operator, a redirection or a shell expansion (_shell_expands) anywhere
    refuses. PowerShell is lexed non-POSIX so a backslash path survives; surrounding quotes are
    then stripped."""
    s = (cmd or "").strip()
    if not s or "\n" in s or "\r" in s or GH_SUBST_RE.search(s) or _shell_expands(s, not posix):
        return None
    try:
        lex = shlex.shlex(s, posix=posix, punctuation_chars=True)
        lex.whitespace_split = True
        # no comment handling: shlex would drop everything after a '#' that bash reads as part
        # of a word (`x#; gh pr merge 1` runs the merge), so '#' stays an ordinary character
        lex.commenters = ""
        toks = list(lex)
    except ValueError:
        return None
    if any(t and set(t) <= set("();<>|&") for t in toks):
        return None
    if not posix:
        toks = [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"" else t for t in toks]
    return toks


# credential shapes that must never reach a public PR, plus (in _gh_leaks) the literal values of
# secret-named environment variables and of the project .env, which the guard reads for the
# comparison only and never echoes
GH_SECRET_SHAPE_RE = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY|xox[abpr]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9_-]{20,}")
_SECRET_NAME_RE = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PAT|CREDENTIALS?)$", re.I)


def _project_root():
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def _secret_values():
    vals = {v for k, v in os.environ.items() if _SECRET_NAME_RE.search(k) and len(v) >= 8}
    try:
        with open(os.path.join(_project_root(), ".env"), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                k, eq, v = line.strip().partition("=")
                v = v.strip().strip("'\"")
                if eq and not k.startswith("#") and _SECRET_NAME_RE.search(k.strip()) \
                        and len(v) >= 8:
                    vals.add(v)
    except OSError:
        pass
    return vals


def _gh_leaks(text):
    """True when text carries an AI-attribution line, a credential shape, or the literal value
    of a secret-named environment variable or of a project .env entry."""
    if TRAILER_RE.search(text) or GH_SECRET_SHAPE_RE.search(text):
        return True
    return any(v in text for v in _secret_values())


def _gh_body_file_ok(path):
    """gh posts a body file verbatim, so it must be a bounded, readable file inside the project
    root, not a secret or root-of-trust path, and free of attribution lines and secrets."""
    if not path or path == "-" or SECRET.search(path) or PROTECTED_PATH_RE.search(path):
        return False
    try:
        root = _project_root()
        full = os.path.realpath(os.path.join(root, path))
        if os.path.commonpath([root, full]) != root or not os.path.isfile(full):
            return False
        if os.path.getsize(full) > _GH_BODY_MAX:
            return False
        with open(full, encoding="utf-8", errors="replace") as fh:
            return not _gh_leaks(fh.read())
    except (OSError, ValueError):
        return False


# Where GitHub's GraphQL is closed to a session, `gh pr create` and `gh pr edit` answer 403. The same two acts, and no others, are permitted in the REST
# form the platform serves: open a pull request from a claude/* head into main, and edit the title
# or body of one. Everything else `gh api` can do stays Tier-C: any other method, endpoint, field,
# header, hostname, input file or flag refuses, and that refusal holds with enforcement off
# (_names_gh_api in decide, read on shell words), because the permission list does not deny
# `gh api` outright.
# Auto-merge is left out on purpose: the guard cannot see who opened a pull request or what its
# diff touches, so turning auto-merge on stays with a person.
GH_API_PULLS = tuple("repos/%s/pulls" % r for r in GH_REPOS)
GH_API_PULL_RE = re.compile(r"^repos/" + GH_REPO_RX + r"/pulls/[1-9][0-9]{0,6}$")
GH_API_CALL_RE = re.compile(r"\bgh(?:\.exe)?\s+api\b", re.I)


def _names_gh_api(cmd):
    """True when cmd runs, or may run, `gh api`. The text pattern alone can be split by a quote,
    a backslash, a backtick or a line continuation that the shell removes, so the command is
    joined across continuations and read as shell words: any word whose file name is gh or
    gh.exe, with a later word api, counts. A command that names the CLI and cannot be lexed
    counts too (fail closed)."""
    s = re.sub(r"\\\r?\n", "", cmd or "").replace("`", "")
    if GH_API_CALL_RE.search(s):
        return True
    bare = re.sub(r"[\"'\\]", "", s).lower()     # the text as the shell reads it, roughly
    if not re.search(r"\bgh\b", bare):
        return False
    try:
        lex = shlex.shlex(s, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        words = [w.replace("\\", "/").rsplit("/", 1)[-1].lower() for w in lex]
    except ValueError:
        return bool(re.search(r"\bapi\b", bare))
    for i, w in enumerate(words):
        if w in ("gh", "gh.exe") and "api" in words[i + 1:]:
            return True
    return False


# --jq takes field paths only. jq's builtins env, input and debug are bare words, so a bare word is refused.
GH_API_JQ_RE = re.compile(r"^\.[a-z_]+(?:, ?\.[a-z_]+)*$")
_GH_API_FLAGS = {"-X": "method", "--method": "method", "-f": "raw", "--raw-field": "raw",
                 "-F": "typed", "--field": "typed", "--jq": "jq", "-q": "jq"}


def _safe_gh_api(toks):
    """True iff toks is exactly one permitted `gh api` call: POST repos/latentrace/financial-osint/pulls (open)
    or PATCH repos/latentrace/financial-osint/pulls/<n> (title and body only). A typed field (-F) reads
    a file or converts a value, so it is accepted only as body=@<file> and draft=true|false;
    every other field must be a raw one (-f), which gh sends as the literal text."""
    method, endpoint, jq, raw, body_file, draft = None, None, None, {}, None, None
    rest, i = toks[2:], 0
    while i < len(rest):
        tok = rest[i]
        name, eq, inline = tok.partition("=")
        kind = _GH_API_FLAGS.get(name) if tok.startswith("-") else None
        if kind is None:
            if tok.startswith("-") or endpoint is not None:
                return False            # an unknown flag, or a second positional
            endpoint, i = tok, i + 1
            continue
        if eq and name.startswith("--"):
            value, i = inline, i + 1
        elif not eq and i + 1 < len(rest):
            value, i = rest[i + 1], i + 2
        else:
            return False
        if kind == "method":
            if method is not None:
                return False
            method = value
        elif kind == "jq":
            if jq is not None or not GH_API_JQ_RE.match(value):
                return False
            jq = value
        else:
            key, feq, fval = value.partition("=")
            if not feq:
                return False
            if kind == "typed":
                if key == "body" and fval.startswith("@") and body_file is None \
                        and "body" not in raw:
                    body_file = fval[1:]
                elif key == "draft" and fval in ("true", "false") and draft is None:
                    draft = fval
                else:
                    return False
            else:
                if key in raw or (key == "body" and body_file is not None):
                    return False
                raw[key] = fval
    has_body = "body" in raw or body_file is not None
    if method == "POST" and endpoint in GH_API_PULLS:
        if set(raw) - {"title", "head", "base", "body"} or not raw.get("title") or not has_body:
            return False
        if raw.get("base") != "main" or not GH_HEAD_RE.match(raw.get("head", "")):
            return False
    elif method == "PATCH" and GH_API_PULL_RE.match(endpoint or ""):
        if set(raw) - {"title", "body"} or draft is not None:
            return False
        if not (raw.get("title") or has_body):
            return False
    else:
        return False
    return body_file is None or _gh_body_file_ok(body_file)


# A session may READ this repository's GitHub state. A read changes nothing on GitHub, so it is not Tier-C.
# Permitted, in Bash optionally piped into head, tail, grep, jq, wc, cut, tr or sort:
# `gh pr view|list|checks|diff|status`, `gh issue view|list|status` and `gh run list|view|watch`
# on this repository, and `gh api` GET of an endpoint under repos/latentrace/financial-osint. Everything that
# writes stays as it was: the two carve-outs above and nothing else, with `gh api` refused in every
# mode outside them and these reads. Where GitHub's GraphQL is closed the platform answers 403 to the
# GraphQL-backed porcelain (`gh pr view|list|checks|status`, `gh issue ...`); `gh run`,
# `gh pr diff` and `gh api` GET work there.
GH_READ_PORCELAIN = {"pr": {"view", "list", "checks", "diff", "status"},
                     "issue": {"view", "list", "status"},
                     "run": {"list", "view", "watch"}}
# each filter may read only its stdin (`sort --compress-program=sh` runs a
# program, `head <file>` and `grep -r` read local files): its short flags with no value, its short
# flags that take one value, and how many positionals it takes (grep's pattern, tr's two sets, jq's
# program). Long options, `--`, and any other flag or positional refuse.
_GH_FILTER_SPEC = {"head": ("q", "nc", 0), "tail": ("q", "nc", 0), "wc": ("lcwm", "", 0),
                   "grep": ("nivcEFwxohqs", "emABC", 1), "cut": ("", "dfcb", 0),
                   "tr": ("dsc", "", 2), "sort": ("nruhVfbs", "kt", 0),
                   "jq": ("rcesjSnaCM", "", 1)}
GH_API_READ_RE = re.compile(
    GH_API_REPO + r"(?:/[A-Za-z0-9._-]+)*/?(?:\?[A-Za-z0-9._~=&%,+:-]*)?$")
# configuration a read has no business with: refused although a GET changes nothing (the
# permission list denies the same words)
GH_API_READ_REFUSED = {"hooks", "keys", "secrets", "variables", "collaborators", "invitations"}
# jq and gh's templates run on the response locally; `env`, `$ENV`, jq's input builtins and its
# module loading and its search-path builtins would put the environment, a local file or a local
# path into the output, so a filter that names any of them refuses, in any letter case
GH_READ_FILTER_BAD_RE = re.compile(
    r"\b(?:env|inputs?|input_filename|import|include|modulemeta|get_search_list|get_\w+_origin)\b|\$",
    re.I)
_GH_READ_API_FLAGS = {"-X": "method", "--method": "method", "-f": "raw", "--raw-field": "raw",
                      "-F": "typed", "--field": "typed", "-q": "jq", "--jq": "jq",
                      "-t": "jq", "--template": "jq", "--cache": "cache", "--paginate": None,
                      "--slurp": None, "-i": None, "--include": None, "--silent": None}
GH_READ_URL_RE = re.compile(r"^https[:]/{2}github\.com/" + GH_REPO_RX + r"(?:/|$)", re.I)


def _gh_read_filter_ok(text):
    return len(text) <= 500 and not GH_READ_FILTER_BAD_RE.search(text)


def _unquoted_pipes(s):
    """How many `|` the shell reads as a pipe: outside quotes and not escaped."""
    n, quote, esc = 0, None, False
    for ch in s:
        if esc:
            esc = False
        elif ch == "\\" and quote != "'":
            esc = True
        elif quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "|":
            n += 1
    return n


def _gh_read_segments(cmd, posix=True):
    """The commands of a pipeline as token lists: like _gh_tokens, but `|` between simple
    commands is allowed (Bash only) and a ` 2>&1` before a pipe or the end is dropped. Any other
    operator or redirection, a line break, an expansion, or a `|` that the lexer and the shell
    would count differently (a quoted one) refuses."""
    s = re.sub(r"\s2>&1(?=\s*(?:\||$))", "", (cmd or "").strip())
    if not posix:
        toks = _gh_tokens(s, posix=False)
        return [toks] if toks else None
    if not s or "\n" in s or "\r" in s or GH_SUBST_RE.search(s) or _shell_expands(s):
        return None
    try:
        lex = shlex.shlex(s, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        toks = list(lex)
    except ValueError:
        return None
    segs = [[]]
    for t in toks:
        if t == "|":
            segs.append([])
        elif t and set(t) <= set("();<>|&"):
            return None
        else:
            segs[-1].append(t)
    if not all(segs) or len(segs) - 1 != _unquoted_pipes(s):
        return None
    return segs


def _safe_gh_api_read(toks):
    """True iff toks is one `gh api` GET of this repository: no method or -X GET, one endpoint
    under repos/latentrace/financial-osint outside GH_API_READ_REFUSED, query fields only with an explicit GET
    (gh sends fields with no method as a POST), no typed field that reads a file, and no header,
    input file, hostname, verbose or other flag."""
    method, endpoint, fields, rest, i = None, None, False, toks[2:], 0
    while i < len(rest):
        tok = rest[i]
        name, eq, inline = tok.partition("=")
        if not tok.startswith("-"):
            if endpoint is not None:
                return False            # a second positional
            endpoint, i = tok, i + 1
            continue
        if name not in _GH_READ_API_FLAGS:
            return False
        kind = _GH_READ_API_FLAGS[name]
        if kind is None:
            if eq:
                return False
            i += 1
            continue
        if eq and name.startswith("--"):
            value, i = inline, i + 1
        elif not eq and i + 1 < len(rest):
            value, i = rest[i + 1], i + 2
        else:
            return False
        if kind == "method":
            if method is not None or value.upper() != "GET":
                return False
            method = "GET"
        elif kind == "jq":
            if not _gh_read_filter_ok(value):
                return False
        elif kind in ("raw", "typed"):
            key, feq, fval = value.partition("=")
            if not feq or (kind == "typed" and fval.startswith("@")):
                return False
            fields = True
    if (fields and method != "GET") or not endpoint or not GH_API_READ_RE.match(endpoint):
        return False
    segs = endpoint.split("?", 1)[0].strip("/").split("/")
    return not any(s in (".", "..") or s.lower() in GH_API_READ_REFUSED for s in segs)


def _safe_gh_porcelain_read(toks):
    """True iff toks is one read-only subcommand of GH_READ_PORCELAIN on this repository: a
    --repo, if given, is latentrace/financial-osint, a URL points into it, and a --jq or --template filter passes
    _gh_read_filter_ok. Other flags are the subcommand's own; none of these subcommands writes."""
    if len(toks) < 3 or toks[2] not in GH_READ_PORCELAIN.get(toks[1], ()):
        return False
    rest, i = toks[3:], 0
    while i < len(rest):
        tok = rest[i]
        name, eq, inline = tok.partition("=")
        if name in ("-R", "--repo", "-q", "--jq", "-t", "--template"):
            if eq and name.startswith("--"):
                value, i = inline, i + 1
            elif not eq and i + 1 < len(rest):
                value, i = rest[i + 1], i + 2
            else:
                return False
            if name in ("-R", "--repo"):
                if value.lower() not in GH_REPOS:
                    return False
            elif not _gh_read_filter_ok(value):
                return False
            continue
        if tok.startswith("-R") or ("://" in tok and not GH_READ_URL_RE.match(tok)) \
                or tok.lower().startswith("git@"):
            return False                # -R<repo> attached, or a URL elsewhere
        i += 1
    return True


def _safe_gh_read_filter(seg):
    """True iff seg is one filter of _GH_FILTER_SPEC that reads only its stdin: short flags from its
    own sets (a value attached, as in -n5 or -d,, or in the next word), a count such as -80 for head
    and tail, and no more positionals than it takes; grep with -e takes none. jq's program must pass
    _gh_read_filter_ok, and no word may name gh or hub."""
    spec = _GH_FILTER_SPEC.get(seg[0])
    if spec is None:
        return False
    plain, valued, most = spec
    if any(t.replace("\\", "/").rsplit("/", 1)[-1].lower() in ("gh", "gh.exe", "hub") for t in seg):
        return False
    pos, rest, i, pattern_flag = [], seg[1:], 0, False
    while i < len(rest):
        tok = rest[i]
        if tok.startswith("--") or tok == "-":
            return False
        if not tok.startswith("-"):
            pos.append(tok)
            i += 1
            continue
        if seg[0] in ("head", "tail") and tok[1:].isdigit():
            i += 1
            continue
        letters, j = tok[1:], 0
        while j < len(letters):
            c = letters[j]
            if c in valued:
                pattern_flag = pattern_flag or c == "e"
                if j + 1 == len(letters):       # the value is the next word
                    if i + 1 >= len(rest):
                        return False
                    i += 1
                break                           # else the value is attached
            if c not in plain:
                return False
            j += 1
        i += 1
    if seg[0] == "grep" and pattern_flag:
        most = 0
    if len(pos) > most:
        return False
    return seg[0] != "jq" or all(_gh_read_filter_ok(t) for t in pos)


def _safe_gh_read(cmd, tool="Bash"):
    """True iff cmd is one read of this repository's GitHub state (a GH_READ_PORCELAIN
    subcommand or a `gh api` GET), alone or, in Bash, piped into GH_READ_FILTERS, with no
    secret in the command text."""
    segs = _gh_read_segments(cmd, posix=(tool != "PowerShell"))
    if not segs or _gh_leaks(cmd):
        return False
    head = segs[0]
    if len(head) < 2 or head[0].lower() not in ("gh", "gh.exe"):
        return False
    if not (_safe_gh_api_read(head) if head[1] == "api" else _safe_gh_porcelain_read(head)):
        return False
    return all(_safe_gh_read_filter(seg) for seg in segs[1:])


# The acts that carry a pull request
# from opened to merged, on this repository only. Each is one exact method, endpoint and field set;
# any text it posts passes _gh_leaks (no secret, no AI attribution) and a body file passes
# _gh_body_file_ok; the porcelain forms name --repo latentrace/financial-osint. The REST forms work where
# GraphQL is closed; the porcelain forms work elsewhere.
#   comment on a pull request or an issue   POST issues/<n>/comments, one body
#   reply to a review comment               POST pulls/<n>/comments/<id>/replies, one body
#   resolve or unresolve a review thread    POST pulls/<n>/ccr/comments/<id>/resolve|unresolve
#   mark ready for review, or back to draft POST pulls/<n>/ccr/ready_for_review|convert_to_draft
#   close or reopen a pull request          PATCH pulls/<n> -f state=closed|open, nothing else
#   rerun a CI run's jobs                   gh run rerun <id> [--failed] [--job <id>] [--debug]
# A comment, a reply, a resolved thread, a draft flag and a closed pull request are each undone in
# one step, and none of them changes what lands on main. Merging stays out, auto-merge included:
# .github/workflows/auto_merge.yml squash-merges a green claude/** pull request unless
# tools/pr_tier.py::auto_merge_holds holds it for the maintainer (canon, root of trust, governance,
# dependencies, a detector's raise), while GitHub's own auto-merge waits only for the required
# checks. Approving or dismissing a review, deleting a branch or a
# comment, dispatching a workflow, and every settings, secret, key, label or release call stay
# Tier-C. A rerun reaches GitHub only by the porcelain: the permission list denies `gh api` under
# /actions/.
GH_ACT_NUM = r"[1-9][0-9]{0,9}"
GH_API_ACTS = (
    (re.compile(GH_API_REPO + r"/issues/%s/comments$" % GH_ACT_NUM), "POST", "body"),
    (re.compile(GH_API_REPO + r"/pulls/%s/comments/%s/replies$" % (GH_ACT_NUM, GH_ACT_NUM)),
     "POST", "body"),
    (re.compile(GH_API_REPO + r"/pulls/%s/ccr/comments/%s/(?:un)?resolve$"
                % (GH_ACT_NUM, GH_ACT_NUM)), "POST", None),
    (re.compile(GH_API_REPO + r"/pulls/%s/ccr/(?:ready_for_review|convert_to_draft)$"
                % GH_ACT_NUM), "POST", None),
    (re.compile(GH_API_REPO + r"/pulls/%s$" % GH_ACT_NUM), "PATCH", "state"),
)
_GH_ACT_BODY = {"--body": "body", "-b": "body", "--body-file": "file", "-F": "file"}
_GH_ACT_PORCELAIN = {("pr", "comment"): _GH_ACT_BODY, ("issue", "comment"): _GH_ACT_BODY,
                     ("pr", "ready"): {"--undo": None},
                     ("pr", "close"): {"--comment": "body", "-c": "body"},
                     ("pr", "reopen"): {"--comment": "body", "-c": "body"},
                     ("run", "rerun"): {"--failed": None, "--debug": None, "-d": None,
                                        "--job": "job", "-j": "job"}}


def _safe_gh_api_act(toks):
    """True iff toks is one GH_API_ACTS call: its method named by -X or --method, its endpoint,
    and its one field or none. A body is `-f body=<text>` or `-F body=@<repo file>`; a state is
    `-f state=closed` or `-f state=open`. `--silent`, and one `--jq` filter that passes the
    reads' filter check, shape the response locally."""
    method, endpoint, fields, jq, rest, i = None, None, [], None, toks[2:], 0
    while i < len(rest):
        tok = rest[i]
        name, eq, inline = tok.partition("=")
        if not tok.startswith("-"):
            if endpoint is not None:
                return False            # a second positional
            endpoint, i = tok, i + 1
            continue
        if tok == "--silent":
            i += 1
            continue
        if name not in ("-X", "--method", "-f", "--raw-field", "-F", "--field", "-q", "--jq"):
            return False
        if eq and name.startswith("--"):
            value, i = inline, i + 1
        elif not eq and i + 1 < len(rest):
            value, i = rest[i + 1], i + 2
        else:
            return False
        if name in ("-X", "--method"):
            if method is not None:
                return False
            method = value.upper()
        elif name in ("-q", "--jq"):
            if jq is not None or not _gh_read_filter_ok(value):
                return False
            jq = value
        else:
            fields.append((name in ("-F", "--field"), value))
    act = next((a for a in GH_API_ACTS if endpoint and a[0].match(endpoint)), None)
    if act is None or method != act[1]:
        return False
    if act[2] is None:
        return not fields
    if len(fields) != 1:
        return False
    typed, value = fields[0]
    key, feq, val = value.partition("=")
    if not feq or key != act[2]:
        return False
    if key == "state":
        return not typed and val in ("closed", "open")
    if typed:
        return val.startswith("@") and _gh_body_file_ok(val[1:])
    return bool(val)


def _safe_gh_porcelain_act(toks):
    """True iff toks is one _GH_ACT_PORCELAIN act on a numbered pull request, issue or run, naming
    --repo latentrace/financial-osint, with only that act's flags, each once. A comment carries its body (gh would
    otherwise open an editor and hang the session), never a body and a body file together."""
    if len(toks) < 4 or (toks[1], toks[2]) not in _GH_ACT_PORCELAIN \
            or not re.match(r"^%s$" % GH_ACT_NUM, toks[3]):
        return False
    flags = dict(_GH_ACT_PORCELAIN[(toks[1], toks[2])], **{"--repo": "repo", "-R": "repo"})
    seen, rest, i = {}, toks[4:], 0
    while i < len(rest):
        name, eq, inline = rest[i].partition("=")
        if name not in flags or (flags[name] or name) in seen:
            return False
        kind = flags[name] or name
        if flags[name] is None:
            if eq:
                return False
            seen[kind], i = True, i + 1
        elif eq and name.startswith("--"):
            seen[kind], i = inline, i + 1
        elif not eq and i + 1 < len(rest):
            seen[kind], i = rest[i + 1], i + 2
        else:
            return False
    # --repo is required, so an ambient GH_REPO can never redirect the act to another repository
    if seen.get("repo", "").lower() not in GH_REPOS or ("body" in seen and "file" in seen):
        return False
    if toks[2] == "comment" and not ({"body", "file"} & set(seen)):
        return False
    if "body" in seen and not seen["body"]:
        return False
    if "job" in seen and not re.match(r"^%s$" % GH_ACT_NUM, seen["job"]):
        return False
    return "file" not in seen or _gh_body_file_ok(seen["file"])


def _safe_gh_act(cmd, tool="Bash"):
    """True iff cmd is one act of this repository's pull-request life (see above), unchained, with
    no secret or AI-attribution line in its text."""
    toks = _gh_tokens(cmd, posix=(tool != "PowerShell"))
    if not toks or len(toks) < 3 or toks[0].lower() not in ("gh", "gh.exe") or _gh_leaks(cmd):
        return False
    return _safe_gh_api_act(toks) if toks[1] == "api" else _safe_gh_porcelain_act(toks)


def _safe_gh(cmd, tool="Bash"):
    """True iff cmd is exactly one permitted `gh pr create` or `gh pr edit` invocation, one
    permitted `gh api` call in the REST form of the same acts (_safe_gh_api), or one read of
    this repository's GitHub state (_safe_gh_read), or one act of a pull request's life on this
    repository (_safe_gh_act)."""
    if _safe_gh_read(cmd, tool) or _safe_gh_act(cmd, tool):
        return True
    toks = _gh_tokens(cmd, posix=(tool != "PowerShell"))
    if toks and len(toks) >= 3 and toks[0].lower() in ("gh", "gh.exe") and toks[1] == "api":
        return not _gh_leaks(cmd) and _safe_gh_api(toks)
    if not toks or len(toks) < 3 or toks[0].lower() not in ("gh", "gh.exe") \
            or toks[1] != "pr" or toks[2] not in ("create", "edit"):
        return False
    verb, rest = toks[2], toks[3:]
    if verb == "edit":
        if not rest or not rest[0].isdigit():
            return False
        rest = rest[1:]
    seen, i = {}, 0
    while i < len(rest):
        name, eq, inline = rest[i].partition("=")
        kind = _GH_FLAGS.get(name)
        if kind is None or kind in seen:
            return False
        if kind == "draft":
            if eq or verb != "create":
                return False
            seen[kind], i = True, i + 1
        elif eq:
            seen[kind], i = inline, i + 1
        elif i + 1 < len(rest):
            seen[kind], i = rest[i + 1], i + 2
        else:
            return False
    # --repo is required, so an ambient GH_REPO can never redirect the call to another repository
    if seen.get("repo", "").lower() not in GH_REPOS:
        return False
    if verb == "create":
        if seen.get("base") != "main" or not GH_HEAD_RE.match(seen.get("head", "")):
            return False
        if "title" not in seen or not ({"body", "file"} & set(seen)):
            return False            # gh would prompt interactively and hang the session
    elif set(seen) - _GH_EDIT_KINDS or not ({"title", "body", "file"} & set(seen)):
        return False
    if _gh_leaks(cmd):
        return False                # no AI-attribution line or secret in a PR title or body
    return "file" not in seen or _gh_body_file_ok(seen["file"])
# skip-verification (long form is unambiguous; the short -n is handled token-wise, quote-aware)
NO_VERIFY_RE = re.compile(r"\bgit\b[^|;&\n]*\bcommit\b[^|;&\n]*--no-verify", re.I)
# hook redirection / alternate git-dir -> neuters the .git/hooks root-of-trust
HOOKS_REDIR_RE = re.compile(r"\bgit\b[^|;&\n]*(core\.hooksPath|--git-dir)", re.I)
# subprocess write to canon OUTSIDE the choke-point: shell redirection into data/*.csv,
# an inline-interpreter open(...,'w'/'a') on a data CSV, or a PowerShell content writer.
DATA_REDIR_RE = re.compile(r">>?\s*\.?[\\/]?data[\\/][\w.\-]*\.csv", re.I)
DATA_OPEN_RE = re.compile(
    r"open\s*\(\s*['\"][^'\"]*data[\\/][^'\"]*\.csv['\"]\s*,\s*['\"][wa]", re.I)
DATA_PS_WRITE_RE = re.compile(
    r"\b(Set-Content|Add-Content|Out-File)\b[^|;&\n]*data[\\/][\w.\-]*\.csv", re.I)
# writes targeting the gate's root-of-trust via the file tools or via shell redirection
# Two more paths sit in both patterns. .claude/agents/ holds the sub-agent definitions, where
# a reading leg's tools and model are set. .claude/settings.local.json outranks the project settings
# file, and a disableAllHooks or an env value set there reaches every hook this file's sibling wires.
PROTECTED_PATH_RE = re.compile(
    r"(^|[\\/])\.git([\\/]|$)|(^|[\\/])tools[\\/]hooks[\\/]"
    r"|(^|[\\/])tools[\\/]security[\\/]|\.claude[\\/]settings\.json"
    r"|\.claude[\\/]settings\.local\.json|\.claude[\\/]agents\b"
    r"|\.latentrace[\\/]guard\b", re.I)    # the pinned guard
# redirection/content-writer/COPY-MOVE verbs targeting the root-of-trust
PROTECTED_SHELL_WRITE_RE = re.compile(
    r"(>>?|\b(?:tee|cp|copy|mv|rsync|robocopy|xcopy|Copy-Item|Move-Item"
    r"|Set-Content|Add-Content|Out-File)\b)\s*[^|;&\n]*?"
    r"(\.git[\\/]|tools[\\/]hooks[\\/]|tools[\\/]security[\\/]|\.claude[\\/]settings\.json"
    r"|\.claude[\\/]settings\.local\.json|\.claude[\\/]agents\b)", re.I)

# The pinned guard: ~/.latentrace/guard/ holds the copy of this file that runs, and nothing but the sync
# writes there, so a shell command that names ~/.latentrace/ anywhere, or an 8.3 short
# name of it (WATCHT~1), passes only when every part of it is a plain read: each segment opens with a read verb, and
# no `>` beyond a stderr or null redirect, xargs, -exec, -delete, `$_`, a command substitution, a backtick, a
# parenthesis or brace (PowerShell runs a grouped command inside a read's argument), a `]::` .NET call or a --pre
# preprocessor appears anywhere. A copy-and-swap of the parent folder, a pipe into a writer and a
# path handed on through `$_` all refuse. Git is never a read here: in a session's
# checkout any git command can run that session's code through its configuration (an external diff helper, a
# textconv filter, which show and log -p apply by default, fsmonitor) or a hook. Nor is bash's
# fc, which re-runs history. The sync, its one writer, runs by its own path and never names the folder. The file
# tools are held by _names_pinned_guard and by the settings file's deny rules.
PINNED_GUARD_RE = re.compile(r"\.latentrace\b|\bwatcht~\d", re.I)
_PINNED_READ_VERBS = frozenset((
    "cat", "type", "ls", "dir", "head", "tail", "grep", "wc", "stat", "sha256sum", "jq", "diff", "cmp",
    "get-content", "gc", "get-childitem", "gci", "get-item", "select-string", "get-filehash", "test-path"))
_BENIGN_REDIRECT_RE = re.compile(r"\d?>&\d(?=\s|$)|\d?>\s*(?:/dev/null|\$null|nul)(?=\s|$)", re.I)   # whole tokens only
_PINNED_INDIRECT_RE = re.compile(r"\bxargs\b|\s-exec\b|\s-delete\b|\$_|\$\(|`|<\(|>\(|\(|\{|\]::|--pre\b", re.I)


def _pinned_guard_write(cmd):
    """True when cmd names ~/.latentrace/ and is not a plain read in every part. Pure."""
    if not PINNED_GUARD_RE.search(cmd or ""):
        return False
    text = _BENIGN_REDIRECT_RE.sub(" ", cmd)
    if ">" in text or _PINNED_INDIRECT_RE.search(text):
        return True
    for seg in re.split(r"\|\|?|&&?|;|\r\n?|\n", text):          # PowerShell ends a statement at a lone CR
        words = seg.strip().split()
        if not words:
            continue
        if words[0].strip("\"'").lower() not in _PINNED_READ_VERBS:
            return True
    return False


def _names_pinned_guard(path):
    """True when a file-tool path names ~/.latentrace/, by its text or once 8.3 short names are expanded."""
    if PINNED_GUARD_RE.search(path or ""):
        return True
    try:
        return bool(PINNED_GUARD_RE.search(os.path.realpath(os.path.expanduser(path))))
    except (OSError, ValueError):
        return False

# --- patches and restores that write the root of trust ---
# PROTECTED_SHELL_WRITE_RE reads a write verb followed by a protected path. A command can rewrite the root
# of trust without naming it: `git apply <patch>`, `git am`, `patch`, a `git checkout <ref> --`
# or a `git restore` of a protected path. The guard reads each named patch itself and collects every path a
# header-shaped line names (diff --git, ---, +++, rename and copy lines), normalized so `..`, `./`, doubled or
# back slashes, Windows' trailing dots and spaces, a --directory or -C prefix, a short name or a symbolic link
# cannot hide one. A patch that names no protected path passes. A patch whose only root-of-trust
# change adds entries to permissions.deny in .claude/settings.json passes too: the guard applies its hunks to
# the current file in pure Python, the way git apply reads and places them, parses both, and allows only when
# the result keeps every old deny entry in order, adds plain rule strings and changes nothing else. Any other
# patch or restore that writes the root of trust is refused with the one line the maintainer runs in his own terminal. A
# patch on stdin, or one the guard cannot find, read or parse, is refused (fail closed). A pure check
# (`git apply --check/--stat/--numstat/--summary`, `patch --dry-run`) writes nothing and passes.
# The guard reads the patch before any part of the command runs, so a patch command must be the whole command:
# `mv b.patch a.patch && git apply a.patch` swaps the file after the read,
# and `(cd sub && git apply a.patch)`, `env -C sub git apply` or `sh -c "cd sub; ..."` make git read another one.
# A non-pure `git apply`, `git am` or `patch` with a separator, a second line, a subshell, a substitution, a
# heredoc, a wrapping shell or a launcher before it refuses: run the patch as its own command.
#
_F39_PREFILTER_RE = re.compile(
    r"\bpatch\b|\bgit(?:\.exe)?\b[\s\S]*?\b(?:apply|am|checkout|checkout-index|restore)\b", re.I)
_F39_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "pwsh", "powershell", "cmd", "wsl", "eval"}
_F39_LAUNCHERS = {"xargs", "env", "nice", "timeout", "command", "exec", "time", "nohup", "stdbuf", "busybox",
                  "call", "start", "start-process"}
_F39_EXEC_WORDS = {"-exec", "-execdir", "-ok", "-okdir"}
_F39_MAX = 32 * 1024 * 1024
_F39_ANCESTORS = (".git/", "tools/hooks/", "tools/security/", ".claude/settings.json",
                  ".claude/settings.local.json", ".claude/agents/", ".latentrace/guard/")
_F39_HDR_RE = re.compile(
    r"(?:diff --git |--- |\+\+\+ |\*\*\* |Index: |(?:rename|copy) (?:from|to) |rename (?:old|new) |diff )(.*)")
_F39_LINKMODE_RE = re.compile(r"(?:new file mode|new mode|old mode|deleted file mode) 120000")
_F39_HUNK_RE = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_F39_EXT = ("old mode ", "new mode ", "deleted file mode ", "new file mode ", "copy from ", "copy to ",
            "rename old ", "rename new ", "rename from ", "rename to ", "similarity index ",
            "dissimilarity index ", "index ")
_F39_DENY_ENTRY_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*(?:\([^\x00-\x1f\x7f]*\))?")
_F39_SETTINGS_LINES = ("diff --git a/.claude/settings.json b/.claude/settings.json",
                       "--- a/.claude/settings.json", "+++ b/.claude/settings.json")
_F39_APPLY_LONG = ("exclude", "include", "no-add", "stat", "numstat", "summary", "check", "index",
                   "intent-to-add", "cached", "apply", "3way", "build-fake-ancestor", "whitespace",
                   "ignore-space-change", "ignore-whitespace", "reverse", "unidiff-zero", "reject",
                   "allow-overlap", "verbose", "quiet", "inaccurate-eof", "recount", "directory",
                   "allow-empty", "allow-binary-replacement", "binary", "unsafe-paths")
_F39_APPLY_VALUE = {"exclude", "include", "build-fake-ancestor", "whitespace", "directory"}
_F39_AM_LONG = ("signoff", "keep", "keep-non-patch", "utf8", "keep-cr", "scissors", "quoted-cr", "empty",
                "message-id", "quiet", "3way", "rerere-autoupdate", "ignore-space-change",
                "ignore-whitespace", "whitespace", "directory", "exclude", "include", "reject",
                "patch-format", "interactive", "verify", "committer-date-is-author-date", "ignore-date",
                "skip", "gpg-sign", "continue", "resolved", "resolvemsg", "abort", "quit",
                "show-current-patch", "allow-empty")
_F39_AM_VALUE = {"directory", "exclude", "include", "whitespace", "patch-format", "resolvemsg",
                 "quoted-cr", "empty"}
_F39_PATCH_SHORT = {"p": "strip", "i": "input", "o": "output", "d": "directory", "r": "reject-file",
                    "B": "prefix", "Y": "basename-prefix", "z": "suffix", "V": "version-control",
                    "D": "ifdef", "F": "fuzz", "g": "get", "x": "debug"}
_F39_PATCH_FLAGS = set("NfstucneEblTZR")
_F39_PATCH_LONG_VALUE = ("strip", "input", "output", "directory", "reject-file", "prefix",
                         "basename-prefix", "suffix", "version-control", "ifdef", "fuzz", "get", "debug",
                         "quoting-style", "read-only", "reject-format")
_F39_PATCH_LONG_FLAG = ("forward", "force", "silent", "quiet", "batch", "unified", "context", "normal", "ed",
                        "remove-empty-files", "backup", "backup-if-mismatch", "no-backup-if-mismatch",
                        "ignore-whitespace", "set-time", "set-utc", "verbose", "binary", "posix",
                        "follow-symlinks", "reverse", "dry-run", "merge")
_F39_HEAD = 'the canon-write approval model (F39): '
_F39_STDIN = ("the patch comes on stdin (a pipe, a redirect, a heredoc or `-`), which the guard cannot read, "
              "so it refuses (fail closed). Write the patch to a file and name it: git apply <file>; a "
              "root-of-trust patch then goes to the maintainer as that one line in his own terminal")
_F39_ALONE = ("a patch command must be the whole command: no `;`, `&`, `&&`, `||` or pipe, no second line, "
              "subshell, substitution, heredoc, wrapping shell or launcher before it, since another part of the "
              "command could swap or move the file the guard read. Run the patch as its own command")


class _F39Refuse(Exception):
    """A refusal raised from inside the F39 checks; its text is the reason."""


def _f39_text(s):
    return (s or "").encode("ascii", "backslashreplace").decode("ascii")


def _f39_base(tok):
    b = re.split(r"[\\/]", (tok or "").strip("'\""))[-1].lower()
    return b[:-4] if b.endswith(".exe") else b


def _f39_q(tok):
    return '"%s"' % tok if re.search(r"[\s;&|<>()$`']", tok or "") or not tok else tok


def _f39_norm(p):
    """p with back slashes made forward, Windows' trailing dots and spaces dropped from each name, and `.`,
    `..` and doubled slashes resolved."""
    p = (p or "").replace("\\", "/")
    if not p:
        return ""
    comps = [c if c in (".", "..") else c.rstrip(" .") for c in p.split("/")]
    return posixpath.normpath("/".join(comps))


def _f39_real(p):
    try:
        return os.path.realpath(p)
    except (OSError, ValueError):
        return p


def _f39_hit(path):
    return bool(path) and bool(PROTECTED_PATH_RE.search(path) or PROTECTED_PATH_RE.search(_f39_norm(path)))


def _f39_ancestor(s):
    """True when s is a root-of-trust path or a folder above one (`tools`, `.claude`, `tools/hooks`)."""
    s = (s or "").lower().strip("/")
    return bool(s) and any(a.rstrip("/") == s or a.startswith(s + "/") for a in _F39_ANCESTORS)


def _f39_target_hit(name, prefixes, bases, strips):
    """True when a path a patch names can land on the root of trust: as written, under a --directory or
    backup prefix with any number of leading names stripped, or resolved from where the command runs (a
    short name or a link included)."""
    if _f39_hit(name):
        return True
    comps = [c for c in _f39_norm(name).split("/") if c]
    suffixes = ["/".join(comps[k:]) for k in range(len(comps))]
    for pre in prefixes:
        if _f39_hit(pre) or any(_f39_hit(pre + "/" + s) for s in suffixes):
            return True
    for b in bases:
        for pre in [""] + list(prefixes):
            for k, s in enumerate(suffixes):
                full = os.path.join(b, pre, s) if pre else os.path.join(b, s)
                if _f39_hit(full) or (k in strips and _f39_hit(_f39_real(full))):
                    return True
    return False


def _f39_unquote(s):
    """git's C-style quoted path (\\t, \\", \\\\, octal bytes) as text."""
    esc = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}
    out, i = bytearray(), 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            if s[i + 1] in esc:
                out.append(esc[s[i + 1]])
                i += 2
                continue
            m = re.match(r"[0-7]{1,3}", s[i + 1:])
            if m:
                out.append(int(m.group(0), 8) & 0xFF)
                i += 1 + len(m.group(0))
                continue
        out.extend(s[i].encode("latin-1", "replace"))
        i += 1
    return out.decode("latin-1")


def _f39_names(rest):
    """Every path a header line's remainder could mean: whole, before a tab, by word, unquoted, by halves."""
    rest = rest.rstrip("\r")
    out = {rest, rest.split("\t", 1)[0]}
    out.update(rest.split())
    out.update(_f39_unquote(m.group(1)) for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', rest))
    for sep in (" b/", ' "b/'):
        k = rest.find(sep)
        if k > 0:
            out.update((rest[:k], rest[k + 1:]))
    return {c.strip().strip('"') for c in out if c.strip()} - {"/dev/null"}


def _f39_scan(text, prefixes, bases, strips):
    """[(line index, name)] for each header-shaped line of a patch that names a root-of-trust path, read
    liberally: every line that starts like a header counts, wherever it sits."""
    hits = []
    for k, line in enumerate(text.split("\n")):
        if _F39_LINKMODE_RE.match(line):
            hits.append((k, "a symbolic link"))
            continue
        m = _F39_HDR_RE.match(line)
        if m:
            for name in sorted(_f39_names(m.group(1))):
                if _f39_target_hit(name, prefixes, bases, strips):
                    hits.append((k, name))
                    break
    return hits


def _f39_show(name):
    n = (name or "").split("\t", 1)[0].strip().strip('"')
    return n[2:] if n[:2] in ("a/", "b/") else n


def _f39_lines_keep(text):
    parts = text.split("\n")
    out = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        out.append(parts[-1])
    return out


def _f39_hunk(L, i, ends):
    """One hunk, read as git apply's parse_fragment and apply_one_fragment read it: lines by the header's
    counts, an empty line as context, a `\\ ` line taking the newline off the line before it."""
    m = _F39_HUNK_RE.match(L[i])
    if not m:
        raise _F39Refuse("a malformed hunk header")
    oldpos, newpos = int(m.group(1)), int(m.group(3))
    oldn = int(m.group(2)) if m.group(2) is not None else 1
    newn = int(m.group(4)) if m.group(4) is not None else 1
    i += 1
    body, trailing, changed = [], 0, False
    while i < len(L) and (oldn or newn):
        line = L[i]
        if not line.endswith("\n"):
            raise _F39Refuse("a hunk line without a newline")
        c = line[0]
        if c in " \n":
            oldn, newn, trailing = oldn - 1, newn - 1, trailing + 1
            body.append(("=" if c == "\n" else " ", line[1:] if c == " " else "\n"))
        elif c in "-+":
            if c == "-":
                oldn -= 1
            else:
                newn -= 1
            trailing, changed = 0, True
            body.append((c, line[1:]))
        elif c == "\\":
            if len(line) < 12 or not line.startswith("\\ "):
                raise _F39Refuse("a malformed no-newline marker")
            body.append(("\\", ""))
        else:
            raise _F39Refuse("a hunk line that git calls corrupt")
        i += 1
    if oldn or newn or not changed:
        raise _F39Refuse("a hunk whose counts do not match its lines")
    if i < len(L) and L[i].startswith("\\ ") and ends[-1] - ends[i - 1] > 12:
        body.append(("\\", ""))
        i += 1
    pre, post = [], []
    for k, (kind, text) in enumerate(body):
        if kind == "\\":
            continue
        if k + 1 < len(body) and body[k + 1][0] == "\\":
            if kind == "=":
                continue                 # an empty context line before the marker adds nothing
            text = text[:-1]
        if kind in " =-":
            pre.append(text)
        if kind in " =+":
            post.append(text)
    return {"oldpos": oldpos, "newpos": newpos, "trailing": trailing, "pre": pre, "post": post}, i


def _f39_parse(text):
    """git apply's reading of a patch's sections, as far as the deny-add exception needs it: each section's
    header lines, names and hunks. Anything git would call corrupt raises _F39Refuse."""
    L = _f39_lines_keep(text)
    ends, total = [], 0
    for line in L:
        total += len(line)
        ends.append(total)
    secs, i = [], 0
    while i < len(L):
        line = L[i]
        if line.startswith("@@ -") and _F39_HUNK_RE.match(line):
            raise _F39Refuse("a hunk without a file header")
        if line.startswith("diff --git "):
            sec = {"git": line, "names_at": [i], "ext": [], "old": None, "new": None, "hunks": []}
            j = i + 1
            while j < len(L) and L[j].endswith("\n") and not L[j].startswith("@@ -"):
                nxt = L[j]
                if nxt.startswith("--- "):
                    sec["old"] = nxt
                elif nxt.startswith("+++ "):
                    sec["new"] = nxt
                elif nxt.startswith(_F39_EXT):
                    sec["ext"].append(nxt)
                else:
                    break
                if not nxt.startswith(("index ", "similarity index ", "dissimilarity index ")):
                    sec["names_at"].append(j)
                j += 1
            if j == i + 1:               # a bare `diff --git` line is garbage to git
                i += 1
                continue
            i = j
        elif (line.startswith("--- ") and i + 2 < len(L) and L[i + 1].startswith("+++ ")
              and L[i + 2].startswith("@@ -")):
            sec = {"git": None, "names_at": [i, i + 1], "ext": [], "old": line, "new": L[i + 1],
                   "hunks": []}
            i += 2
        else:
            i += 1
            continue
        sec["binary"] = i < len(L) and L[i].startswith(("GIT binary patch", "Binary files "))
        while i < len(L) and L[i].startswith("@@ -"):
            hunk, i = _f39_hunk(L, i, ends)
            sec["hunks"].append(hunk)
        secs.append(sec)
    return secs


def _f39_simulate(old, hunks):
    """old with the hunks applied where git apply would first try each one; refuses unless each matches
    there exactly and touches no line an earlier hunk wrote, so git, trying that place first, picks it too."""
    img = _f39_lines_keep(old)
    patched = [False] * len(img)
    for h in hunks:
        pre, post = h["pre"], h["post"]
        begin, end = h["oldpos"] <= 1, h["trailing"] == 0
        if begin:
            pos = 0
        elif end:
            pos = len(img) - len(pre)
        else:
            pos = h["newpos"] - 1 if h["newpos"] else 0
        if (pos < 0 or pos + len(pre) > len(img) or img[pos:pos + len(pre)] != pre
                or any(patched[pos:pos + len(pre)]) or (end and pos + len(pre) != len(img))):
            raise _F39Refuse("a hunk that does not apply exactly where git would put it")
        img[pos:pos + len(pre)] = post
        patched[pos:pos + len(pre)] = [True] * len(post)
    return "".join(img)


def _f39_json(text):
    def pairs(kv):
        d = {}
        for k, v in kv:
            if k in d:
                raise ValueError("duplicate key")
            d[k] = v
        return d

    def const(name):
        raise ValueError("non-standard constant " + name)
    return json.loads(text, object_pairs_hook=pairs, parse_constant=const)


def _f39_same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_f39_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_f39_same(x, y) for x, y in zip(a, b))
    return a == b


def _f39_deny_add_reason(old_text, new_text):
    """'' when new_text is old_text with plain rule strings added to permissions.deny and nothing else changed;
    otherwise what else changed."""
    try:
        old, new = _f39_json(old_text), _f39_json(new_text)
    except ValueError as e:
        return "the result is not strict JSON (%s)" % str(e)[:60]
    perms = [d.get("permissions") if isinstance(d, dict) else None for d in (old, new)]
    if not all(isinstance(p, dict) and isinstance(p.get("deny"), list) for p in perms):
        return "the file has no permissions.deny list"
    od, nd = perms[0]["deny"], perms[1]["deny"]
    k, extra = 0, []
    for e in nd:
        if k < len(od) and _f39_same(e, od[k]):
            k += 1
        else:
            extra.append(e)
    if k != len(od):
        return "it removes or reorders a deny entry"
    if not extra:
        return "it adds no deny entry"
    if not all(isinstance(e, str) and len(e) <= 512 and _F39_DENY_ENTRY_RE.fullmatch(e) for e in extra):
        return "a new deny entry is not a plain rule string"
    rest_old = dict(old, permissions=dict(perms[0], deny=None))
    rest_new = dict(new, permissions=dict(perms[1], deny=None))
    if not _f39_same(rest_old, rest_new):
        return "it changes something besides permissions.deny"
    return ""


def _f39_deny_add_copy(base, text, hits):
    """'' when this copy's only root-of-trust change is new deny entries in base's .claude/settings.json."""
    lines = text.split("\n")
    for k, _name in hits:
        if k < 0 or lines[k] not in _F39_SETTINGS_LINES:
            line = lines[k] if k >= 0 else ""
            if line.startswith(("rename ", "copy ")):
                return "a rename or copy lands on it"
            if _F39_LINKMODE_RE.match(line):
                return "it makes a symbolic link"
            return "only .claude/settings.json may change, and only by new deny entries"
    secs = [s for s in _f39_parse(text) if set(s["names_at"]) & {k for k, _ in hits}]
    if len(secs) != 1 or set(secs[0]["names_at"]) != {k for k, _ in hits}:
        return "the guard cannot pin its settings change to one file section"
    sec = secs[0]
    plain = (not sec["binary"] and sec["hunks"] and sec["old"] == _F39_SETTINGS_LINES[1] + "\n"
             and sec["new"] == _F39_SETTINGS_LINES[2] + "\n"
             and all(e.startswith("index ") for e in sec["ext"])
             and sec["git"] in (None, _F39_SETTINGS_LINES[0] + "\n"))
    if not plain:
        return "its .claude/settings.json section is not a plain edit"
    path = os.path.join(base, ".claude", "settings.json")
    try:
        with open(path, "rb") as fh:
            old = fh.read().decode("latin-1")
    except OSError:
        return "the guard cannot read %s" % path
    new = _f39_simulate(old, sec["hunks"])
    try:
        return _f39_deny_add_reason(old.encode("latin-1").decode("utf-8"),
                                    new.encode("latin-1").decode("utf-8"))
    except UnicodeError:
        return "the settings file is not UTF-8"


def _f39_lex(line, posix):
    try:
        lex = shlex.shlex(line, posix=posix, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        toks = list(lex)
    except ValueError:
        toks = re.findall(r"[;&|()<>]+|[^\s;&|()<>]+", line)
    if not posix:
        toks = [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"" else t for t in toks]
    return toks


def _f39_lines(cmd):
    """cmd's lines, a heredoc's body kept only when a shell reads it (a body written to a file is data)."""
    lines = (cmd or "").replace("\r\n", "\n").split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        delims = [(m.group(3), bool(m.group(1))) for m in _HEREDOC_RE.finditer(line)]
        if not delims or any(_f39_base(t) in _F39_SHELLS for t in line.split()):
            continue
        for delim, dash in delims:
            j = i
            while j < len(lines) and (lines[j].lstrip("\t") if dash else lines[j]).strip() != delim:
                j += 1
            if j >= len(lines):
                out.extend(lines[i:])
                return out
            i = j + 1
    return out


def _f39_commands(cmd, posix, depth=0):
    """Each simple command in cmd as (tokens, depth), redirections kept; a string a shell runs (`bash -c "..."`,
    `pwsh -Command "..."`, `eval "..."`) is read as commands too, one depth down, two levels deep."""
    out = []
    for line in _f39_lines(cmd):
        cur = []
        for t in _f39_lex(line, posix):
            if t and set(t) <= set(";&|()"):
                if cur:
                    out.append((cur, depth))
                cur = []
            else:
                cur.append(t)
        if cur:
            out.append((cur, depth))
    if depth < 2:
        for toks, _ in list(out):
            heads = [k for k, t in enumerate(toks) if _f39_base(t) in _F39_SHELLS]
            if heads:
                for t in toks[heads[0] + 1:]:
                    if re.search(r"\s", t):
                        out.extend(_f39_commands(t, posix, depth + 1))
    return out


def _f39_single(cmd, posix):
    """True when cmd is one simple command on one line: no separator, subshell, substitution or heredoc."""
    text = (cmd or "").strip()
    if not text or re.search(r"[\r\n`]|\$\(|<\(|>\(|<<", text):
        return False
    return not any(t and set(t) <= set(";&|()") for t in _f39_lex(text, posix))


def _f39_redirects(toks):
    """(tokens without redirections, whether stdin is redirected)."""
    out, stdin, k = [], False, 0
    while k < len(toks):
        t = toks[k]
        if t and set(t) <= set("<>&") and ("<" in t or ">" in t):
            stdin = stdin or "<" in t
            if out and out[-1].isdigit():
                out.pop()
            k += 2
            continue
        if t.startswith("<"):
            stdin = True
        out.append(t)
        k += 1
    return out, stdin


def _f39_invocations(toks):
    """(kind, index) for each git token, and each `patch` in a command word's place."""
    start = 0
    for i, t in enumerate(toks):
        b = _f39_base(t)
        if t in _F39_EXEC_WORDS:
            start = i + 1
        elif b == "git":
            yield "git", i
        elif b == "patch" and all(
                re.match(r"[A-Za-z_][A-Za-z0-9_]*=", p) or p.startswith("-") or p.isdigit()
                or _f39_base(p) in _F39_LAUNCHERS or _f39_base(p) in _F39_SHELLS for p in toks[start:i]):
            yield "patch", i


def _f39_git(toks, i):
    """(subcommand, its arguments, -C folders) of the git at toks[i]. A work tree or an alias set on the
    command line hides where git writes or what it runs, so either refuses."""
    j, cdirs = i + 1, []
    while j < len(toks):
        t = toks[j]
        if t in ("-C", "-c", "--work-tree", "--git-dir", "--namespace", "--exec-path", "--super-prefix",
                 "--config-env", "--attr-source", "--list-cmds"):
            name, val = t, (toks[j + 1] if j + 1 < len(toks) else "")
            j += 2
        elif t.startswith("-"):
            name, _, val = t.partition("=")
            j += 1
        else:
            if re.search(r"[\s,'\"]", t) and re.search(r"(?i)\b(?:apply|am|checkout|checkout-index|restore)\b", t):
                raise _F39Refuse("a git subcommand inside a combined argument (%s), as Start-Process passes one, "
                                 "hides what git runs and where" % t)
            return t, toks[j + 1:], cdirs
        if name == "-C":
            cdirs.append(val)
        elif name == "--work-tree" or (name in ("-c", "--config-env")
                                       and re.match(r"\s*(?:core\.worktree|alias\.)", val, re.I)):
            raise _F39Refuse("a work tree or an alias set on git's command line hides where it writes")
    return "", [], cdirs


def _f39_long(body, names):
    """parse-options' reading of a long option: the exact name, or the one name it abbreviates, else '?'."""
    every = list(names) + ["no-" + n for n in names]
    if body in every:
        return body
    hits = [n for n in every if n.startswith(body)]
    return hits[0] if body and len(hits) == 1 else "?"


def _f39_options(args, names, value_opts):
    """(files, [(option, value)]) as git reads args; a long option is resolved from its abbreviation."""
    files, opts, k, endopt = [], [], 0, False
    while k < len(args):
        a = args[k]
        k += 1
        if endopt or a == "-" or not a.startswith("-"):
            files.append(a)
        elif a == "--":
            endopt = True
        elif a.startswith("--"):
            body, eq, val = a[2:].partition("=")
            name = _f39_long(body, names)
            if name in value_opts and not eq:
                val, k = (args[k] if k < len(args) else ""), k + 1
            opts.append((name, val if (eq or name in value_opts) else None))
        elif a in ("-p", "-C"):
            val, k = (args[k] if k < len(args) else ""), k + 1
            opts.append((a + val, None))
        else:
            opts.append((a, None))
    return files, opts


def _f39_read(path, bases):
    """[(base, absolute path, text)] for each copy the path names from where the command runs."""
    p = os.path.expanduser(path or "")
    if not p or p == "-" or re.search(r"[$`*?]|<\(", p):
        raise _F39Refuse("the guard cannot read the patch %s (a variable, a glob or stdin), so it refuses "
                         "(fail closed)" % path)
    out = []
    for b in bases:
        full = os.path.normpath(p if os.path.isabs(p) else os.path.join(b, p))
        if os.path.isfile(full):
            if os.path.getsize(full) > _F39_MAX:
                raise _F39Refuse("the patch %s is too large for the guard to read" % path)
            with open(full, "rb") as fh:
                out.append((b, full, fh.read().decode("latin-1")))
    if not out:
        raise _F39Refuse("the guard cannot find the patch %s from %s, so it refuses (fail closed)"
                         % (path, " or ".join(bases) or "an unknown folder"))
    return out


def _f39_patch_msg(hits, reason, copies, sub="apply", extra=""):
    targets = ", ".join(sorted({_f39_show(n) for _, n in hits})[:3])
    base = copies[0][0] if copies else ""
    files = " ".join(_f39_q(f) for f in sorted({full for _, full, _ in copies}))
    return _f39_text(_F39_HEAD + "this patch writes the gate root-of-trust (%s): %s. Only a patch whose sole "
                     "root-of-trust change adds entries to permissions.deny in .claude/settings.json passes. "
                     "the maintainer applies this one in his own terminal: git -C %s %s%s %s"
                     % (targets, reason, _f39_q(base), sub, extra, files))


def _f39_apply(args, stdin, bases, alone):
    files, opts = _f39_options(args, _F39_APPLY_LONG, _F39_APPLY_VALUE)
    names = [n for n, _ in opts]
    if (any(n in ("check", "stat", "numstat", "summary") for n in names)
            and not any(n in ("apply", "build-fake-ancestor", "no-check", "no-stat", "no-numstat",
                              "no-summary") for n in names)):
        return ""                        # a pure check writes nothing
    if not alone:
        raise _F39Refuse(_F39_ALONE)
    if stdin or not files or "-" in files:
        raise _F39Refuse(_F39_STDIN)
    dirs = [v or "" for n, v in opts if n == "directory"]
    strips = {0, 1} | {int(n[2:]) for n in names if re.fullmatch(r"-p\d+", n)}
    copies = [c for f in files for c in _f39_read(f, bases)]
    per_copy = [(base, text, _f39_scan(text, dirs, [base], strips)) for base, _, text in copies]
    hits = [h for _, _, hs in per_copy for h in hs]
    hits += [(-1, v) for n, v in opts if n == "build-fake-ancestor" and _f39_target_hit(v, [], bases, {0})]
    if not hits:
        return ""
    reason = ""
    for n, v in opts:
        if not (n in ("-v", "-q", "-p1", "verbose", "quiet", "index")
                or (n == "whitespace" and v in ("nowarn", "warn", "error", "error-all"))):
            reason = "the option %s takes git apply's result away from the guard's reading" % (
                n if n.startswith("-") else "--" + n)
            break
    if any(k < 0 for k, _ in hits):
        reason = reason or "it writes a fake-ancestor index there"
    for base, text, hs in per_copy:
        if reason:
            break
        if hs:
            reason = _f39_deny_add_copy(base, text, hs)
    return _f39_patch_msg(hits, reason, copies) if reason else ""


def _f39_am(args, stdin, bases, alone):
    files, opts = _f39_options(args, _F39_AM_LONG, _F39_AM_VALUE)
    names = [n for n, _ in opts]
    if not files:
        if names and all(n in ("show-current-patch", "quit") for n in names) and not stdin:
            return ""
        raise _F39Refuse("git am without a named mailbox reads stdin or its queued patches, which the guard "
                         "cannot judge, so it refuses (fail closed)")
    if not alone:
        raise _F39Refuse(_F39_ALONE)
    dirs = [v or "" for n, v in opts if n == "directory"]
    copies = [c for f in files for c in _f39_read(f, bases)]
    hits = []
    for base, _, text in copies:
        if re.search(r"(?im)^content-transfer-encoding:\s*(?:base64|quoted-printable)", text):
            raise _F39Refuse("the mailbox carries an encoded part the guard does not decode, so it refuses")
        hits += _f39_scan(text, dirs, [base], {0, 1})
    return _f39_patch_msg(hits, "git am applies it whole", copies, sub="am") if hits else ""


def _f39_patch(args, stdin, bases, alone):
    vals, flags, pos, k = {}, set(), [], 0
    while k < len(args):
        a = args[k]
        k += 1
        if a == "--":
            pos.extend(args[k:])
            break
        if a.startswith("--"):
            body, eq, val = a[2:].partition("=")
            name = _f39_long(body, _F39_PATCH_LONG_VALUE + _F39_PATCH_LONG_FLAG)
            if name in _F39_PATCH_LONG_VALUE:
                if not eq:
                    val, k = (args[k] if k < len(args) else ""), k + 1
                vals.setdefault(name, []).append(val)
            elif name in _F39_PATCH_LONG_FLAG:
                flags.add(name)
            else:
                raise _F39Refuse("patch's option %s is not one the guard reads, so it refuses" % a)
        elif a.startswith("-") and len(a) > 1:
            if a[1] in _F39_PATCH_SHORT:
                val = a[2:]
                if not val:
                    val, k = (args[k] if k < len(args) else ""), k + 1
                vals.setdefault(_F39_PATCH_SHORT[a[1]], []).append(val)
            elif len(a) == 2 and a[1] in _F39_PATCH_FLAGS:
                flags.add(a[1])
            else:
                raise _F39Refuse("patch's option %s is not one the guard reads, so it refuses" % a)
        else:
            pos.append(a)
    if "dry-run" in flags:
        return ""
    if not alone:
        raise _F39Refuse(_F39_ALONE)
    sources = vals.get("input", []) + pos[1:2]       # patch [options] [originalfile [patchfile]]
    if stdin or not sources or "-" in sources:
        raise _F39Refuse(_F39_STDIN)
    for v in vals.get("suffix", []) + vals.get("basename-prefix", []):
        if re.search(r"[\\/]|\.\.", v):
            raise _F39Refuse("a backup name with a path in it can land anywhere, so the guard refuses")
    dirs = vals.get("directory", [])
    pbases = [os.path.normpath(os.path.join(b, *dirs)) for b in bases] if dirs else bases
    strips = {0, 1} | {int(v) for v in vals.get("strip", []) if v.isdigit()}
    copies = [c for f in sources for c in _f39_read(f, pbases)]
    hits = []
    for base, _, text in copies:
        hits += _f39_scan(text, vals.get("prefix", []), [base], strips)
    for t in pos[:1] + vals.get("output", []) + vals.get("reject-file", []):
        if _f39_target_hit(t, [], pbases, {0}):
            hits.append((-1, t))
    pflag = "".join(" -p%s" % v for v in vals.get("strip", [])[-1:])
    return _f39_patch_msg(hits, "patch writes it", copies, extra=pflag) if hits else ""


def _f39_covers(spec, bases):
    """True when a pathspec can name a root-of-trust path: the path, a folder above one, the tree's top or a
    parent, a glob, or pathspec magic."""
    if not spec or spec.startswith(":") or re.search(r"[*?\[]", spec):
        return True
    n = _f39_norm(spec)
    if n in (".", "/", "..") or n.startswith("../") or _f39_hit(spec) or _f39_ancestor(n):
        return True
    for b in bases:
        full = os.path.join(b, spec)
        for cand in (full, _f39_real(full)):
            comps = [c for c in _f39_norm(cand).split("/") if c]
            if any(PROTECTED_PATH_RE.search("/".join(comps[k:])) or _f39_ancestor("/".join(comps[k:]))
                   for k in range(len(comps))):
                return True
    return False


def _f39_restore(sub, args, bases):
    specs, prefix, k, endopt = [], None, 0, False
    while k < len(args):
        a = args[k]
        k += 1
        if endopt or a == "-" or not a.startswith("-"):
            specs.append(a)
            continue
        if a == "--":
            endopt = True
            continue
        low = a.split("=", 1)[0]
        if (len(low) >= 4 and "--pathspec-from-file".startswith(low)) or low == "--stdin":
            raise _F39Refuse("git %s reads its paths from a file or stdin, which the guard does not read, so it "
                             "refuses" % sub)
        if sub == "checkout-index" and low in ("-a", "--all"):
            specs.append(".")
        elif sub == "checkout-index" and low.startswith("--prefix"):
            prefix = a.split("=", 1)[1] if "=" in a else ""
        elif a in ("-b", "-B", "--orphan", "-s", "--source", "--conflict"):
            k += 1
    hit = [s for s in specs if _f39_covers(s, bases) or (prefix and _f39_covers(prefix + s, bases))]
    if not hit:
        return ""
    base = bases[0] if bases else ""
    return _f39_text(_F39_HEAD + "git %s restores the gate root-of-trust (%s) from another version or the "
                     "index. The maintainer runs it in his own terminal: git -C %s %s %s"
                     % (sub, ", ".join(hit[:3]), _f39_q(base), sub, " ".join(_f39_q(a) for a in args)))


def _f39_bases(data):
    """Where the command runs: the hook input's cwd, else the guard's own cwd and the project folder."""
    cwd = data.get("cwd") if isinstance(data, dict) else None
    if isinstance(cwd, str) and cwd and os.path.isdir(cwd):
        return [os.path.abspath(cwd)]
    out = []
    for b in (os.getcwd(), os.environ.get("CLAUDE_PROJECT_DIR")):
        if b and os.path.isdir(b) and os.path.abspath(b) not in out:
            out.append(os.path.abspath(b))
    return out


def _f39_judge(cmd, tool, data):
    posix = tool != "PowerShell"
    bases = _f39_bases(data)
    override = re.search(r"GIT_WORK_TREE|core\.worktree", cmd, re.I)
    cmds = _f39_commands(cmd, posix)
    single = _f39_single(cmd, posix) and sum(1 for _, d in cmds if d == 0) == 1
    for toks, depth in cmds:
        toks, stdin = _f39_redirects(toks)
        for kind, i in list(_f39_invocations(toks)):
            # the whole command: top level, alone, with nothing before it but VAR=value assignments
            alone = single and depth == 0 and all(re.match(r"[A-Za-z_][A-Za-z0-9_]*=", t) for t in toks[:i])
            if kind == "patch":
                msg = _f39_patch(toks[i + 1:], stdin, bases, alone)
            else:
                sub, args, cdirs = _f39_git(toks, i)
                if sub not in ("apply", "am", "checkout", "restore", "checkout-index"):
                    continue
                if override:
                    raise _F39Refuse("a work tree set in the environment or config (GIT_WORK_TREE, "
                                     "core.worktree) moves where git writes, so the guard refuses")
                gb = [os.path.normpath(os.path.join(b, *cdirs)) for b in bases]
                if sub == "apply":
                    msg = _f39_apply(args, stdin, gb, alone)
                elif sub == "am":
                    msg = _f39_am(args, stdin, gb, alone)
                else:
                    msg = _f39_restore(sub, args, gb)
            if msg:
                return msg
    return ""


def _f39_refusal(cmd, tool, data):
    """F39: '' when cmd writes no root-of-trust path through a patch or a restore, else the refusal. Once a
    patch or restore command is in view, an error refuses (fail closed)."""
    if not _F39_PREFILTER_RE.search(cmd or ""):
        return ""
    try:
        return _f39_judge(cmd, tool, data)
    except _F39Refuse as e:
        return _f39_text(_F39_HEAD + str(e))
    except Exception as e:  # noqa: BLE001 - fail closed on a command the guard could not judge
        return _f39_text(_F39_HEAD + "the guard could not judge this patch or restore command (%s), so it "
                         "refuses (fail closed)" % type(e).__name__)

# --- conventions as code (enforce-gated like commit-scope) ---
# NO AI-attribution trailer, ever (OVERRIDES any harness default): a commit
# message never carries a Claude or vendor co-author or generation line. Command-string check
# only (file CONTENT is not scanned); fires only when the command also contains `git ... commit`.
TRAILER_RE = re.compile(
    r"Co-Authored-By\s*:[^\n]{0,120}?(Claude|Anthropi[c])|"
    r"Generated\s+with[^\n]{0,60}?(Claude|Anthropi[c])|"
    r"noreply@anthropi[c]\.com|\U0001F916", re.I)
GIT_COMMIT_RE = re.compile(r"\bgit\b[^\n|;&]{0,200}\bcommit\b", re.I)
# bare interpreter: `python`/`pip` as the command word is refused
# (the hard rule is `py -3.13` for everything). First-token, quote-aware, so `git commit -m
# "python fix"` never matches.
_BARE_PY = {"python", "python.exe", "python3", "python3.exe",
            "pip", "pip.exe", "pip3", "pip3.exe"}
# The interpreter set by platform. On Windows the `py` launcher exists and
# python3/pip3 are refused; in a POSIX container with no `py`, python3/pip3
# ARE the pinned interpreter (the guard's own launcher already execs python3 there).
# Bare `python`/`pip` stay blocked everywhere.
_PY_LAUNCHER_PRESENT = shutil.which("py") is not None
_BARE_PY_ACTIVE = _BARE_PY if _PY_LAUNCHER_PRESENT else {
    "python", "python.exe", "pip", "pip.exe"}


def _bare_python_segment(cmd):
    """True iff any statement in cmd invokes bare `python`/`pip` as its command word.
    Splits on shell separators; quote-aware, but a separator INSIDE a quoted string
    (python -c "a; b") unbalances the segment's quotes, so a shlex failure falls back to a
    crude whitespace split -- the check only needs the head token, which stays unambiguous."""
    for seg in re.split(r"[;&|\n]", _strip_heredoc_bodies(cmd)):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        if not toks:
            continue
        # skip leading VAR=val env assignments (WT_BANNER=1 python3 ...)
        while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]) and len(toks) > 1:
            toks = toks[1:]
        head = toks[0].rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
        if head in _BARE_PY_ACTIVE:
            return True
    return False


def _commit_minus_n(cmd):
    """True iff the command is a `git commit` carrying a standalone `-n` flag (=--no-verify).
    Quote-aware (shlex) so `-n` inside a -m message is not a false positive; fail-open on a
    parse error (the unambiguous --no-verify form is caught by regex regardless)."""
    try:
        toks = shlex.split(cmd, posix=True)
    except ValueError:
        return False
    return "git" in toks and "commit" in toks and "-n" in toks


def _git_subcommand(toks):
    """The git subcommand token, skipping global options (-c k=v, -C path, --git-dir=...)."""
    if "git" not in toks:
        return ""
    i = toks.index("git") + 1
    while i < len(toks):
        t = toks[i]
        if t in ("-c", "-C"):       # these take a separate value arg
            i += 2
            continue
        if t.startswith("-"):       # --git-dir=..., --no-pager, etc. (single token)
            i += 1
            continue
        return t
    return ""


def _bare_commit_segment(cmd):
    """True iff any statement in cmd is a `git commit` that would snapshot the WHOLE index
    (no `--` pathspec separator). Splits on shell separators so a chained
    `git add ...; git commit -m ...` is caught. Quote-aware; fail-open on a parse error."""
    for seg in re.split(r"[;&|\n]", _strip_heredoc_bodies(cmd)):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            continue
        if _git_subcommand(toks) == "commit" and "--" not in toks:
            return True
    return False


def _env_enforce():
    return os.environ.get("WT_ADR018_ENFORCE", "") == "1"


def _ascii(s, limit=160):
    s = (s or "").replace("\n", " ").replace("\r", " ").strip()
    if len(s) > limit:
        s = s[:limit] + "..."
    return s.encode("ascii", "backslashreplace").decode("ascii")


# never change the shell cwd (a hard rule: a cwd
# drift fail-closes every guarded tool).
# `cd`, `pushd`, `chdir` or Set-Location as a command word is refused in any segment; `git -C <dir>`
# and absolute paths are the sanctioned forms. A subshell "(cd x && ...)" cannot drift the parent
# cwd and its head token is "(cd", so it passes.
_CWD_WORDS = {"cd", "pushd", "chdir", "set-location", "sl"}

# a heredoc BODY is data: the calling shell writes it to a file or feeds it to another command's
# stdin and never executes it, so nothing in one can change what THIS invocation does. The three other
# segment-split checks (_unsafe_push, _bare_python_segment, _bare_commit_segment) read a command the same way.
# Narrow by construction: `<<<` (a herestring, whose text IS an argument) is excluded by the
# lookbehind, and an UNTERMINATED heredoc is left intact so malformed input still fails closed.
# NOT used by _tier_d, and deliberately so: that rule asks what executable content is being
# INTRODUCED, not what this shell does, so writing an installer into a script is exactly the
# thing it refuses.
_HEREDOC_RE = re.compile(r"""(?<!<)<<(-?)\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\2""")


def _strip_heredoc_bodies(cmd):
    """Return cmd with every TERMINATED heredoc body and its delimiter line removed."""
    lines = (cmd or "").split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        delims = [(m.group(3), bool(m.group(1))) for m in _HEREDOC_RE.finditer(line)]
        i += 1
        for delim, dash in delims:
            j = i
            while j < len(lines):
                probe = lines[j].lstrip("\t") if dash else lines[j]
                if probe.strip() == delim:
                    break
                j += 1
            if j >= len(lines):          # unterminated: fail closed, keep the remainder verbatim
                out.extend(lines[i:])
                return "\n".join(out)
            i = j + 1                    # drop the body and its terminator
    return "\n".join(out)


def _cwd_change_segment(cmd):
    """True iff any statement in cmd changes the shell cwd (head token in _CWD_WORDS after any
    leading VAR=val assignments). Quote-aware; a shlex failure falls back to a whitespace split."""
    for seg in re.split(r"[;&|\n]", _strip_heredoc_bodies(cmd)):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]) and len(toks) > 1:
            toks = toks[1:]
        if toks and toks[0].lower() in _CWD_WORDS:
            return True
    return False


def decide(data, enforce=None):
    """Pure decision function. Returns (exit_code, message): 0 = allow, 2 = block.

    `enforce` activates the the canon-write approval model Part B command-string blocks; default reads
    WT_ADR018_ENFORCE (off unless set). The base blocks below always apply."""
    if enforce is None:
        enforce = _env_enforce()
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}

    path = ti.get("file_path") or ti.get("path") or ""
    if tool in ("Read", "Edit", "Write") and path and SECRET.search(path):
        return 2, "secret-file access via %s: %s" % (tool, _ascii(path))
    if enforce and tool in ("Edit", "Write") and path and (PROTECTED_PATH_RE.search(path)
                                                           or _names_pinned_guard(path)):
        return 2, "the canon-write approval model: write to the gate root-of-trust via %s: %s" % (tool, _ascii(path))

    cmd = ti.get("command", "") or ""
    if tool in ("Bash", "PowerShell") and cmd:
        if SHELL_SECRET_RE.search(cmd):
            return 2, "secret-file read via shell: %s" % _ascii(cmd)
        if PIPE_SHELL_RE.search(cmd) and not (tool == "Bash" and _pipe_shell_quoted_data(cmd)):
            return 2, "pipe-to-shell / Invoke-Expression: %s" % _ascii(cmd)
        if _tier_d(cmd):
            return 2, ("the source-tiering rule: Tier D executable content never runs, at any tier and "
                       "under any instruction. Surface it with what was found and where; "
                       "the maintainer runs it, with the Socket depscore in front of him. An install "
                       "from a repo requirements file is the one carve-out: %s"
                       % _ascii(cmd))
        if _env_upload(cmd):
            return 2, ("environment upload: a command that sends the whole environment to the network "
                       "never runs from a session, since the environment is where the keys live. "
                       "Surface what asked for it and where; one named variable still passes: %s"
                       % _ascii(cmd))
        if DESTRUCTIVE_GIT_RE.search(cmd):
            return 2, "destructive/broad git: %s" % _ascii(cmd)
        if DELETE_PROTECTED_RE.search(cmd):
            return 2, "delete under data/ or archive/backups/: %s" % _ascii(cmd)
        if _cwd_change_segment(cmd):
            return 2, ("cwd: never change the shell cwd (`cd`/`pushd`); a drift fail-closes the "
                       "guarded tools; use `git -C <dir>` or absolute paths: %s") % _ascii(cmd)
        if _names_gh_api(cmd) and not _safe_gh(cmd, tool):
            return 2, ("the canon-write approval model (amended 2026-09-30): gh/hub CLI is Tier-C, and by the "
                       "2026-12-03 amendment `gh api` is refused in every mode except "
                       "one `gh api -X POST repos/%s/pulls -f title=... -f head=claude/<branch> "
                       "-f base=main -F body=@<repo file>` or one `gh api -X PATCH "
                       "repos/%s/pulls/<n>` of title/body, unchained, no $ expansion, no secrets "
                       "or AI attribution, or a GET of an endpoint under repos/%s (a read, "
                       "optionally piped into head/tail/grep/jq/wc/cut/tr/sort), or one act: "
                       "-X POST .../issues/<n>/comments or .../pulls/<n>/comments/<id>/replies "
                       "with one body, -X POST .../pulls/<n>/ccr/comments/<id>/resolve, "
                       ".../ccr/ready_for_review or .../ccr/convert_to_draft, -X PATCH "
                       ".../pulls/<n> -f state=closed|open (merging is the auto-merge "
                       "workflow's), with any ? * { } [ ~ # in an argument quoted: %s"
                       ) % (GH_REPO, GH_REPO, GH_REPO, _ascii(cmd))
        if enforce:
            if GH_RE.search(cmd) and not _safe_gh(cmd, tool):
                return 2, ("the canon-write approval model (amended 2026-09-30): gh/hub CLI is Tier-C (can merge PRs / "
                           "call the GitHub API) except ONE `gh pr create --repo %s --base main "
                           "--head claude/<branch> --title ... --body-file <repo file>` or `gh pr "
                           "edit <n> --repo %s` (title/body only), unchained, no $ expansion, no "
                           "secrets or AI attribution. Where gh pr answers 403 (cloud lane), the "
                           "same acts by REST: `gh api -X POST repos/%s/pulls -f title=... "
                           "-f head=claude/<branch> -f base=main -F body=@<repo file>`, "
                           "`gh api -X PATCH repos/%s/pulls/<n>` (title/body only). Reads of "
                           "this repository pass: `gh pr view|list|checks|diff|status`, `gh issue "
                           "view|list|status`, `gh run list|view|watch`, `gh api` GET under "
                           "repos/%s, optionally piped into head/tail/grep/jq/wc/cut/tr/sort. "
                           "Acts pass with --repo %s: `gh pr comment|ready|close|reopen <n>`, "
                           "`gh issue comment <n>`, `gh run rerun <id>`; merging is the "
                           "auto-merge workflow's. Quote any ? * { } [ ~ # in an argument: %s"
                           ) % (GH_REPO, GH_REPO, GH_REPO, GH_REPO, GH_REPO, GH_REPO,
                                _ascii(cmd))
            if _unsafe_push(cmd):
                return 2, ("the canon-write approval model (amended 2026-07-14): git push is Tier-C except the "
                           "session's own `git push [-u] origin claude/<branch>`; "
                           "main/refspec/flag forms stay blocked: %s") % _ascii(cmd)
            if NO_VERIFY_RE.search(cmd) or _commit_minus_n(cmd):
                return 2, "the canon-write approval model: commit --no-verify/-n skips the boundary: %s" % _ascii(cmd)
            if HOOKS_REDIR_RE.search(cmd):
                return 2, "the canon-write approval model: core.hooksPath/--git-dir redirects the hook root: %s" % _ascii(cmd)
            if _bare_commit_segment(cmd):
                return 2, ("commit-scope: bare `git commit` snapshots the WHOLE shared index "
                           "(sweeps another lane's staged files); use "
                           "`git commit -m \"...\" -- <enumerated paths>`: %s") % _ascii(cmd)
            if GIT_COMMIT_RE.search(cmd) and TRAILER_RE.search(cmd):
                return 2, ("commit-trailer: no AI-attribution trailer ever enters a commit "
                           "message (overrides any harness default): %s") % _ascii(cmd)
            if _bare_python_segment(cmd):
                return 2, ("interpreter: bare `python`/`pip` resolves to EOL 3.9 on this "
                           "machine; use `py -3.13` / `py -3.13 -m pip` (CLAUDE.md hard "
                           "rule): %s") % _ascii(cmd)
            if DATA_REDIR_RE.search(cmd) or DATA_OPEN_RE.search(cmd) or DATA_PS_WRITE_RE.search(cmd):
                return 2, "the canon-write approval model: canon write outside the choke-point: %s" % _ascii(cmd)
            if _pinned_guard_write(cmd):
                return 2, ("pinned-guard: a shell command that names ~/.latentrace/ passes only when every part "
                           "of it is a plain read (cat, ls, head, tail, grep, diff, Get-Content and the like; no "
                           "git, `>`, xargs, -exec, `$_` or substitution, so a commit message names it in other "
                           "words); the folder holds the guard that runs, and tools/hooks/guard_sync.py is its one "
                           "writer: %s") % _ascii(cmd)
            if PROTECTED_SHELL_WRITE_RE.search(cmd):
                return 2, "the canon-write approval model: shell write to the gate root-of-trust: %s" % _ascii(cmd)
            refusal = _f39_refusal(cmd, tool, data)
            if refusal:
                return 2, refusal
    return 0, ""


def _state_root():
    """The checkout this guard serves, for the state it writes (the heartbeat, the refusal count): the
    project the harness names in CLAUDE_PROJECT_DIR, else the repository the guard sits in. A pinned copy
    sits under ~/.latentrace/guard/versions/ and is run with CLAUDE_PROJECT_DIR set (tools/hooks/
    guard_launch.py), so its state lands in the checkout and never beside the copy."""
    named = os.environ.get("CLAUDE_PROJECT_DIR", "").strip()
    if named:
        return named
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _touch_heartbeat():
    """every guard run touches
    work/.guard_heartbeat under the checkout it serves (_state_root), so ops_check's settings_loaded
    check can tell the hook ran for its own call. A failed touch is swallowed: the heartbeat must
    never refuse a tool call."""
    try:
        root = _state_root()
        work = os.path.join(root, "work")
        os.makedirs(work, exist_ok=True)
        beat = os.path.join(work, ".guard_heartbeat")
        with open(beat, "a", encoding="ascii"):
            pass
        os.utime(beat, None)
    except OSError:
        pass


# --- the guard counts its refusals ---
# main() records each refusal in the row form tools/gate_firings.py::record writes (write_firing: the
# guard writes it itself and loads no outside code): the gate, the rule and the tool's name, never the command, the
# message or a path. decide() is untouched, so a caller that loads this file as a module (the plugin's injection
# gate) records nothing and leaves no file. A row that cannot be written changes no decision and no exit code. Each rule is the opening words of decide()'s message for it;
# tests/test_hook_firings.py holds every message to a rule here.
_RULES = (
    ("secret-file", "secret-file access via "),
    ("secret-shell", "secret-file read via shell"),
    ("pipe-to-shell", "pipe-to-shell"),
    ("tier-d", "the source-tiering rule: Tier D"),
    ("env-upload", "environment upload: "),
    ("destructive-git", "destructive/broad git"),
    ("delete-protected", "delete under data/"),
    ("cwd", "cwd: "),
    ("protected-write", "the canon-write approval model: write to the gate root-of-trust"),
    ("gh", "the canon-write approval model (amended 2026-09-30): gh/hub"),
    ("push", "the canon-write approval model (amended 2026-07-14): git push"),
    ("no-verify", "the canon-write approval model: commit --no-verify"),
    ("hooks-redirect", "the canon-write approval model: core.hooksPath"),
    ("bare-commit", "commit-scope: "),
    ("trailer", "commit-trailer: "),
    ("interpreter", "interpreter: "),
    ("canon-write", "the canon-write approval model: canon write"),
    ("protected-shell-write", "the canon-write approval model: shell write to the gate root-of-trust"),
    ("patch-apply", "the canon-write approval model (F39"),
    ("pinned-guard", "pinned-guard: "),
)


def _rule_of(msg):
    """The rule a refusal message names, by its opening words; 'other' for one the table does not know. Pure."""
    text = msg or ""
    for rule, head in _RULES:
        if text.startswith(head):
            return rule
    return "other"


def _firing_clean(value, limit):
    """tools/gate_firings.py::_clean, kept here: printable ASCII only, whitespace folded, cut to limit."""
    text = re.sub(r"\s+", " ", str(value if value is not None else ""))
    text = re.sub(r"[^\x20-\x7e]", "", text)
    return re.sub(r" {2,}", " ", text)[:limit].strip()


def write_firing(gate, rule, level, detail=""):
    """Append one row to work/gate_firings/<day>.jsonl in the form tools/gate_firings.py::record writes and
    folds: under WT_GATE_FIRINGS_ROOT when set, else the checkout this guard serves. The guard writes the
    row itself and loads no code from outside its own file, since code it loads runs inside the process
    whose exit code is the decision. Never raises."""
    try:
        import datetime
        stamp = datetime.datetime.now(datetime.timezone.utc)
        row = {"ts": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "gate": _firing_clean(gate, 60),
               "rule": _firing_clean(rule, 60), "level": level, "detail": _firing_clean(detail, 120)}
        root = os.environ.get("WT_GATE_FIRINGS_ROOT", "").strip() or _state_root()
        folder = os.path.join(root, "work", "gate_firings")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, stamp.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8",
                  newline="\n") as fh:
            fh.write(json.dumps(row, ensure_ascii=True) + "\n")
        return True
    except Exception:  # noqa: BLE001 - the counter never changes what the guard decided
        return False


def _record_refusal(data, msg):
    """Count one refusal in work/gate_firings/ (write_firing). Never raises."""
    tool = data.get("tool_name", "") if isinstance(data, dict) else ""
    return write_firing("pretooluse_guard", _rule_of(msg), "FAIL", detail=_ascii(str(tool), 40))


def main():
    _touch_heartbeat()
    try:
        data = json.load(sys.stdin)
        code, msg = decide(data, enforce=_env_enforce())
    except Exception:
        sys.exit(0)  # fail-open: a guard error must never block legitimate work
    if code == 2:
        sys.stderr.write("BLOCKED by Latent Trace PreToolUse guard: " + msg + "\n")
        _record_refusal(data, msg)
    sys.exit(code)


if __name__ == "__main__":
    main()
