[CmdletBinding()]
param(
    [ValidateSet('Preview','Apply','Rollback')]
    [string]$Mode = 'Preview',
    [string]$BackupDir = 'C:\Users\lvshuai01\.codex\runtime\task-backup-20261216-p2'
)
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8
$OutputEncoding = [Console]::OutputEncoding
$work = 'C:\Users\lvshuai01\.codex'
$pythonw = 'D:\anaconda3\pythonw.exe'
$old = @(
    'Codex-Lark-Market-KOC-GroupPush'
    'Codex-Lark-Business-KOC-Math-Push'
    'Codex-Lark-Market-APP-Volume-Push'
    'Codex-Lark-Market-Outbound-Volume-Push'
    'Codex-Lark-Market-Bstation-Grade9-Advisor-Push'
    'Codex-Lark-Market-Bstation-Grade9-Supervisor-Push'
    'Codex-Lark-Market-Douyin-Advisor-Bundle-Push'
    'Codex-Lark-Market-Grade9-Supervisor-Bundle-Push'
    'Codex-Lark-Market-HighSchool-Supervisor-Bundle-Push'
    'Codex-Lark-Market-Localization-Advisor-Bundle-Push'
    'Codex-Lark-Supervisor-Chen-Ruichun-Push'
    'Codex-Lark-Qingcheng-Process-GroupPush'
    'Codex-Lark-Qingcheng-Partner-Process-GroupPush'
    'Codex-Lark-Qingcheng-Special-Process-GroupPush'
    'Codex-Lark-Qingcheng-SEC-Process-GroupPush'
    'Codex-Lark-Qingcheng-Transformation-GroupPush'
    'Codex-Lark-Qingcheng-Special-Transformation-GroupPush'
)
$archive = @('Codex-Market2lark-Adopt-V35','Codex-Market2lark-Adopt-V39','Codex-Market2lark-Publish-V39')
$plans = @(
    @{Name='Codex-Lark-Market-KOC-Volume'; Entry='market_koc_volume'; Days=@(); Times='13:20','17:20'}
    @{Name='Codex-Lark-Market-ChannelReports'; Entry='market_channel_reports'; Days=@(); Times='14:00','19:00'; WeekendTimes='18:00','22:00'}
    @{Name='Codex-Lark-Qingcheng-Process'; Entry='qingcheng_process'; Days='Tuesday','Wednesday','Thursday'; Times='13:50','17:50','21:50'}
    @{Name='Codex-Lark-Qingcheng-SEC'; Entry='qingcheng_sec'; Days='Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'; Times='12:00','16:00','20:00'}
    @{Name='Codex-Lark-Qingcheng-Transformation'; Entry='qingcheng_transformation'; Days='Friday','Saturday','Sunday','Monday'; Times='13:50','17:52','21:52'}
)
foreach ($plan in $plans) {
    $plan.File = Join-Path $PSScriptRoot ('run_batch_' + $plan.Entry + '.py')
    $plan.Arguments = '-u "' + $plan.File + '" --confirm-send'
}
if ($Mode -eq 'Preview') {
    # Static preview, including on hosts without ScheduledTasks.
    [ordered]@{
        BackupDir=$BackupDir; Backup=($old + $archive); Disable=$old
        Execute=$pythonw; WorkingDirectory=$work; MultipleInstances='IgnoreNew'
        Hidden=$true; Repetition=$false; RegisterAndEnable=$plans; ArchiveAndRemove=$archive
    } | ConvertTo-Json -Depth 5
    return
}

function Get-PushTask([string]$Name, [switch]$Optional) {
    try {
        $task = Get-ScheduledTask -TaskName $Name -TaskPath '\' -ErrorAction Stop
    } catch {
        if ($Optional -and $_.CategoryInfo.Category -eq 'ObjectNotFound') { return }
        throw
    }
    if ($Optional -and $null -eq $task) { return }
    if ($task.TaskName -ne $Name -or $task.State -notin @('Ready','Disabled')) {
        throw "Missing, busy or unknown task: $Name"
    }
    return $task
}

function Get-PushXml([string]$Name) {
    $xml = Export-ScheduledTask -TaskName $Name -TaskPath '\'
    if (-not ([xml]$xml).Task.Actions) { throw "Invalid task XML: $Name" }
    return $xml
}

function Assert-PushAction($Task, $Plan) {
    if (@($Task.Actions).Count -ne 1 -or $Task.Actions[0].Execute -ne $pythonw -or
        $Task.Actions[0].Arguments -ne $Plan.Arguments -or $Task.Actions[0].WorkingDirectory -ne $work) {
        throw "Unexpected action: $($Plan.Name)"
    }
}

function Assert-PushRegistration($Plan, [bool]$Enabled) {
    $task = Get-PushTask $Plan.Name
    Assert-PushAction $task $Plan
    [xml]$xml = Get-PushXml $Plan.Name
    $settings = $xml.Task.Settings
    $calendar = @($xml.Task.Triggers.CalendarTrigger)
    $weekendTimes = @($Plan.WeekendTimes | Where-Object { $_ })
    $expectedTimes = @($Plan.Times) + $weekendTimes
    if (($task.State -ne 'Disabled') -ne $Enabled -or [string]$task.Settings.MultipleInstances -notin @('IgnoreNew','2') -or
        $settings.Hidden -ne 'true' -or $xml.SelectSingleNode("//*[local-name()='Repetition']") -or
        $calendar.Count -ne $expectedTimes.Count -or @($task.Triggers).Count -ne $calendar.Count) {
        throw "Settings or trigger mismatch: $($Plan.Name)"
    }
    $times = foreach ($trigger in $calendar) {
        if ($trigger.Enabled -eq 'false') { throw 'Disabled trigger' }
        $time = ([datetime]$trigger.StartBoundary).ToString('HH:mm')
        if ($time -in $weekendTimes) {
            $week = $trigger.ScheduleByWeek
            $days = @($week.DaysOfWeek.ChildNodes | ForEach-Object { $_.LocalName })
            if ($week.WeeksInterval -ne 1 -or (Compare-Object @('Saturday','Sunday') $days)) { throw 'Weekend schedule mismatch' }
        } elseif ($Plan.Days.Count) {
            $week = $trigger.ScheduleByWeek
            $days = @($week.DaysOfWeek.ChildNodes | ForEach-Object { $_.LocalName })
            if ($week.WeeksInterval -ne 1 -or (Compare-Object $Plan.Days $days)) { throw 'Weekly schedule mismatch' }
        } elseif ($trigger.ScheduleByDay.DaysInterval -ne 1) { throw 'Daily schedule mismatch' }
        $time
    }
    if (Compare-Object $expectedTimes $times) { throw "Time mismatch: $($Plan.Name)" }
}

