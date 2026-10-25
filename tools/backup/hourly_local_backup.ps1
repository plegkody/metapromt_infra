#Requires -Version 5.1
<#
.SYNOPSIS
    Headless hourly backup of a MetaPromt contour: snapshot on the server,
    archives downloaded to the local workstation.

.DESCRIPTION
    Runs a dedicated non-interactive OpenCode session (a separate session, so it
    never touches the operator's working chat) that drives the `contour-backup`
    MCP server: create the snapshot, download the main + secrets archives,
    verify them, clean the server scratch directory.

    The runner owns everything that must be deterministic and must not depend on
    the model: single-instance lock, SSH channel readiness, a hard timeout on the
    session, a one-line journal, log rotation and a safety-net cleanup of old
    remote scratch directories.

    Local rotation is generational and done by the MCP tool itself: newest
    -HourlyKeep snapshots + one per day for -DailyKeep days + one per ISO week
    for -WeeklyKeep weeks (independent buckets, the union survives).

    Intended to be started by Windows Task Scheduler; see
    register_hourly_backup.ps1 and README.md in this folder.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\hourly_local_backup.ps1

.EXAMPLE
    # Quick manual validation with the small components only (~250 MB instead of ~1 GB)
    .\hourly_local_backup.ps1 -Components platform_postgres,langfuse_postgres
#>
[CmdletBinding()]
param(
    # Logical key of the contour in the global registry (servers.yaml).
    [string]$ContourKey = 'metapromt-prod',

    # Components captured by the snapshot. The default is the full contour.
    [string[]]$Components = @('platform_postgres', 'langfuse_postgres', 'org_files', 'env_files'),

    # Local retention, generational (GFS) — buckets are independent:
    #   hourly: newest N snapshots; daily: one per day for the last N days;
    #   weekly: one per ISO week for the last N weeks.
    [ValidateRange(1, 500)]
    [int]$HourlyKeep = 5,

    [ValidateRange(1, 365)]
    [int]$DailyKeep = 5,

    [ValidateRange(1, 104)]
    [int]$WeeklyKeep = 4,

    # LLM model for the orchestration session.
    [string]$Model = 'deepseek/deepseek-flash',

    # Hard upper bound for one run; the session is killed if it outstays it.
    [ValidateRange(5, 240)]
    [int]$TimeoutMinutes = 45,

    # Delete remote *staging* directories (`/tmp`, tmpfs) older than this — a safety
    # net for runs that died before promoting their snapshot to the persistent store.
    # Snapshot retention in the store is managed by the tool itself.
    # 0 disables the cleanup.
    [ValidateRange(0, 720)]
    [int]$StagingRetentionHours = 3,

    [string]$BackupRoot = 'D:\DEV\contour_backups',
    [string]$SecretsRoot = 'D:\DEV\contour_secrets',
    [string]$OpenCodeExe = 'C:\Users\plegk\AppData\Roaming\npm\node_modules\opencode-ai\bin\opencode.exe',
    [string]$ChannelTool = 'C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py',

    # Absolute path to python.exe. Empty = resolved automatically (see below):
    # a user-scoped Python is NOT on the machine PATH, which is what a scheduled
    # task running without an interactive logon sees.
    [string]$PythonExe = '',
    [string]$WorkDir = 'D:\DEV\metapromt_infra\tools\backup',

    # Keep per-run logs for this many days.
    [ValidateRange(1, 365)]
    [int]$LogRetentionDays = 30
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# `powershell -File script.ps1 -Components a,b` hands the value over as ONE string;
# normalized here so both `-Components a,b` and `-Components a -Components b` work.
$Components = @(
    $Components |
        ForEach-Object { ([string]$_) -split ',' } |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ -ne '' }
)

$allowedComponents = @('platform_postgres', 'langfuse_postgres', 'org_files', 'env_files')
$unknownComponents = @($Components | Where-Object { $allowedComponents -notcontains $_ })

$runStart = Get-Date
$stamp = $runStart.ToString('yyyy-MM-dd_HHmmss')
$logDir = Join-Path $BackupRoot '_logs'
$runLogPath = Join-Path $logDir ('hourly_{0}.log' -f $stamp)
$journalPath = Join-Path $logDir 'hourly_journal.log'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

New-Item -ItemType Directory -Force -Path $logDir, $BackupRoot, $SecretsRoot | Out-Null

# ---------------------------------------------------------------------------
# Logging helpers
# ---------------------------------------------------------------------------

function Write-Journal {
    param([Parameter(Mandatory)][string]$Text)

    $line = '{0} | {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Text
    [System.IO.File]::AppendAllText($journalPath, $line + "`r`n", $utf8NoBom)
    Write-Host $line
}

function Write-RunLog {
    param([Parameter(Mandatory)][string]$Text)

    [System.IO.File]::AppendAllText($runLogPath, $Text + "`r`n", $utf8NoBom)
}

function Exit-Run {
    param([int]$Code)

    if ($script:lockStream) { $script:lockStream.Dispose() }
    exit $Code
}

# ---------------------------------------------------------------------------
# Windows command-line quoting (StartInfo.Arguments is a single string in .NET 4.x)
# ---------------------------------------------------------------------------

function ConvertTo-CommandLineArgument {
    param([AllowEmptyString()][string]$Argument)

    if ($Argument -eq '') { return '""' }
    if ($Argument -notmatch '[\s"]') { return $Argument }

    $escaped = $Argument -replace '(\\*)"', '$1$1\"'
    $escaped = $escaped -replace '(\\+)$', '$1$1'

    return '"' + $escaped + '"'
}

# ---------------------------------------------------------------------------
# Single-instance lock (handle-based: released by the OS even on a hard kill)
# ---------------------------------------------------------------------------

$lockPath = Join-Path $logDir 'hourly.lock'
$lockStream = $null
try {
    $lockStream = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
}
catch [System.IO.IOException] {
    Write-Journal 'SKIP | предыдущий запуск ещё работает (lock занят)'
    exit 0
}

# ---------------------------------------------------------------------------
# Connectivity gate: offline means "skip", not "fail"
# ---------------------------------------------------------------------------

function Test-InternetAccess {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $connect = $client.ConnectAsync('1.1.1.1', 443)
        $ok = $connect.Wait(5000)
        $client.Close()
        return $ok
    }
    catch {
        return $false
    }
}

