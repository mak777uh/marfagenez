#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$DbPath = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = 'system'

$userDotnet = Join-Path $env:USERPROFILE '.dotnet'
if (Test-Path -LiteralPath (Join-Path $userDotnet 'dotnet.exe')) { $env:PATH = "$userDotnet;$env:PATH" }
$project = Join-Path $RepoRoot 'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj'
& dotnet build $project --configuration Release --nologo | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Workbench build failed" }
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "Workbench executable not found: $exe" }
$dbArgs = @()
if ($DbPath) { $dbArgs = @('--db', $DbPath) }
& $exe init @dbArgs | Out-Null
$existing = (& $exe adapter list @dbArgs) | ConvertFrom-Json
$existingIds = @($existing | ForEach-Object { $_.id })

function Add-Profile {
    param([string]$Id, [string]$Name, [string]$Transports, [string]$Status, [string]$Version, [string]$Notes)
    if ($existingIds -contains $Id) { Write-Host "[SKIP] $Id already registered"; return }
    & $exe adapter add $Name --id $Id --transports $Transports --status $Status --version $Version --notes $Notes @dbArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "adapter add failed: $Id" }
    Write-Host "[PASS] adapter profile: $Id ($Status)"
}

$dshRoot = Join-Path $env:LOCALAPPDATA 'Programs\DeepSeek Harness'
if (Test-Path -LiteralPath (Join-Path $dshRoot 'DeepSeek Harness.exe')) {
    $dshVersion = (Get-Content -LiteralPath (Join-Path $dshRoot 'version') -ErrorAction SilentlyContinue | Select-Object -First 1)
    Add-Profile 'local-dsh' 'DeepSeek Harness' 'cli,mcp,acp' 'installed_unverified' "$dshVersion" "Main harness; installed at $dshRoot; Workbench CLI called from DSH; formal ACP/MCP conformance not run"
}

$kilo = Join-Path $env:LOCALAPPDATA 'KiloDesktop\app-1.0.3\resources\kilo\windows-x64-baseline\bin\kilo.exe'
if (Test-Path -LiteralPath $kilo) {
    $kiloVersion = (& $kilo --version 2>$null | Select-Object -First 1)
    Add-Profile 'local-kilo' 'Kilo CLI' 'cli,acp,mcp' 'installed_provider_blocked' "$kiloVersion" "Kilo CLI $kiloVersion bundled; models listed; provider returned 403 Forbidden on 2026-12-24; real conformance not verified"
}

$devin = Join-Path $env:LOCALAPPDATA 'Programs\Devin\Devin.exe'
if (Test-Path -LiteralPath $devin) {
    Add-Profile 'local-devin' 'Devin Desktop' 'desktop,api' 'installed_unverified' '' "Devin Desktop installed; CLI/API not tested"
}

$opencode = Get-Command opencode -ErrorAction SilentlyContinue
if ($opencode) {
    Add-Profile 'local-opencode' 'OpenCode' 'cli,api' 'installed_unverified' '' "OpenCode CLI found at $($opencode.Source); conformance not run"
} else {
    Add-Profile 'local-opencode' 'OpenCode' 'api,models' 'candidate_unverified' '' 'No OpenCode CLI in PATH/Start Menu; browser engine only; owner subscription models may be available via API; not verified'
}

Write-Host '[PASS] local adapter discovery recorded in Workbench.'
