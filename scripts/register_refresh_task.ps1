# Registers a daily Windows Task Scheduler job that runs `wig20 refresh` after the WSE session.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\register_refresh_task.ps1 [-At 18:30] [-Unregister]
param(
    [string]$At = "18:30",
    [string]$TaskName = "WIG20 Financial Health refresh",
    [switch]$Unregister
)
$ErrorActionPreference = "Stop"

if ($Unregister) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Output "Removed task '$TaskName'."
    exit 0
}

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$uv = (Get-Command uv -ErrorAction Stop).Source
$log = Join-Path $repo "data\raw\refresh.log"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null

$action = New-ScheduledTaskAction -Execute "cmd.exe" `
    -Argument "/c `"`"$uv`" run --directory `"$repo`" wig20 refresh --verbose >> `"$log`" 2>&1`"" `
    -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Output "Registered '$TaskName' daily at $At (log: $log)."