if (-not (Test-InternetAccess)) {
    Write-Journal 'SKIP | нет доступа в интернет — бэкап пропущен до следующего часа'
    Exit-Run 0
}

# ---------------------------------------------------------------------------
# SSH channel (the MCP tool and every ssh command go through it)
# ---------------------------------------------------------------------------

if (-not $PythonExe) {
    $pythonCandidates = @(
        (Get-Command python -ErrorAction SilentlyContinue |
            Where-Object { $_.Source -and $_.Source -notmatch 'WindowsApps' } |
            Select-Object -First 1).Source
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }

    $PythonExe = $pythonCandidates | Select-Object -First 1
}

if (-not $PythonExe -or -not (Test-Path -LiteralPath $PythonExe)) {
    Write-Journal 'FAIL | python_not_found | укажите -PythonExe с абсолютным путём'
    Exit-Run 1
}

Write-RunLog "[paths] python=$PythonExe"
$channelOk = $false
try {
    $ensureOutput = (& $PythonExe $ChannelTool ensure $ContourKey --headless 2>&1 | Out-String).Trim()
    Write-RunLog "[channel ensure]`r`n$ensureOutput"

    $probe = (& ssh -n -o BatchMode=yes -o ConnectTimeout=10 $ContourKey 'echo CHANNEL_OK' 2>&1 | Out-String).Trim()
    Write-RunLog "[channel probe]`r`n$probe"
    $channelOk = $probe -match 'CHANNEL_OK'
}
catch {
    Write-RunLog "[channel] exception: $($_.Exception.Message)"
}

