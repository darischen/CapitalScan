# One wrapper for the three scheduled research jobs on Windows.
#
#   scripts\run_job.ps1 nightly
#   scripts\run_job.ps1 weekly
#   scripts\run_job.ps1 monthly
#
# The Linux equivalent is scripts/run_job.sh -- the two must stay in step.
# Everything machine-specific is derived, not written in: the repo root
# comes from this script's own location, the interpreter and CLI come from
# the repo's .venv, and the config-hash guard reads serving_config rather
# than a literal.
#
# **Why the guard.** `cscan <job>` resolves config. An ablation arm left set
# in core/config.py, or a stray scripts/config.toml a killed sweep left
# behind, would make the job write events under that arm's hash and sweep
# the wrong generation -- silently. The guard refuses unless the resolved
# hash matches what `serving_config` says is live (ADR 115). A stray
# config.toml is cleared automatically when no sweep is running; a real
# core/config.py change is not touched and stops the job.
#
# **Why 13:15 for nightly.** The poller stops at 13:00 and nightly's first
# step, `pull_live_records`, is the only path that brings the Pi's
# signal_reports / poller_sessions / poll runs back to research (ADR 158).
# Sooner after the close is a smaller gap. Nightly has a seven-day
# lookback, so a missed night self-heals; missing them indefinitely does
# not, because research stops accumulating what ADR 084 has Phase 6 reading.
#
# **Two guards before the job (ADR 160).** An exclusive lock file -- a
# second trigger while a run is in flight exits 0 rather than starting a
# concurrent writer. Then `cscan resume-check`, which exits 3 when this
# period's run already finished: a systemd Persistent=true timer re-fires a
# missed run and OnBootSec= a crashed one, and neither knows the chain has
# since completed.

param(
    [Parameter(Mandatory)]
    [ValidateSet('nightly', 'weekly', 'monthly', 'premarket')]
    [string]$Job
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$cscan = Join-Path $RepoRoot ".venv\Scripts\cscan.exe"
if (-not (Test-Path $py)) { Write-Error "no venv at $py -- run 'uv sync' in $RepoRoot"; exit 3 }

# One log per day under reports/<job>/. The directory is created if missing
# so a fresh clone does not lose the run to a path that is not there yet.
# ADR 203: `premarket` is nightly's chain at 05:30 PT. It shares nightly's
# log directory and lock (so the two never overlap) and records under its
# own scheduled_runs key through `--slot`. Mirrors run_job.sh.
$lockJob = $Job
$cmdArgs = @($Job)
if ($Job -eq 'premarket') {
    $lockJob = 'nightly'
    $cmdArgs = @('nightly', '--slot', 'premarket')
    if ((Get-Date).TimeOfDay -ge [TimeSpan]'06:30') {
        Write-Host "[premarket] $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') past 06:30; not starting into the session"
        exit 0
    }
}
$logDir = Join-Path $RepoRoot "reports\$lockJob"
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Force $logDir | Out-Null }
$log = Join-Path $logDir "${Job}_$(Get-Date -Format 'yyyy_MM_dd').log"

# --- single-instance lock (before touching the log) --------------------
# FileShare.None makes a second invocation's Open throw. The handle is
# held for the process lifetime; Windows releases it on exit, so no
# finally block is needed. Done before the log is truncated so a losing
# invocation cannot blank the winner's log.
$lockPath = Join-Path $logDir "$lockJob.lock"
try {
    $script:jobLock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
}
catch {
    Write-Host "[$Job] $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') another run holds $lockPath; exiting 0"
    exit 0
}

# --- weekly also holds nightly's lock (2026-11-17). Mirrors run_job.sh:
# the weekly waits for a running nightly (up to 4h30m, longer than the
# nightly's own 4h cap), then holds nightly.lock for its whole run, so a
# nightly or premarket trigger exits 0 at its own lock above.
if ($Job -eq 'weekly') {
    $nightlyDir = Join-Path (Join-Path $RepoRoot 'reports') 'nightly'
    if (-not (Test-Path $nightlyDir)) { New-Item -ItemType Directory -Force $nightlyDir | Out-Null }
    $nightlyLockPath = Join-Path $nightlyDir 'nightly.lock'
    $deadline = (Get-Date).AddSeconds(16200)
    while ($true) {
        try {
            $script:nightlyLock = [System.IO.File]::Open($nightlyLockPath, 'OpenOrCreate', 'ReadWrite', 'None')
            break
        }
        catch {
            if ((Get-Date) -ge $deadline) {
                Write-Host "[weekly] $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') nightly still holds $nightlyLockPath after 4h30m; exiting 1"
                exit 1
            }
            Start-Sleep -Seconds 60
        }
    }
}

