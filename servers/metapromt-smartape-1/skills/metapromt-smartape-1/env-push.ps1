<#
  env-push.ps1 — sync a LOCAL .env file back to a server.

  Mode 'replace' (default): FULL replacement of each target with the local file (backup kept).
  Mode 'patch':             merge ONLY the keys present in the local file into each target.

  Line endings are normalized to LF (Unix) before upload — editing on Windows introduces CRLF
  and a stray "\r" can break values / `source` / systemd parsing on Linux.

  By default the LOCAL file is DELETED after a successful push (pass -KeepLocal to keep it).

  The file content is never printed — only the applied key names (via env_file_tool on the server).

  Usage:
    & "$HOME\...\env-push.ps1" -Alias smartape-1 `
        -Local  D:\secrets\smartape-1.prod.env `
        -Remote /srv/metapromt/repos/metapromt_platform/be/.env `
        -Restart "metapromt-api metapromt-api-test"
#>
param(
  [Parameter(Mandatory=$true)][string]$Alias,
  [Parameter(Mandatory=$true)][string]$Local,
  [Parameter(Mandatory=$true)][string[]]$Remote,
  [ValidateSet('replace','patch')][string]$Mode = 'replace',
  [string]$Restart = '',
  [switch]$KeepLocal
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Local)) { throw "not found: $Local" }

# Normalize CRLF/CR -> LF (Unix) and upload a temp copy.
$text = [System.IO.File]::ReadAllText($Local)
$lf   = $text -replace "`r`n", "`n" -replace "`r", "`n"
$tmpLocal = [System.IO.Path]::GetTempFileName()
[System.IO.File]::WriteAllText($tmpLocal, $lf, (New-Object System.Text.UTF8Encoding($false)))

$remoteTmp = "/tmp/_env_push_$([System.Guid]::NewGuid().ToString('N')).env"
try {
  scp "$tmpLocal" "${Alias}:${remoteTmp}"
  if ($LASTEXITCODE -ne 0) { throw "scp failed (exit $LASTEXITCODE)" }

  $remoteList = ($Remote -join ' ')
  $cmd = if ($Restart) {
    "RESTART_SERVICES='$Restart' env_file_tool $Mode $remoteTmp $remoteList && rm -f $remoteTmp"
  } else {
    "env_file_tool $Mode $remoteTmp $remoteList && rm -f $remoteTmp"
  }
  ssh $Alias $cmd
  if ($LASTEXITCODE -ne 0) { throw "remote env_file_tool failed (exit $LASTEXITCODE)" }
}
finally {
  Remove-Item -LiteralPath $tmpLocal -Force -ErrorAction SilentlyContinue
}

if (-not $KeepLocal) {
  Remove-Item -LiteralPath $Local -Force
  Write-Output "pushed to: $($Remote -join ', '); local file DELETED: $Local (use -KeepLocal to keep)"
} else {
  Write-Output "pushed to: $($Remote -join ', '); local file KEPT: $Local"
}
