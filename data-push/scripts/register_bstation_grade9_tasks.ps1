param([Parameter(Mandatory=$true)][ValidateSet('bstation_grade9_supervisor','bstation_grade9_advisor')][string]$ChannelId,
      [Parameter(Mandatory=$true)][ValidateSet('CreateDisabled','Enable')][string]$Mode)
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
if ((Get-TimeZone).Id -ne 'China Standard Time') { throw 'Beijing timezone is required.' }
$pushRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path
$pushSkill = Split-Path $PSScriptRoot -Parent
$pushMachine = Get-Content -LiteralPath (Join-Path $pushRoot 'machine.local.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$pushPythonw = Join-Path (Split-Path $pushMachine.executables.python -Parent) 'pythonw.exe'
$pushEntry = Join-Path $PSScriptRoot ('channels\market_consultant\' + $ChannelId + '.py')
$pushConfig = Get-Content -LiteralPath (Join-Path $pushSkill ('config\departments\market_consultant\' + $ChannelId + '.json')) -Raw -Encoding UTF8 | ConvertFrom-Json
$pushName = if ($ChannelId -eq 'bstation_grade9_supervisor') { 'Codex-Lark-Market-Bstation-Grade9-Supervisor-Push' } else { 'Codex-Lark-Market-Bstation-Grade9-Advisor-Push' }
if ($pushConfig.channel_id -ne $ChannelId -or $pushConfig.adapter -ne 'market-bstation-grade9-v1' -or
        $pushConfig.schedule.windows_task_name -ne $pushName -or ($pushConfig.schedule.hours -join ',') -ne '14,19' -or
        -not (Test-Path -LiteralPath $pushPythonw -PathType Leaf) -or -not (Test-Path -LiteralPath $pushEntry -PathType Leaf)) {
    throw 'B-station task identity or executable differs from reviewed configuration.'
}
$pushArguments = '"{0}" run --confirm-send' -f $pushEntry
$pushTask = Get-ScheduledTask -TaskName $pushName -TaskPath '\' -ErrorAction SilentlyContinue
if ($pushTask -and ($pushTask.Actions.Count -ne 1 -or $pushTask.Actions[0].Execute -ne $pushPythonw -or
                   $pushTask.Actions[0].Arguments -ne $pushArguments -or $pushTask.Actions[0].WorkingDirectory -ne $pushRoot)) {
    throw 'An existing task has a different action. Refusing overwrite.'
}
if ($Mode -eq 'CreateDisabled') {
    if ($pushTask -and $pushTask.Settings.Enabled) { throw 'The existing task is already active.' }
    if (-not $pushTask) {
        $pushFirst = [DateTimeOffset]::Parse($pushConfig.schedule.first_send_at).LocalDateTime.Date
        $pushTriggers = foreach ($hour in $pushConfig.schedule.hours) { New-ScheduledTaskTrigger -Daily -At ($pushFirst.AddHours($hour)) }
        $pushAction = New-ScheduledTaskAction -Execute $pushPythonw -Argument $pushArguments -WorkingDirectory $pushRoot
        $pushPrincipal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
        $pushSettings = New-ScheduledTaskSettingsSet -Disable -Hidden -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 55) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        Register-ScheduledTask -TaskName $pushName -TaskPath '\' -Action $pushAction -Trigger $pushTriggers `
            -Principal $pushPrincipal -Settings $pushSettings -Description 'Market B-station grade nine. Daily 14:00 and 19:00. Independent group receipts.' | Out-Null
    }
} else {
    if (-not $pushTask -or -not $pushConfig.schedule.enabled) { throw 'A reviewed enabled configuration and existing task are required.' }
    $times = @($pushTask.Triggers | ForEach-Object {([datetime]$_.StartBoundary).ToString('HH:mm')})
    if (($times -join ',') -ne '14:00,19:00' -or $pushTask.Settings.StartWhenAvailable) { throw 'Registered task triggers differ from the reviewed schedule.' }
    if (-not $pushTask.Settings.Enabled) { Enable-ScheduledTask -TaskName $pushName -TaskPath '\' | Out-Null }
}
$pushTask = Get-ScheduledTask -TaskName $pushName -TaskPath '\'
$pushInfo = Get-ScheduledTaskInfo -TaskName $pushName -TaskPath '\'
[pscustomobject]@{channel_id=$ChannelId;name=$pushName;enabled=$pushTask.Settings.Enabled;state=[string]$pushTask.State;
    next_run=$pushInfo.NextRunTime.ToString('s');execute=$pushTask.Actions[0].Execute;arguments=$pushTask.Actions[0].Arguments;
    working_directory=$pushTask.Actions[0].WorkingDirectory;hidden=$pushTask.Settings.Hidden;
    start_when_available=$pushTask.Settings.StartWhenAvailable;logon_type=[string]$pushTask.Principal.LogonType;
    triggers=@($pushTask.Triggers | ForEach-Object {[pscustomobject]@{start=$_.StartBoundary;daily_interval=$_.DaysInterval}})} | ConvertTo-Json -Depth 5
