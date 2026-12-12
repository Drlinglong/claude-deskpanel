param(
    [string]$TaskName = 'TURZX Panel Daemon',
    [string]$Python = (Join-Path $PSScriptRoot '..\..\.venv-panel\Scripts\pythonw.exe')
)

$ErrorActionPreference = 'Stop'
$pythonPath = (Resolve-Path -LiteralPath $Python).Path
$daemonPath = (Join-Path $PSScriptRoot 'paneld.py')
$panelPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$userId = [Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute $pythonPath -Argument ('-B "{0}"' -f $daemonPath) -WorkingDirectory $panelPath
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $userId
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings
