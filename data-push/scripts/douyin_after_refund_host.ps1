# Administrative entry for this one channel. The Windows task runs pythonw directly.
[CmdletBinding()]
param(
    [ValidateSet('Check','VerifyHistory','VerifyLocal','ExportHistory','ImportHistory','TaskPlan','DryRun','RegisterDisabled','Enable')]
    [string]$Mode = 'Check',
    [switch]$ConfirmSourceStopped
)
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding

$homeDir = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path
$machine = Get-Content -LiteralPath (Join-Path $homeDir 'machine.local.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$python = $machine.executables.python
if (-not [IO.Path]::IsPathRooted($python) -or -not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Set executables.python in the new machine.local.json first.'
}
$pythonw = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
$entry = Join-Path $PSScriptRoot 'channels\market_consultant\douyin_after_refund.py'
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) { throw 'pythonw.exe is missing next to the configured Python.' }

function Invoke-DouyinAfterRefundCommand([string]$Options) {
    $info = [System.Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $pythonw
    $info.WorkingDirectory = $homeDir
    $info.Arguments = '-X utf8 -B "' + $entry + '" ' + $Options
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $info.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    $worker = [System.Diagnostics.Process]::Start($info)
    try {
        $stdout = $worker.StandardOutput.ReadToEndAsync()
        $stderr = $worker.StandardError.ReadToEndAsync()
        $worker.WaitForExit()
        $output = $stdout.Result
        $errorText = $stderr.Result
        if ($output) { Write-Output $output.TrimEnd() }
        if ($worker.ExitCode -ne 0) {
            throw ("Douyin command failed: {0} (exit {1}) {2}" -f $Options, $worker.ExitCode, $errorText.TrimEnd())
        }
    } finally {
        $worker.Dispose()
    }
}

switch ($Mode) {
    'Check'            { Invoke-DouyinAfterRefundCommand 'verify-history'; Invoke-DouyinAfterRefundCommand 'check-host' }
    'VerifyHistory'    { Invoke-DouyinAfterRefundCommand 'verify-history' }
    'VerifyLocal'      { Invoke-DouyinAfterRefundCommand 'verify-local' }
    'ExportHistory'    { Invoke-DouyinAfterRefundCommand 'export-history --confirm-export' }
    'ImportHistory'    { Invoke-DouyinAfterRefundCommand 'import-history --confirm-import' }
    'TaskPlan'         { Invoke-DouyinAfterRefundCommand 'task-plan' }
    'DryRun'           { Invoke-DouyinAfterRefundCommand 'dry-run' }
    'RegisterDisabled' {
        Invoke-DouyinAfterRefundCommand 'check-host'
        Invoke-DouyinAfterRefundCommand 'register-disabled --confirm-register'
    }
    'Enable' {
        if (-not $ConfirmSourceStopped) { throw 'Confirm the source task and waiting process are stopped before enabling the destination.' }
        Invoke-DouyinAfterRefundCommand 'check-host'
        Invoke-DouyinAfterRefundCommand 'verify-local'
        Invoke-DouyinAfterRefundCommand 'enable --confirm-enable --confirm-source-stopped'
    }
}