# UTF-8, not PowerShell 5.1's default. Tee-Object has no -Encoding in 5.1
# and writes UTF-16LE, which unix tools read as gibberish -- and this log
# is read precisely when something has gone wrong.
function Write-Log {
    param([Parameter(ValueFromPipeline = $true)] $Message)
    process {
        $line = "$Message"
        Write-Host $line
        Add-Content -Path $log -Value $line -Encoding utf8
    }
}

if (Test-Path $log) { Remove-Item $log }
"=== $Job start $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Write-Log

# --- resume check -----------------------------------------------------
# exit 3 -> this period's run is already status='ok', nothing to do.
# exit 0 -> run. Any other exit is an error resolving the decision and is
# treated as run. Scoped to 'Continue' because it is a native call and a
# stray stderr line is terminating under 'Stop' (see the run block below).
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $cscan resume-check $Job 2>&1 | Write-Log
$rc = $LASTEXITCODE
$ErrorActionPreference = $prev
if ($rc -eq 3) {
    "=== $Job skip $(Get-Date -Format 'HH:mm:ss'): resume-check reports this period already done ===" | Write-Log
    exit 0
}

# --- config-hash guard --------------------------------------------------
$resolved = "$(& $py -c 'from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))')".Trim()

# serving_config is the authority (ADR 115): it is what the site reads and
# what `cscan db sync-config` writes. Falls back to the resolved hash when
# serving is unreachable, so a sleeping Pi is a no-op rather than a false
# refusal.
$expected = "$(& $py -c 'from capitalscan.jobs import sync as s; from sqlalchemy import text; c=s.serving_engine().connect(); print(c.execute(text(\"SELECT config_hash FROM serving_config\")).scalar_one())' 2>$null)".Trim()
if (-not $expected) {
    "could not read serving_config; skipping the config-hash guard" | Write-Log
    $expected = $resolved
}

if ($resolved -ne $expected) {
    # A stray scripts/config.toml is the likely cause and is safe to clear:
    # scripts/exit_sweep.py writes one per arm and deletes it in a finally,
    # but a hard kill skips that. It is gitignored scratch, never
    # hand-authored. Only when no sweep is running -- a live config.toml
    # belongs to an arm in flight and removing it mid-run is silent
    # corruption, strictly worse than a refused job.
    $sweeping = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*exit_sweep*' }).Count
    $stray = Join-Path $RepoRoot 'config.toml'
    if ($sweeping -gt 0) {
        "config.toml present and a sweep is running ($sweeping process(es)); leaving it alone" | Write-Log
    }
    elseif (Test-Path $stray) {
        "found a stray config.toml (sweep arm left behind); removing it and re-resolving" | Write-Log
        Remove-Item $stray
        $resolved = "$(& $py -c 'from capitalscan.jobs.config import config_hash, resolve_config; print(config_hash(resolve_config()))')".Trim()
    }
}

if ($resolved -ne $expected) {
    "REFUSING: config resolves to $resolved, not the serving generation $expected, and no config.toml explains it. An ablation arm is probably set in core/config.py." | Write-Log
    exit 1
}
"config ok: $resolved" | Write-Log

# --- run --------------------------------------------------------------
# 2>&1 on a native exe is terminating under ErrorActionPreference=Stop:
# PowerShell 5.1 wraps every stderr line in a NativeCommandError, and the
# first one -- ordinary progress output -- becomes a terminating error.
# Scoped to the call so real cmdlet errors elsewhere still stop the script.
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $cscan @cmdArgs 2>&1 | Write-Log
$code = $LASTEXITCODE
$ErrorActionPreference = $prev
if ($code -ne 0) {
    "=== $Job FAILED $(Get-Date -Format 'HH:mm:ss') exit=$code ===" | Write-Log
    "    per-step output is above in $log; the failing step is the last one to print" | Write-Log
}
else {
    "=== $Job end $(Get-Date -Format 'HH:mm:ss') exit=$code ===" | Write-Log
}

# Propagate the exit code, or Task Scheduler records success for a failed
# job. $ErrorActionPreference does not touch a native non-zero exit.
# Captured on the line right after the call -- any native command between
# the two overwrites $LASTEXITCODE.
if ($null -eq $code) { $code = 0 }
exit $code
