# Task Scheduler's entry point for the workstation refresh (ADR 217).
#
#   scripts\run_ws_refresh.ps1
#
# Starts `cscan ws-refresh run`, which decides for itself whether to start,
# resume, wait or exit. Its own log is reports\ws_refresh\<date>.log; this
# wrapper keeps only the console output, in reports\ws_refresh\scheduler.log.
#
# Two Windows traps this avoids (CLAUDE.md): a native exe's stderr is
# terminating under $ErrorActionPreference = 'Stop', so the call runs under
# 'Continue', and Task Scheduler records success for a failed job unless the
# script exits with the job's code. The task now runs this under a headless
# conhost (no window), which loses that code anyway, so the last line below
# also logs it.

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$cscan = Join-Path $RepoRoot ".venv\Scripts\cscan.exe"
if (-not (Test-Path $cscan)) { Write-Error "no venv at $cscan -- run 'uv sync' in $RepoRoot"; exit 3 }

$logDir = Join-Path (Join-Path $RepoRoot 'reports') 'ws_refresh'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Force $logDir | Out-Null }
$log = Join-Path $logDir 'scheduler.log'

# Rich writes UTF-8; PowerShell 5.1 would otherwise decode it as the ANSI
# code page.
$env:PYTHONIOENCODING = 'utf-8'

$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $cscan ws-refresh run 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" -Encoding utf8 }
$code = $LASTEXITCODE
$ErrorActionPreference = $prev

if ($null -eq $code) { $code = 0 }
# The task starts this under `conhost --headless`, which drops the exit
# code, so Task Scheduler's Last Run Result reads 0 for every run. This line
# is the record of a failure: read it, not the task's result.
Add-Content -Path $log -Value ("{0} exit {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $code) -Encoding utf8
exit $code
