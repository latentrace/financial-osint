#!/bin/sh
# Latent Trace remote-container parity setup (any hosted agent container; wired
# for Claude Code on the web via the environment's setup script).
# Wire via the web environment's setup script (Option A, recommended):
#   sh tools/remote_setup/setup_env.sh
# or a SessionStart hook (Option B, keyboard-only settings.json apply).
#
# Runs at session START, outside the PreToolUse guard's scope. python3 is the correct
# interpreter here: POSIX container, no `py` launcher.
#
# Installs EXACTLY the ratified pinned test manifest, requirements-test.txt
# (pins proven green on CI run #1 and
# reconciled here 2026-08-30 after an in-container green run: 1313 passed,
# 5 deselected, CPython 3.11.15). The old ad-hoc line ('pandas<3' pytest) is
# retired — the manifest carries the same <3 pandas constraint as an exact pin
# (2.3.3) plus the WHY. Add nothing else without the new-dependency vet.
#
# Then the ratified render set, requirements-render.txt: about 57 render tests skip without it, and a template
# regression sat on main for a week because no remote session or CI run had it.
# A failed render install warns and does not stop the session; the render tests
# then skip here as before, and CI (WT_REQUIRE_RENDER) still holds them.
set -e
REPO_DIR="${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"
MANIFEST="$REPO_DIR/requirements-test.txt"
# The lane commits under LT_LANE_NAME and LT_LANE_EMAIL when they are set, never as the container's AI default
# Before the deps no-op below, so it runs on every start; never fails the script.
python3 "$REPO_DIR/tools/remote_setup/lane_identity.py" --apply --repo "$REPO_DIR" || true
# A Projects cloud thread or a session over several repositories reads none of .claude/settings.json;
# an environment that sets WT_USER_SETTINGS=1 gets its deny rules, hooks and env as user settings
# A failed render warns and never stops the start.
# It runs before the pinned guard below, which merges its own block into the file this writes and keeps the
# render's sidecar in step.
if [ "${WT_USER_SETTINGS:-}" = "1" ]; then
  python3 "$REPO_DIR/tools/remote_setup/user_settings.py" --repo "$REPO_DIR" --write \
    || echo "remote_setup: WARN user settings not written; this surface runs without the repo's deny rules and hooks" >&2
fi
# The pinned guard.
# The sync that installs it comes from GitHub's main and never from this clone: fetched into a fresh bare
# repository and run from a temporary file, it installs main's pinned set into ~/.latentrace/guard/, serves this
# clone, and writes main's hook block into the container's user settings. In step 1 a failure only warns, and the
# session runs the tracked hooks as before. The two lines below are premises B10 and B5, read in every container.
echo "remote_setup: B10 CLAUDE_PROJECT_DIR=${CLAUDE_PROJECT_DIR:-<unset>} clone=$REPO_DIR"
# Over an installed copy (a persistent home), the installed guard_sync.py runs and nothing is fetched, so a
# ~/.gitconfig a session wrote cannot choose the code that runs here.
GUARD_HOME="$HOME/.latentrace/guard"
GUARD_SHA="$(cat "$GUARD_HOME/current" 2>/dev/null || true)"
GUARD_TMP="$(mktemp -d)"
if [ -n "$GUARD_SHA" ] && [ -f "$GUARD_HOME/versions/$GUARD_SHA/tools/hooks/guard_sync.py" ]; then
  python3 -I -S "$GUARD_HOME/versions/$GUARD_SHA/tools/hooks/guard_sync.py" --bootstrap --container \
      --project "$(cd "$REPO_DIR" && pwd)" \
    || echo "remote_setup: WARN the installed guard's block was not merged again; the tracked hooks still run" >&2
elif git init -q --bare "$GUARD_TMP/r.git" \
   && git -C "$GUARD_TMP/r.git" fetch -q --no-tags --depth 1 --filter=blob:none \
        https://github.com/latentrace/financial-osint.git +refs/heads/main:refs/heads/main \
   && git -C "$GUARD_TMP/r.git" show refs/heads/main:tools/hooks/guard_sync.py > "$GUARD_TMP/guard_sync.py"; then
  echo "remote_setup: B5 main reachable at $(git -C "$GUARD_TMP/r.git" rev-parse refs/heads/main)"
  python3 -I -S "$GUARD_TMP/guard_sync.py" --bootstrap --container --project "$(cd "$REPO_DIR" && pwd)" \
    || echo "remote_setup: WARN the pinned guard was not installed; the tracked hooks still run" >&2
else
  echo "remote_setup: WARN B5 main or its guard_sync.py not reachable; the tracked hooks still run" >&2
fi
rm -rf "$GUARD_TMP"
RENDER="$REPO_DIR/requirements-render.txt"
# The installs are skipped only when every pin is installed at its version (pins.py). The old test was whether the packages imported, and the cloud image's own pandas
# 3.0.5 and numpy 2.5.3 imported, so the 2.3.3 and 2.2.6 pins never installed and four tests failed
# in every cloud session.
PINS="$REPO_DIR/tools/remote_setup/pins.py"
# After an install, a manifest whose pins still drift gets one more install.
# pip reads one copy of each package, the first on sys.path, and uninstalls only that copy. The cloud
# image holds requests and its dependencies twice, in the user site and in /usr/local, so the install
# of 2026-11-19 removed the user-site certifi, wrote 2026.10.23 over the /usr/local files and left that
# copy's 2026.10.18 record beside the new one, where pins.py and pip read it first. The second install
# removes the stale record. Returns non-zero when the pins still drift.
reach_pins() {
  python3 "$PINS" "$1" >/dev/null && return 0
  python3 -m pip install --quiet -r "$1" || return 1
  python3 "$PINS" "$1"
}
if python3 "$PINS" "$MANIFEST"; then
  echo "remote_setup: suite deps already at their pins"
else
  if [ ! -f "$MANIFEST" ]; then
    echo "remote_setup: ERROR — $MANIFEST not found; refusing to install unpinned" >&2
    exit 1
  fi
  python3 -m pip install --quiet -r "$MANIFEST"
  if reach_pins "$MANIFEST"; then
    echo "remote_setup: suite deps OK (pinned manifest)"
  else
    echo "remote_setup: WARN suite pins still drift after a second install" >&2
  fi
fi
if [ -f "$RENDER" ] && python3 "$PINS" "$RENDER"; then
  echo "remote_setup: render deps already at their pins"
elif [ -f "$RENDER" ]; then
  if python3 -m pip install --quiet -r "$RENDER" && reach_pins "$RENDER"; then
    echo "remote_setup: render deps OK (pinned render set)"
  else
    echo "remote_setup: WARN render deps not at their pins; the render tests may skip" >&2
  fi
fi
