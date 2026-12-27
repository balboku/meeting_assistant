# Install once per host, from the account that mounts the configured offsite drive.
# This deliberately does not replace any existing task or store a password.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $root '.venv\Scripts\pythonw.exe')).Path
$entry = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'scheduled_backup.py')).Path
$name = 'MeetingAssistant-BackupCheck'
if (Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue) {
    throw "Existing task: $name. Inspect it before making changes."
}
$action = New-ScheduledTaskAction -Execute $python -Argument ('"' + $entry + '"') -WorkingDirectory $root
$triggers = foreach ($hour in 0,8,16) {
    New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours($hour).AddMinutes(30))
}
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskPath '\' -TaskName $name -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Description 'Check changed-only Meeting Assistant backups; no server restart, recording or job recovery.'
