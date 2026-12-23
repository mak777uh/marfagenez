[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$project = Join-Path $RepoRoot 'tests/Marfagenez.Science.Core.Tests/Marfagenez.Science.Core.Tests.csproj'
$config = Join-Path $RepoRoot 'science/experiments/exp-001-regenerative-closure-v1.json'
if (-not (Test-Path -LiteralPath $project -PathType Leaf)) { throw 'Science core test project is missing.' }
if (-not (Test-Path -LiteralPath $config -PathType Leaf)) { throw 'EXP-001 config is missing.' }

$output = & dotnet run --project $project --configuration Release --no-launch-profile -- --config $config 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Scientific core verification failed: $($output -join [Environment]::NewLine)"
}
$output | ForEach-Object { Write-Host $_ }
Write-Host '[PASS] EXP-001 deterministic regenerative-closure model and analytic recovery checks passed.'
