[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$project = Join-Path $RepoRoot 'tests/Marfagenez.CodeIntelligence.Tests/Marfagenez.CodeIntelligence.Tests.csproj'
if (-not (Test-Path -LiteralPath $project -PathType Leaf)) {
    throw 'Code-intelligence test project is missing.'
}

$sdks = & dotnet --list-sdks 2>&1
if ($LASTEXITCODE -ne 0 -or (($sdks -join "`n") -notmatch '(?m)^10\.')) {
    throw '.NET 10 SDK is required to run the code-intelligence tests.'
}

& dotnet run --project $project --configuration Release --no-launch-profile
if ($LASTEXITCODE -ne 0) {
    throw "Code-intelligence tests failed with exit code $LASTEXITCODE."
}

Write-Host '[PASS] First-party code-intelligence snapshot tests passed.'
