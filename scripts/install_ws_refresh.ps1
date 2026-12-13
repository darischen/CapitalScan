# Register (or re-register) the workstation refresh task (ADR 217).
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_ws_refresh.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_ws_refresh.ps1 -Remove
#
# Its own script, not a line in install_schedule.ps1: that one re-registers
# `CapitalScan nightly`, which has stayed Disabled on the workstation since
# the 2026-09-10 cutover so two machines never both run the nightly.
# {{REPO}} and {{USER}} in the template come from this script's location
# and the signed-in user.

param([switch]$Remove)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$name = "CapitalScan ws-refresh"

$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Host "removed  $name"
}
if ($Remove) { exit 0 }

$xml = Get-Content -Raw (Join-Path $PSScriptRoot "tasks\ws_refresh.xml")
$xml = $xml.Replace("{{REPO}}", $RepoRoot).Replace("{{USER}}", "$env:USERDOMAIN\$env:USERNAME")
Register-ScheduledTask -TaskName $name -Xml $xml -Force | Out-Null
$info = Get-ScheduledTaskInfo -TaskName $name
Write-Host ("installed $name  -> next run {0}" -f $info.NextRunTime)
Write-Host ""
Write-Host "verify:  Get-ScheduledTask -TaskName '$name' | Select TaskName,State"
Write-Host "status:  .venv\Scripts\cscan.exe ws-refresh status"