if (-not $channelOk) {
    Write-Journal "FAIL | channel_down | канал $ContourKey не поднялся — лог $runLogPath"
    Exit-Run 1
}

# ---------------------------------------------------------------------------
# Safety net: drop remote scratch directories of old runs (tmpfs on the server)
# ---------------------------------------------------------------------------

if ($StagingRetentionHours -gt 0) {
    $minutes = $StagingRetentionHours * 60
    try {
        $prune = (& ssh -n -o BatchMode=yes -o ConnectTimeout=15 $ContourKey `
                "find /tmp/contour_backup -mindepth 1 -maxdepth 1 -type d -mmin +$minutes -exec rm -rf {} + 2>/dev/null; ls -1 /tmp/contour_backup 2>/dev/null | wc -l" `
                2>&1 | Out-String).Trim()
        Write-RunLog "[staging prune > ${StagingRetentionHours}h] leftover dirs: $prune"
    }
    catch {
        Write-RunLog "[remote prune] exception: $($_.Exception.Message)"
    }
}

# ---------------------------------------------------------------------------
# Prompt: rendered from the template and handed to the session as a file
# (a long multi-line argument would be mangled by Windows argument passing)
# ---------------------------------------------------------------------------

$templatePath = Join-Path $WorkDir 'prompt_hourly_backup.md'
if (-not (Test-Path -LiteralPath $templatePath)) {
    Write-Journal "FAIL | prompt_template_missing | $templatePath"
    Exit-Run 1
}

$componentsJson = ConvertTo-Json -InputObject @($Components) -Compress

if ($Components.Count -eq 0) {
    Write-Journal 'FAIL | no_components | список компонентов пуст'
    Exit-Run 1
}

if ($unknownComponents.Count -gt 0) {
    Write-Journal ("FAIL | bad_components | неизвестные компоненты: {0}" -f ($unknownComponents -join ','))
    Exit-Run 1
}

$retentionText = (
    'последние {0} снапшотов (по часам) + по одному за каждый из последних {1} дней ' +
    '+ по одному за каждую из последних {2} недель'
) -f $HourlyKeep, $DailyKeep, $WeeklyKeep

$prompt = Get-Content -LiteralPath $templatePath -Raw -Encoding UTF8
$prompt = $prompt.Replace('{{CONTOUR_KEY}}', $ContourKey).
    Replace('{{COMPONENTS_JSON}}', $componentsJson).
    Replace('{{BACKUP_ROOT}}', $BackupRoot).
    Replace('{{SECRETS_ROOT}}', $SecretsRoot).
    Replace('{{RETENTION}}', $retentionText).
    Replace('{{RUN_STARTED_AT}}', $runStart.ToString('yyyy-MM-dd HH:mm:ss'))

$promptPath = Join-Path $logDir ('prompt_{0}.md' -f $stamp)
[System.IO.File]::WriteAllText($promptPath, $prompt, $utf8NoBom)

