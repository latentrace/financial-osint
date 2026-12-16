#!/usr/bin/env python3
"""Apply the Block-3 permission DENY rules to the tracked .claude/settings.json
(the shared, both-lanes harness config). Deterministic backstop under the prose
gates; see an earlier harness-hardening proposal.

Run BY the maintainer (harness security config is the maintainer-applied, not agent-applied). Dry-run by
default; --apply writes (a .bak is made first). Idempotent. Preserves enabledPlugins
and any other existing keys; only sets permissions.deny. Does NOT wire the PreToolUse
hook (that needs a per-lane interpreter check first - see the proposal doc).

  py -3.13 tools/security/apply_deny_rules.py            # preview (dry-run)
  py -3.13 tools/security/apply_deny_rules.py --apply    # write (.bak first)

Deny rules take effect on the NEXT session/restart. They are enforced by Claude Code,
not the model, so prompt injection cannot talk them out of firing. The canonical
deny on Edit/Write(data/*.csv) blocks the agent's DIRECT tool-writes only; the gated
Python apply scripts (run via Bash) write canonical and are unaffected. ASCII-only
output (Windows cp1252).

Revert before commit: git checkout .claude/settings.json
Future tuning: re-run this script, or edit settings.json by hand.
"""
import json
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
SETTINGS = ROOT / ".claude" / "settings.json"

DENY_RULES = [
    # secrets
    "Read(.env)", "Read(.env.*)", "Read(**/.env)", "Read(**/.env.*)",
    "Read(**/id_rsa*)", "Read(**/*.pem)", "Read(**/*.key)", "Read(**/credentials*)",
    # canonical CSVs: block the agent's DIRECT tool-writes (gated Python apply
    # scripts run via Bash and are NOT affected, so the mutation gate still works)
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


def main():
    apply = "--apply" in sys.argv[1:]
    data = json.loads(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.exists() else {}

    current = data.get("permissions", {}).get("deny", [])
    if current == DENY_RULES:
        print("Already applied (%d deny rules present). No change." % len(DENY_RULES))
        return

    print("Target: %s" % SETTINGS)
    print("Will set permissions.deny to %d rules:" % len(DENY_RULES))
    for r in DENY_RULES:
        print("  - %s" % r)
    if current:
        print("(replacing %d existing deny rule(s))" % len(current))

    if not apply:
        print("")
        print("DRY-RUN. Re-run with --apply to write (a .bak is made first).")
        print("Takes effect on the NEXT session/restart. The PreToolUse hook is NOT")
        print("wired by this script (needs a per-lane interpreter check first).")
        return

    bak = SETTINGS.parent / (SETTINGS.name + ".bak")
    if SETTINGS.exists():
        bak.write_text(SETTINGS.read_text(encoding="utf-8"), encoding="utf-8")
    data.setdefault("permissions", {})["deny"] = DENY_RULES
    SETTINGS.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("")
    print("APPLIED (%d deny rules). Backup: %s" % (len(DENY_RULES), bak))
    print("RESTART the session for the deny rules to take effect.")


if __name__ == "__main__":
    main()
