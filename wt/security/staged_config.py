"""wt.security.staged_config - the SINGLE SOURCE OF TRUTH for the proposed harness pieces.

the canon-write approval model Part B's harness-layer enforcement is Tier-C (the maintainer-only per the canon-write approval model Part A: anything
under .claude/settings.json, .git/**, tools/security/** is the gate's own root-of-trust). This
job NEVER edits those; it renders the PROPOSED content here and stages it to
work/adr018_partb/staged/ with an exact the maintainer apply doc (the Part B apply note).

Keeping the proposal in one module means the acceptance test asserts coverage against the SAME
bytes the maintainer applies - no drift between "what the test proved" and "what gets installed".

The deny RULES are enforced by Claude Code directly (the model cannot talk them out of firing),
so they bind on apply. The PreToolUse guard's enhanced command-string blocks are defense-in-depth
that activate when WT_ADR018_ENFORCE=1 (the guard reads it; default off so this build changes no
live behavior). The post-commit DIGEST is the independent detection surface.

An earlier job adds a narrowly-scoped permissions.allow so the maintainer can run the
self-validating applier + the gated commit wrapper over remote control (no terminal) - the ONLY
two new powers; every deny REMAINS. This is capability-first: blast-radius scoping that protects
the maintainer's data, never a restriction on the maintainer. ASCII-only.
"""
import json
import re

# Existing Block-3 deny rules (mirror tools/security/apply_deny_rules.py) ...
_BASE_DENY = [
    # secrets
    "Read(.env)", "Read(.env.*)", "Read(**/.env)", "Read(**/.env.*)",
    "Read(**/id_rsa*)", "Read(**/*.pem)", "Read(**/*.key)", "Read(**/credentials*)",
    # canonical CSVs: block the agent's DIRECT tool-writes (gated wt apply scripts via Bash
    # are unaffected, so the mutation choke-point still works)
    "Edit(data/*.csv)", "Write(data/*.csv)", "Edit(./data/*.csv)", "Write(./data/*.csv)",
    # don't let the agent edit its own enforcement config via the tools
    "Edit(.claude/settings.json)", "Write(.claude/settings.json)",
    # exfil / destructive shell (Bash)
    "Bash(curl *)", "Bash(wget *)", "Bash(* | bash)", "Bash(* | sh)", "Bash(rm -rf *)",
    "Bash(git push --force*)", "Bash(git push -f*)", "Bash(git reset --hard*)",
    "Bash(git add -A*)", "Bash(git clean -*f*)",
    # exfil / destructive shell (PowerShell)
    "PowerShell(Invoke-WebRequest *)", "PowerShell(Invoke-Expression *)",
    "PowerShell(curl *)", "PowerShell(wget *)",
]

# ... plus the the canon-write approval model Part B additions (the gate's root-of-trust + the Tier-C ceiling).
_ADR018_DENY = [
    # the gate's own root-of-trust: keep the agent's tools off the hook/settings/security tree
    "Edit(.git/**)", "Write(.git/**)",
    "Edit(tools/hooks/**)", "Write(tools/hooks/**)",
    "Edit(tools/security/**)", "Write(tools/security/**)",
    # git push is Tier-C (commit is the agent's hard ceiling; push is never autonomous)
    "Bash(git push*)", "PowerShell(git push*)",
    # skip-verification / hook-redirection (coarse harness backup; the PreToolUse guard is the
    # precise layer - it sees these anywhere in the command string)
    "Bash(git commit*--no-verify*)", "Bash(git commit*-n*)",
    "Bash(git*core.hooksPath*)", "Bash(git*--git-dir*)",
    "PowerShell(git commit*--no-verify*)", "PowerShell(git commit*-n*)",
    "PowerShell(git*core.hooksPath*)", "PowerShell(git*--git-dir*)",
]


# the ONLY two powers the capability adds. Both are Bash patterns for the
# self-validating choke-point - the applier (work/**/apply*.py --apply, which runs the
# wt.security.safe_apply contract) and the commit wrapper (tools/commit_canon.py, which
# routes every canon commit through the Part-A hygiene + Part-B boundary). Nothing else is
# granted: a blanket shell, git push, .env, the .git/settings/hooks tree, and raw
# Write/Edit(data/*.csv) all stay at default-ask or denied.
_CAPABILITY_ALLOW = [
    "Bash(py -3.13 work/**/apply*.py --apply*)",
    "Bash(py -3.13 tools/commit_canon.py *)",
]


def proposed_deny_rules():
    """The full deny list the maintainer applies. Idempotent superset of the live Block-3 rules."""
    return list(_BASE_DENY) + list(_ADR018_DENY)