$message = "Прочитай файл `"$promptPath`" целиком и выполни его как задание. " +
    'Это автономный плановый запуск по расписанию: вопросов не задавай, действуй. ' +
    'Последней строкой ответа выведи маркер BACKUP_OK или BACKUP_FAIL, как требует файл задания.'

# ---------------------------------------------------------------------------
# Run the dedicated OpenCode session
# ---------------------------------------------------------------------------

$title = 'Backup - prod hourly {0}' -f $runStart.ToString('yyyy-MM-dd HH:mm')
$arguments = @(
    'run'
    '--auto'
    '--model', $Model
    '--title', $title
    '--dir', $WorkDir
    $message
) | ForEach-Object { ConvertTo-CommandLineArgument ([string]$_) }

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $OpenCodeExe
$psi.Arguments = ($arguments -join ' ')
$psi.WorkingDirectory = $WorkDir
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = $utf8NoBom
$psi.StandardErrorEncoding = $utf8NoBom

# The MCP server inherits these and uses them as the generational local policy.
$env:CONTOUR_BACKUP_KEEP_HOURLY = [string]$HourlyKeep
$env:CONTOUR_BACKUP_KEEP_DAILY = [string]$DailyKeep
$env:CONTOUR_BACKUP_KEEP_WEEKLY = [string]$WeeklyKeep

$process = New-Object System.Diagnostics.Process
$process.StartInfo = $psi

Write-RunLog (
    "[run] $stamp model=$Model components=$componentsJson " +
    "retention=$HourlyKeep/$DailyKeep/$WeeklyKeep (hourly/daily/weekly)"
)

try {
    if (-not $process.Start()) { throw 'process did not start' }

    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()

    # Wait with a heartbeat: a "Running" task with a silent log is impossible to
    # diagnose, so the elapsed time is appended every couple of minutes.
    $deadline = (Get-Date).AddMinutes($TimeoutMinutes)
    $lastHeartbeat = Get-Date
    $timedOut = $false
    while (-not $process.HasExited) {
        if ((Get-Date) -ge $deadline) {
            $timedOut = $true
            break
        }

        $process.WaitForExit(15000) | Out-Null

        if (-not $process.HasExited -and ((Get-Date) - $lastHeartbeat).TotalSeconds -ge 120) {
            $lastHeartbeat = Get-Date
            $elapsed = [int](((Get-Date) - $runStart).TotalSeconds)
            Write-RunLog "[wait] сессия работает, прошло ${elapsed}s"
        }
    }

    if ($timedOut) {
        try { $process.Kill() } catch { }
        $process.WaitForExit(30000) | Out-Null
    }

    $stdout = $stdoutTask.Result
    $stderr = $stderrTask.Result
    Write-RunLog "[stdout]`r`n$stdout"
    Write-RunLog "[stderr]`r`n$stderr"
}
catch {
    Write-RunLog "[process] exception: $($_.Exception.Message)"
    $timedOut = $false
    $stdout = ''
    $stderr = ''
}

$durationSec = [int](((Get-Date) - $runStart).TotalSeconds)

if ($timedOut) {
    Write-Journal "FAIL | timeout | сессия убита через $TimeoutMinutes мин | лог $runLogPath"
    Exit-Run 1
}

# ---------------------------------------------------------------------------
# Result marker — the only thing the runner trusts
# ---------------------------------------------------------------------------

$haystack = ($stdout + "`r`n" + $stderr)
$okMatch = [regex]::Match($haystack, 'BACKUP_OK\s+(\S+)\s+(\d+)')
$failMatch = [regex]::Match($haystack, 'BACKUP_FAIL\s+([^\r\n]*)')

if ($okMatch.Success) {
    $backupId = $okMatch.Groups[1].Value
    $bytes = $okMatch.Groups[2].Value
    Write-Journal "OK | $backupId | $bytes B | ${durationSec}s | лог $runLogPath"
    $exitCode = 0
}
elseif ($failMatch.Success) {
    $reason = $failMatch.Groups[1].Value.Trim()
    Write-Journal "FAIL | $reason | ${durationSec}s | лог $runLogPath"
    $exitCode = 1
}
else {
    Write-Journal "FAIL | no_result_marker | сессия не вывела BACKUP_OK/BACKUP_FAIL | лог $runLogPath"
    $exitCode = 1
}

# ---------------------------------------------------------------------------
# Log rotation
# ---------------------------------------------------------------------------

$cutoff = (Get-Date).AddDays(-$LogRetentionDays)
Get-ChildItem -LiteralPath $logDir -Filter 'hourly_*.log' -File -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -lt $cutoff } |
    Remove-Item -Force -ErrorAction SilentlyContinue

Get-ChildItem -LiteralPath $logDir -Filter 'prompt_*.md' -File -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -lt $cutoff } |
    Remove-Item -Force -ErrorAction SilentlyContinue

Exit-Run $exitCode
