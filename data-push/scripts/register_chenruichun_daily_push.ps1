param([switch]$ConfirmEnable)
$ErrorActionPreference='Stop'
$env:PYTHONIOENCODING='utf-8';$env:PYTHONUTF8='1'
[Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$OutputEncoding=[Console]::OutputEncoding
if(-not $ConfirmEnable){throw 'Explicit ConfirmEnable is required.'}
if((Get-TimeZone).Id -ne 'China Standard Time'){throw 'Beijing timezone is required.'}
$pushRoot=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path
$pushSkill=Split-Path $PSScriptRoot -Parent
$pushConfig=Get-Content -LiteralPath (Join-Path $pushSkill 'config/departments/market_consultant/supervisor_chenruichun.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if($pushConfig.adapter -ne 'market-chenruichun-daily-v1' -or -not $pushConfig.schedule.enabled -or
    ($pushConfig.schedule.hours -join ',') -ne '14,19' -or ($pushConfig.schedule.weekend_hours -join ',') -ne '14,18,22') {throw 'Zhu IP configuration drift.'}
$pushMachine=Get-Content -LiteralPath (Join-Path $pushRoot 'machine.local.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$pushPythonw=Join-Path (Split-Path $pushMachine.executables.python -Parent) 'pythonw.exe'
$pushEntry=Join-Path $PSScriptRoot 'channels/market_consultant/supervisor_chenruichun.py'
$pushName='Codex-Lark-Supervisor-Chen-Ruichun-Push'
if(Get-ScheduledTask -TaskName $pushName -ErrorAction SilentlyContinue){throw 'Task exists; inspect before replacing.'}
$pushFirst=[DateTimeOffset]::Parse($pushConfig.schedule.first_send_at).LocalDateTime
$pushStart=$pushFirst.Date
$pushTriggers=@(
    New-ScheduledTaskTrigger -Daily -At ($pushStart.AddHours(14))
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At ($pushStart.AddHours(19))
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At ($pushStart.AddHours(18))
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At ($pushStart.AddHours(22))
)
$pushArgs='"{0}" run --confirm-send' -f $pushEntry
$pushAction=New-ScheduledTaskAction -Execute $pushPythonw -Argument $pushArgs -WorkingDirectory $pushRoot
$pushPrincipal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$pushSettings=New-ScheduledTaskSettingsSet -Hidden -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 55) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $pushName -Action $pushAction -Trigger $pushTriggers -Principal $pushPrincipal -Settings $pushSettings -Description 'Zhu Doctor IP advisor report. Mon-Fri 14:00/19:00; Sat-Sun 14:00/18:00/22:00; Mon-Thu process, Fri-Sun conversion; process reminders only.' | Out-Null
$pushTask=Get-ScheduledTask -TaskName $pushName
$pushInfo=$pushTask | Get-ScheduledTaskInfo
[pscustomobject]@{name=$pushName;enabled=$pushTask.Settings.Enabled;state=[string]$pushTask.State;next_run=$pushInfo.NextRunTime.ToString('s');
    execute=$pushTask.Actions[0].Execute;arguments=$pushTask.Actions[0].Arguments;hidden=$pushTask.Settings.Hidden;
    start_when_available=$pushTask.Settings.StartWhenAvailable;logon_type=[string]$pushTask.Principal.LogonType;
    triggers=@($pushTask.Triggers | ForEach-Object {$_.StartBoundary})} | ConvertTo-Json -Depth 4
