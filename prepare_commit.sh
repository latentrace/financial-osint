#!/usr/bin/env bash
# prepare_commit.sh - stage AND pathspec-commit a SCOPED set of paths, ATOMICALLY.
# Runs from the maintainer's terminal (where git works), never the sandbox.
#
# Why atomic: the terminal and Cowork lanes share ONE git index; a bare
# `git commit` commits the WHOLE index, so leaving files staged-and-waiting lets a
# concurrent terminal job or the harness auto-commit sweep them under the wrong message.
# Staging + committing BY PATHSPEC
# in one run keeps the shared index clean: nothing lingers staged, only the named paths
# land. Pathspec drops any file you forget to enumerate, so list EVERY file this commit
# owns. Refuses -A / "." (CRLF/LF phantom churn across data/*.csv).
#
# Usage:  bash prepare_commit.sh -m "message" docs/ COWORK_INSTRUCTIONS.md
#         bash prepare_commit.sh -p docs/ X.md            # preview the diff, commit nothing
set -euo pipefail

MSG=""
PREVIEW=0
while getopts ":m:p" opt; do
  case "$opt" in
    m) MSG="$OPTARG" ;;
    p) PREVIEW=1 ;;
    *) echo "usage: bash prepare_commit.sh -m \"message\" <paths>  (or -p <paths> to preview)" >&2; exit 2 ;;
  esac
done
shift $((OPTIND - 1))

if [ "$#" -eq 0 ]; then
  echo "refusing: name the paths, e.g.  bash prepare_commit.sh -m \"msg\" docs/ COWORK_INSTRUCTIONS.md" >&2
  exit 2
fi
for a in "$@"; do
  case "$a" in
    -A|--all|.|:/|"*")
      echo "refusing '$a': scope the paths (CRLF/LF phantom churn + concurrent canonical edits). Name explicit paths." >&2
      exit 2 ;;
  esac
done

if [ "$PREVIEW" -eq 1 ]; then
  git diff -- "$@"
  exit 0
fi
if [ -z "$MSG" ]; then
  echo 'refusing: -m "message" is required (atomic pathspec commit). For a no-commit review use -p.' >&2
  exit 2
fi

echo "staging + committing BY PATHSPEC (only these paths land):"
printf '  %s\n' "$@"
git add -- "$@"
echo
echo "about to commit:"
git diff --cached --stat -- "$@"
if ! git commit -m "$MSG" -- "$@"; then
  echo "commit failed -- unstaging the named paths to keep the shared index clean" >&2
  git restore --staged -- "$@"
  exit 1
fi
echo
echo "committed (pathspec-scoped; the shared index is left clean)."
