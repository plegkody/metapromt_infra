<#
  env-keys.ps1 — print ONLY the variable NAMES of a local .env file (never values).

  Usage:
    & "$HOME\...\env-keys.ps1" -Path D:\secrets\smartape-1.prod.env
#>
param([Parameter(Mandatory=$true)][string]$Path)
if (-not (Test-Path -LiteralPath $Path)) { throw "not found: $Path" }
Get-Content -LiteralPath $Path | ForEach-Object {
  if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=') { $matches[1] }
}
