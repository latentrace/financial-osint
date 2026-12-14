#requires -version 5
<#
  prepare_commit.ps1 - stage AND pathspec-commit a SCOPED set of paths, ATOMICALLY.
  Runs from the maintainer's PowerShell terminal (where git works), never the sandbox.

  Why atomic: the terminal and Cowork lanes share ONE git index. A bare
  `git commit` commits the WHOLE index, so leaving files staged-and-waiting lets a
  concurrent terminal job OR the harness auto-commit sweep them under the wrong message.
  Staging then committing BY
  PATHSPEC in the same run keeps the shared index clean: nothing lingers staged, and
  only the named paths land. Pathspec drops any file you forget to enumerate, so list
  EVERY file this commit owns. Refuses -A / "." (CRLF/LF phantom churn across data/*.csv).

  Usage:
    powershell -NoProfile -ExecutionPolicy Bypass -File .\prepare_commit.ps1 -m "message" docs/ COWORK_INSTRUCTIONS.md
    powershell -NoProfile -ExecutionPolicy Bypass -File .\prepare_commit.ps1 -Preview docs/ X.md   # show diff, commit nothing
#>
param(
  [Alias('m')][string]$Message,
  [switch]$Preview,
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Paths
)

if (-not $Paths -or $Paths.Count -eq 0) {
  Write-Error 'refusing: name the paths, e.g.  .\prepare_commit.ps1 -m "msg" docs/ COWORK_INSTRUCTIONS.md'
  exit 2
}
foreach ($p in $Paths) {
  if ($p -in @('-A', '--all', '.', ':/', '*')) {
    Write-Error "refusing '$p': scope the paths (CRLF/LF phantom churn + concurrent canonical edits). Name explicit paths."
    exit 2
  }
}

if ($Preview) {
  git diff -- @Paths
  exit 0
}

if (-not $Message) {
  Write-Error 'refusing: -m "message" is required (atomic pathspec commit). For a no-commit review use -Preview.'
  exit 2
}
# old-usage guard: a commit message is never an existing path (catches the
# `prepare_commit.ps1 docs/ X.md` form that would bind a path to -Message)
if (Test-Path -LiteralPath $Message) {
  Write-Error "refusing: -m value '$Message' is an existing path -- did you forget -m? Usage:  prepare_commit.ps1 -m ""message"" <paths>"
  exit 2
}

Write-Host "staging + committing BY PATHSPEC (only these paths land):"
$Paths | ForEach-Object { Write-Host "  $_" }
git add -- @Paths
Write-Host ""
Write-Host "about to commit:"
git diff --cached --stat -- @Paths
git commit -m $Message -- @Paths
if ($LASTEXITCODE -ne 0) {
  Write-Warning "commit failed -- unstaging the named paths to keep the shared index clean"
  git restore --staged -- @Paths
  exit 1
}
Write-Host ""
Write-Host "committed (pathspec-scoped; the shared index is left clean)."