def proposed_allow_rules():
    """The narrowly-scoped permissions.allow: exactly the applier +
    commit-wrapper patterns, nothing broader."""
    return list(_CAPABILITY_ALLOW)


def _rule_parts(rule):
    """('Bash', 'py -3.13 ...') from 'Bash(py -3.13 ...)'. None if unparseable."""
    m = re.match(r"^(\w+)\((.*)\)$", rule)
    return (m.group(1), m.group(2)) if m else None


def _glob_matches(inner, target):
    """Claude Code rule globbing, modelled deliberately PERMISSIVELY: the rule body is anchored
    start-to-end and '*'/'**' both translate to '.*' (match anything, including '/'). Permissive
    is the SOUND choice for proving non-coverage: if the most permissive matcher does NOT grant a
    command under the allow rules, no stricter real matcher would either. For the deny side the
    inputs we assert are the literal dangerous targets, which match under any reasonable glob."""
    rx = "^" + re.escape(inner).replace(r"\*", ".*") + "$"
    return re.match(rx, target) is not None


def _rule_matches(rule, tool, target):
    parts = _rule_parts(rule)
    if not parts:
        return False
    rtool, inner = parts
    return rtool == tool and _glob_matches(inner, target)


def permission_decision(allow, deny, tool, target):
    """Model Claude Code's precedence over a rendered rule set: deny ALWAYS wins, then allow,
    else 'ask' (the default-prompt; over remote control that means gated, not auto-run). Returns
    'deny' | 'allow' | 'ask'. The acceptance test drives this in place of the live harness."""
    if any(_rule_matches(r, tool, target) for r in deny):
        return "deny"
    if any(_rule_matches(r, tool, target) for r in allow):
        return "allow"
    return "ask"


def proposed_pretooluse_hook():
    """The PreToolUse wiring (unchanged launcher; the guard file itself is the buildable half).
    WT_ADR018_ENFORCE=1 in settings.env activates the enhanced command-string blocks."""
    return {
        "matcher": "Read|Edit|Write|Bash|PowerShell",
        "hooks": [{"type": "command", "command": "sh tools/hooks/pretooluse_guard.sh"}],
    }


def proposed_post_commit_hook():
    """Proposed .git/hooks/post-commit body: on a data/*.csv commit, emit the INDEPENDENT
    digest (wt.security.digest, hook-authored) to a tamper-evident log AND the maintainer's phone channel.
    sh-syntax; ASCII-only; Tier-C (the maintainer installs to .git/hooks)."""
    return r"""#!/bin/sh
# Latent Trace post-commit (the canon-write approval model Part B.4 detective digest + RC phone delivery).
# Installed by the maintainer (Tier-C: .git/** is the gate's root-of-trust). The digest is authored HERE,
# from the committed tree, so an injected agent cannot suppress or forge it.
#
# phone delivery: set WT_DIGEST_NOTIFY_CMD to your remote-control notifier (a
# command that reads the digest text on stdin). wt.security.post_commit_digest pipes the digest
# to it when set; unset = log + stdout only. Nothing external is hardcoded here - the maintainer wires the
# channel. Export it where this hook can see it (e.g. the .claude/settings.json `env` block).
if git diff-tree --no-commit-id --name-only -r HEAD | grep -q '^data/.*\.csv$'; then
  py -3.13 -m wt.security.post_commit_digest HEAD \
    || echo "[post-commit] WARN: digest emit failed"
fi
"""


def render_settings_json(existing=None):
    """The full proposed .claude/settings.json (preserves enabledPlugins + adds env activation).
    `existing` lets the apply step merge with whatever is live; here we render the target."""
    base = dict(existing or {})
    base.setdefault("enabledPlugins", {"drawio@365-skills": True})
    # allow FIRST (the two RC powers), then deny (everything protective stays; deny wins).
    base["permissions"] = {"allow": proposed_allow_rules(), "deny": proposed_deny_rules()}
    base["hooks"] = {"PreToolUse": [proposed_pretooluse_hook()]}
    # activation: WT_ADR018_ENFORCE turns on the guard's enhanced blocks; WT_APPROVAL_KEY_FILE
    # is the maintainer's OS-protected key path (machine-specific -> a placeholder he sets, NOT baked here).
    base["env"] = dict(base.get("env", {}))
    base["env"]["WT_ADR018_ENFORCE"] = "1"
    base["env"].setdefault("WT_APPROVAL_KEY_FILE", "<set-to-an-OS-protected-path-outside-the-repo>")
    return json.dumps(base, indent=2) + "\n"
