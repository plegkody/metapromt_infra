<#
  env-fetch.ps1 — download a server's .env file to a local path.

  The file CONTENT is never printed; only the list of variable NAMES is shown
  (via env-keys.ps1). The agent must never Read the fetched file with a tool.

  Usage:
    & "$HOME\.config\...\env-fetch.ps1" -Alias smartape-1 `
        -Remote /srv/metapromt/repos/metapromt_platform/be/.env `
        -Local  D:\secrets\smartape-1.prod.env
#>
param(
  [Parameter(Mandatory=$true)][string]$Alias,
  [Parameter(Mandatory=$true)][string]$Remote,
  [Parameter(Mandatory=$true)][string]$Local
)
$ErrorActionPreference = 'Stop'
scp "${Alias}:${Remote}" "$Local"
if ($LASTEXITCODE -ne 0) { throw "scp failed (exit $LASTEXITCODE)" }
Write-Output "fetched ${Alias}:${Remote} -> ${Local}"
& (Join-Path $PSScriptRoot 'env-keys.ps1') -Path $Local
