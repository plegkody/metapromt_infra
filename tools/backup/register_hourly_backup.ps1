#Requires -Version 5.1
<#
.SYNOPSIS
    Registers (or updates, or removes) the Windows scheduled task that runs the
    hourly local contour backup.

.DESCRIPTION
    Creates a Task Scheduler task named "MetaPromt - contour backup (hourly, local)"
    with these properties:

      * trigger       — once at a start time, then repeats every -EveryHours hours
                        indefinitely (3650 days);
      * logon type    — S4U by default: the task runs whether the operator is
                        logged on or not, without storing the account password.
                        S4U cannot reach DPAPI-protected secrets, which is fine
                        here: the SSH keys used are unencrypted files;
      * run level     — Limited (no elevation needed);
      * overlap       — IgnoreNew (a new instance is skipped while one is running);
      * misc          — start when available (catch up a missed run), unlimited
                        execution time (the runner enforces its own timeout),
                        wake the computer to run the task.

    Registering an S4U task normally requires an elevated PowerShell. If the
    registration is refused, re-run this script from an Administrator terminal.

.EXAMPLE
    # Register for every hour, starting at the next hour + 2 minutes
    .\register_hourly_backup.ps1

.EXAMPLE
    # Every 6 hours, and run immediately to validate the whole chain
    .\register_hourly_backup.ps1 -EveryHours 6 -RunNow

.EXAMPLE
    # Show the task and its next run time
    .\register_hourly_backup.ps1 -Status

.EXAMPLE
    # Remove the task
    .\register_hourly_backup.ps1 -Remove
#>
[CmdletBinding(DefaultParameterSetName = 'Register')]
param(
    [Parameter(ParameterSetName = 'Register')]
    [ValidateRange(1, 24)]
    [int]$EveryHours = 1,

    [Parameter(ParameterSetName = 'Register')]
    [ValidateSet('S4U', 'Interactive')]
    [string]$LogonType = 'S4U',

    [Parameter(ParameterSetName = 'Register')]
    [string]$User = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name,

    [Parameter(ParameterSetName = 'Register')]
    # Local time of the first run. Default: the next full hour plus 2 minutes.
    [datetime]$Start,

    [Parameter(ParameterSetName = 'Register')]
    [switch]$RunNow,

    [Parameter(ParameterSetName = 'Remove')]
    [switch]$Remove,

    [Parameter(ParameterSetName = 'Status')]
    [switch]$Status,

    [string]$TaskName = 'MetaPromt - contour backup (hourly, local)'
)

$ErrorActionPreference = 'Stop'

$runner = Join-Path $PSScriptRoot 'hourly_local_backup.ps1'
$journal = 'D:\DEV\contour_backups\_logs\hourly_journal.log'

function Show-TaskState {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) {
        Write-Host "Задание не зарегистрировано: $TaskName"
        return
    }

    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host "Задание     : $($task.TaskName)"
    Write-Host "Состояние   : $($task.State)"
    Write-Host "Пользователь: $($task.Principal.UserId)  (LogonType: $($task.Principal.LogonType))"
    Write-Host "Следующий   : $($info.NextRunTime)"
    Write-Host "Последний   : $($info.LastRunTime)  результат: $($info.LastTaskResult)"
    Write-Host "Повтор      : каждые $(([xml]$task.Xml).Task.Triggers.Once.Repetition.Interval)"

    if (Test-Path -LiteralPath $journal) {
        Write-Host ''
        Write-Host 'Последние строки журнала:'
        Get-Content -LiteralPath $journal -Tail 10 -Encoding UTF8
    }
}

if ($Status) {
    Show-TaskState
    return
}

if ($Remove) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Задание удалено: $TaskName"
    }
    else {
        Write-Host "Задания нет: $TaskName"
    }
    return
}

if (-not (Test-Path -LiteralPath $runner)) {
    throw "Не найден runner: $runner"
}

if (-not $PSBoundParameters.ContainsKey('Start')) {
    # Next full hour + 2 minutes, so the very first run is not immediately due.
    $now = Get-Date
    $Start = $now.Date.AddHours($now.Hour + 1).AddMinutes(2)
}

$action = New-ScheduledTaskAction `
    -Execute (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') `
    -Argument ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}"' -f $runner) `
    -WorkingDirectory $PSScriptRoot

$trigger = New-ScheduledTaskTrigger -Once -At $Start `
    -RepetitionInterval (New-TimeSpan -Hours $EveryHours) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -WakeToRun
$settings.Hidden = $true

$principal = New-ScheduledTaskPrincipal -UserId $User -LogonType $LogonType -RunLevel Limited

try {
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Settings $settings -Principal $principal -Force `
        -Description ('Local hourly snapshot of the MetaPromt production contour. ' +
        'Runs a dedicated OpenCode session; see tools/backup/README.md.') | Out-Null
}
catch {
    Write-Host ''
    Write-Host "Не удалось зарегистрировать задание (LogonType=$LogonType):" -ForegroundColor Yellow
    Write-Host "  $($_.Exception.Message)" -ForegroundColor Yellow
    Write-Host ''
    Write-Host 'Регистрация S4U (работа без входа в Windows) требует прав администратора.' -ForegroundColor Yellow
    Write-Host 'Откройте PowerShell «от имени администратора» и повторите команду из этой папки:' -ForegroundColor Yellow
    Write-Host "  .\register_hourly_backup.ps1 -EveryHours $EveryHours -LogonType $LogonType" -ForegroundColor Yellow
    Write-Host ''
    Write-Host 'Либо, если достаточно запуска только при активном входе: -LogonType Interactive' -ForegroundColor Yellow
    throw 'task registration failed'
}

Write-Host "Задание зарегистрировано: $TaskName"
Show-TaskState

if ($RunNow) {
    Write-Host ''
    Write-Host 'Запускаю проверочный прогон (может занять 5-10 минут)...'
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 5
    while ((Get-ScheduledTask -TaskName $TaskName).State -eq 'Running') {
        Start-Sleep -Seconds 15
    }
    Write-Host ''
    Show-TaskState
}
