[CmdletBinding()]
param([ValidateSet('Preview','Install','Status','Pause','Resume','Remove')]$Action='Preview',
      [ValidateRange(5,1440)][int]$Minutes=15)
$ErrorActionPreference='Stop'
$name='DeviceHealthAI-Telemetry'
$root=Split-Path $PSScriptRoot -Parent
$exe=Join-Path $root '.venv\Scripts\pythonw.exe'
$arguments='"'+(Join-Path $root 'dh.py')+'" collect'
if ($Action -in 'Preview','Install') {
    if (!(Test-Path -LiteralPath $exe)) { throw 'Create the project venv first.' }
    $job=New-ScheduledTaskAction -Execute $exe -Argument $arguments -WorkingDirectory $root
    $trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $Minutes)
    $options=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 6) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 2)
    $owner=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    $task=New-ScheduledTask -Action $job -Trigger $trigger -Settings $options -Principal $owner
    if ($Action -eq 'Preview') {
        [pscustomobject]@{Task=$name;Command=$exe;Arguments=$arguments;Interval=$trigger.Repetition.Interval;Context='Current user, interactive, limited';Overlap='IgnoreNew';CatchUp=$options.StartWhenAvailable}
        return
    }
    Register-ScheduledTask -TaskName $name -TaskPath '\' -InputObject $task
    return
}
$current=Get-ScheduledTask -TaskPath '\' | Where-Object TaskName -EQ $name
if (!$current) { 'Not installed'; return }
if ($current.Actions.Execute -ne $exe -or $current.Actions.Arguments -ne $arguments) { throw 'Task action mismatch' }
switch ($Action) {
    Status { [string]$current.State }
    Pause { $current | Disable-ScheduledTask }
    Resume { $current | Enable-ScheduledTask }
    Remove { $current | Unregister-ScheduledTask -Confirm }
}
