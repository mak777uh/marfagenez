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
if ($LASTEXITCODE -ne 0) { throw "Workbench build failed with exit code $LASTEXITCODE" }
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "Workbench executable not found: $exe" }

$dbArgs = @()
if ($DbPath) { $dbArgs = @('--db', $DbPath) }
$auditPath = Join-Path $RepoRoot 'audits/2026-12-24-off-target-audit-agent-workbench-next.md'
if (-not (Test-Path -LiteralPath $auditPath)) { throw "Dogfood audit file not found: $auditPath" }

& $exe init @dbArgs | Out-Null
& $exe audit ingest $auditPath --id off-target @dbArgs | Out-Null
$coverage = (& $exe audit coverage off-target @dbArgs) | ConvertFrom-Json
if ($coverage.missing -eq 0) {
    Write-Host "[PASS] Audit Ledger dogfood already complete: $($coverage.total) blocks covered."
    return
}

$rationale = 'Аудит относится к чужому репозиторию MindOfqc/agent-workbench (Next.js), не к mak777uh/marfagenez; не является требованием к нашему проекту.'
$count = 0
foreach ($block in $coverage.missing_blocks) {
    & $exe audit dispose $block.block_id not_applicable --rationale $rationale @dbArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "dispose failed for $($block.block_id)" }
    $count++
}
$after = (& $exe audit coverage off-target @dbArgs) | ConvertFrom-Json
if ($after.missing -ne 0) { throw "coverage still has $($after.missing) missing blocks" }
& $exe audit close off-target @dbArgs | Out-Null
if ($LASTEXITCODE -ne 0) { throw "audit close failed" }
Write-Host "[PASS] Audit Ledger dogfood closed: $count blocks, total=$($after.total), covered=$($after.covered)."
