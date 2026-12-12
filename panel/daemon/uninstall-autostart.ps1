param([string]$TaskName = 'TURZX Panel Daemon')

$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskName $TaskName -TaskPath '\' -ErrorAction SilentlyContinue
if ($task) {
    Unregister-ScheduledTask -InputObject $task -Confirm:$false
}