function Set-PushEnabled([string]$Name, [bool]$Enabled) {
    $task = Get-PushTask $Name
    if (($task.State -ne 'Disabled') -ne $Enabled) {
        if ($Enabled) { Enable-ScheduledTask -TaskName $Name -TaskPath '\' | Out-Null }
        else { Disable-ScheduledTask -TaskName $Name -TaskPath '\' | Out-Null }
    }
    if (((Get-PushTask $Name).State -ne 'Disabled') -ne $Enabled) { throw "State mismatch: $Name" }
}

$manifest = Join-Path $BackupDir 'sha256.json'
if ($Mode -eq 'Rollback') {
    $hashes = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
    $states = @{}
    foreach ($name in $old) {
        $path = Join-Path $BackupDir "$name.xml"
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hashes.$name) { throw "Bad backup: $name" }
        [xml]$saved = [IO.File]::ReadAllText($path)
        if (-not $saved.Task.Actions) { throw "Incomplete backup: $name" }
        $states[$name] = $saved.Task.Settings.Enabled -ne 'false'
        $null = Get-PushTask $name
        [xml]$live = Get-PushXml $name
        foreach ($doc in @($saved,$live)) {
            $flag = $doc.Task.Settings.SelectSingleNode("*[local-name()='Enabled']")
            if ($flag) { $null = $flag.ParentNode.RemoveChild($flag) }
        }
        if ($saved.OuterXml -cne $live.OuterXml) { throw "Old definition changed: $name" }
    }
    foreach ($plan in $plans) {
        $current = Get-PushTask $plan.Name -Optional
        if ($current) {
            Assert-PushAction $current $plan
            Set-PushEnabled $plan.Name $false
        }
    }
    foreach ($name in $old) { Set-PushEnabled $name $states[$name] }
    Write-Output 'Rollback verified. Historical one-time tasks remain archived.'
    return
}

if ((Get-TimeZone).Id -ne 'China Standard Time') { throw 'Expected China Standard Time' }
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) { throw 'Missing pythonw.exe' }
if (Test-Path -LiteralPath $BackupDir) { throw 'Refusing to overwrite an existing backup directory' }
foreach ($plan in $plans) {
    if (-not (Test-Path -LiteralPath $plan.File -PathType Leaf)) { throw "Missing $($plan.File)" }
    if (Get-PushTask $plan.Name -Optional) {
        throw "Task already exists: $($plan.Name)"
    }
}
$original = @{}
foreach ($name in ($old + $archive)) {
    $null = Get-PushTask $name
    $original[$name] = Get-PushXml $name
}
$null = New-Item -ItemType Directory -Path $BackupDir
$hashes = [ordered]@{}
foreach ($name in ($old + $archive)) {
    $path = Join-Path $BackupDir "$name.xml"
    # Preserve the UTF-16 declaration emitted by Export-ScheduledTask.
    [IO.File]::WriteAllText($path, $original[$name], [Text.Encoding]::Unicode)
    if ([IO.File]::ReadAllText($path) -cne $original[$name]) { throw "Backup mismatch: $name" }
    $hashes[$name] = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
}
[IO.File]::WriteAllText($manifest, ($hashes | ConvertTo-Json), $utf8)
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -Hidden -MultipleInstances IgnoreNew -Disable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
foreach ($plan in $plans) {
    $plan.Action = New-ScheduledTaskAction -Execute $pythonw -Argument $plan.Arguments -WorkingDirectory $work
    $plan.Triggers = @(foreach ($at in $plan.Times) {
        if ($plan.Days.Count) { New-ScheduledTaskTrigger -Weekly -DaysOfWeek $plan.Days -At $at }
        else { New-ScheduledTaskTrigger -Daily -At $at }
    }) + @(foreach ($at in $plan.WeekendTimes) {
        New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At $at
    })
}
foreach ($name in $old) {
    if ((Get-PushXml $name) -cne $original[$name]) { throw "Changed since backup: $name" }
    Set-PushEnabled $name $false
}
foreach ($plan in $plans) {
    $null = Register-ScheduledTask -TaskPath '\' -TaskName $plan.Name -Action $plan.Action -Trigger $plan.Triggers -Principal $principal -Settings $settings
    Assert-PushRegistration $plan $false
}
foreach ($plan in $plans) {
    Set-PushEnabled $plan.Name $true
    Assert-PushRegistration $plan $true
}
foreach ($name in $archive) {
    $null = Get-PushTask $name
    if ((Get-PushXml $name) -cne $original[$name]) { throw "Changed since backup: $name" }
    Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false
    if (Get-PushTask $name -Optional) { throw "Still present: $name" }
}
Write-Output "Verified 17 disabled, 5 enabled, 3 archived. Backup: $BackupDir"
