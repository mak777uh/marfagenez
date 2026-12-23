[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$project = Join-Path $RepoRoot 'tests/Marfagenez.Harness.Acp.Tests/Marfagenez.Harness.Acp.Tests.csproj'
if (-not (Test-Path -LiteralPath $project -PathType Leaf)) {
    throw 'ACP test project is missing.'
}
$sdks = & dotnet --list-sdks 2>&1
if ($LASTEXITCODE -ne 0 -or (($sdks -join [Environment]::NewLine) -notmatch '(?m)^10\.')) {
    throw '.NET 10 SDK is required to run the ACP transport tests.'
}
& dotnet restore $project
if ($LASTEXITCODE -ne 0) {
    throw "ACP test restore failed with exit code $LASTEXITCODE."
}
& dotnet run --project $project --configuration Release --no-launch-profile --no-restore
if ($LASTEXITCODE -ne 0) {
    throw "ACP transport tests failed with exit code $LASTEXITCODE."
}
Write-Host '[PASS] First-party ACP v1 process transport tests passed.'
