#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$userDotnet = Join-Path $env:USERPROFILE '.dotnet'
if (Test-Path -LiteralPath (Join-Path $userDotnet 'dotnet.exe')) {
    $env:PATH = "$userDotnet;$env:PATH"
}

$project = Join-Path $RepoRoot 'tests/Marfagenez.Workbench.Tests/Marfagenez.Workbench.Tests.csproj'
if (-not (Test-Path -LiteralPath $project -PathType Leaf)) { throw "Workbench test project not found: $project" }
& dotnet run --project $project --configuration Release
if ($LASTEXITCODE -ne 0) { throw "Workbench tests failed with exit code $LASTEXITCODE" }

$rolesProject = Join-Path $RepoRoot 'tests/Marfagenez.RoleScenarios/Marfagenez.RoleScenarios.csproj'
if (-not (Test-Path -LiteralPath $rolesProject -PathType Leaf)) { throw "Role scenario project not found: $rolesProject" }
& dotnet run --project $rolesProject --configuration Release
if ($LASTEXITCODE -ne 0) { throw "Role scenario tests failed with exit code $LASTEXITCODE" }

$stressProject = Join-Path $RepoRoot 'tests/Marfagenez.Stress/Marfagenez.Stress.csproj'
if (-not (Test-Path -LiteralPath $stressProject -PathType Leaf)) { throw "Stress project not found: $stressProject" }
& dotnet run --project $stressProject --configuration Release
if ($LASTEXITCODE -ne 0) { throw "Stress tests failed with exit code $LASTEXITCODE" }
Write-Host '[PASS] Workbench, role scenario and stress tests passed.'
