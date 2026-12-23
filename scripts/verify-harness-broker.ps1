[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$project = Join-Path $RepoRoot 'tests/Marfagenez.Harness.Broker.Tests/Marfagenez.Harness.Broker.Tests.csproj'
$output = & dotnet run --project $project --configuration Release --no-launch-profile 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Task-scoped broker authorization tests failed: $($output -join [Environment]::NewLine)"
}
$output | ForEach-Object { Write-Host $_ }
Write-Host '[PASS] Task-scoped broker authorization core.'
