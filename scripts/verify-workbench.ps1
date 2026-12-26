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

# Local owner-side drift check: GOAL-QUEUE.md must be the projection of the default DB.
# CI has no C:\MarfagenezData, so the check is intentionally skipped there.
$workbenchExe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
$defaultDb = 'C:\MarfagenezData\workbench.db'

# Exercise the real Graph V1 pilot importer against a disposable DB. This catches
# drift between the importer and stricter ProofRecord/acceptance gates without
# ever touching the owner's main DB.
if (-not (Test-Path -LiteralPath $workbenchExe -PathType Leaf)) {
    throw "Workbench executable not found after tests; refusing to skip the Graph V1 pilot importer smoke test: $workbenchExe"
}
$pilotDir = Join-Path ([IO.Path]::GetTempPath()) ('mzf-pilot-smoke-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $pilotDir -Force | Out-Null
$previousActor = $env:MZF_ACTOR
try {
    $pilotDb = Join-Path $pilotDir 'pilot.db'
    & (Join-Path $RepoRoot 'scripts/import-graph-v1-pilot.ps1') -Db $pilotDb -Exe $workbenchExe | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Graph V1 pilot importer failed with exit code $LASTEXITCODE" }
    & $workbenchExe event replay --check --db $pilotDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Graph V1 pilot event replay failed with exit code $LASTEXITCODE" }
    Write-Host '[PASS] Graph V1 pilot importer smoke test.'
} finally {
    $env:MZF_ACTOR = $previousActor
    Remove-Item -LiteralPath $pilotDir -Recurse -Force -ErrorAction SilentlyContinue
}
# CI-safe projection fixture: always exercise GOAL-QUEUE/SYSTEM-BRIEF exports and
# drift checks on a disposable DB, even when the owner's C:\MarfagenezData is absent.
$projectionDir = Join-Path ([IO.Path]::GetTempPath()) ('mzf-projection-smoke-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $projectionDir -Force | Out-Null
try {
    $projectionDb = Join-Path $projectionDir 'projection.db'
    $projectionGoal = Join-Path $projectionDir 'GOAL-QUEUE.md'
    $projectionBrief = Join-Path $projectionDir 'SYSTEM-BRIEF.md'
    & $workbenchExe init --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Projection fixture init failed with exit code $LASTEXITCODE" }
    & $workbenchExe cabinet create Main --role main --id cab-main --system --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Projection fixture cabinet create failed with exit code $LASTEXITCODE" }
    & $workbenchExe goal add 'CI projection fixture goal' --id g-ci-projection --priority 10 --cabinet cab-main --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Projection fixture goal add failed with exit code $LASTEXITCODE" }
    & $workbenchExe goal export-md --out $projectionGoal --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Projection fixture goal export failed with exit code $LASTEXITCODE" }
    & $workbenchExe goal export-md --out $projectionGoal --check --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Projection fixture GOAL-QUEUE drift check failed.' }
    & $workbenchExe system brief --out $projectionBrief --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Projection fixture brief export failed with exit code $LASTEXITCODE" }
    & $workbenchExe system brief --out $projectionBrief --check --db $projectionDb | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Projection fixture SYSTEM-BRIEF drift check failed.' }
    if (-not (Select-String -LiteralPath $projectionGoal -SimpleMatch 'g-ci-projection' -Quiet)) { throw 'Projection fixture GOAL-QUEUE omitted the fixture goal.' }
    if (-not (Select-String -LiteralPath $projectionBrief -SimpleMatch 'g-ci-projection' -Quiet)) { throw 'Projection fixture SYSTEM-BRIEF omitted the fixture goal.' }
    Write-Host '[PASS] Disposable fixture-DB GOAL-QUEUE and SYSTEM-BRIEF projection checks.'
} finally {
    Remove-Item -LiteralPath $projectionDir -Recurse -Force -ErrorAction SilentlyContinue
}
if ((Test-Path -LiteralPath $workbenchExe) -and (Test-Path -LiteralPath $defaultDb)) {
    & $workbenchExe goal export-md --out (Join-Path $RepoRoot 'GOAL-QUEUE.md') --db $defaultDb --check | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "GOAL-QUEUE.md differs from Workbench DB projection" }
    Write-Host '[PASS] GOAL-QUEUE.md matches Workbench DB projection.'
    $systemBrief = Join-Path $RepoRoot 'SYSTEM-BRIEF.md'
    if (Test-Path -LiteralPath $systemBrief) {
        & $workbenchExe system brief --out $systemBrief --check --db $defaultDb | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "SYSTEM-BRIEF.md differs from Workbench health projection" }
        Write-Host '[PASS] SYSTEM-BRIEF.md matches Workbench health projection.'
    } else {
        Write-Host '[SKIP] SYSTEM-BRIEF.md absent; health drift check skipped.'
    }
    $queueConsistency = Join-Path $RepoRoot 'scripts/verify-goal-queue-consistency.ps1'
    if (Test-Path -LiteralPath $queueConsistency -PathType Leaf) {
        & $queueConsistency -RepoRoot $RepoRoot -DatabasePath $defaultDb -Exe $workbenchExe
        if ($LASTEXITCODE -ne 0) { throw 'Goal-queue consistency gate failed.' }
    }
} else {
    Write-Host '[SKIP] Default Workbench DB not present; GOAL-QUEUE.md drift check skipped.'
}
