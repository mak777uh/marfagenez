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

& $exe init @dbArgs | Out-Null
$existing = @((& $exe goal list --all @dbArgs) | ConvertFrom-Json)
$ids = @($existing | ForEach-Object { $_.id })
$goals = @(
    @{ id = 'g-p0'; title = 'P0 — spine: typed objects/xref, event replay boundary, audit follow-up, docs sync, health'; priority = 10; deps = ''; source = 'spec/NORMAL-CONTOUR-PLAN.md#p0' },
    @{ id = 'g-p1'; title = 'P1 — Graph V1 semantics, Lean pin and pilot freeze'; priority = 20; deps = 'g-p0'; source = 'spec/NORMAL-CONTOUR-PLAN.md#p1' },
    @{ id = 'g-p2'; title = 'P2 — first vertical scientific cycle'; priority = 30; deps = 'g-p1'; source = 'spec/NORMAL-CONTOUR-PLAN.md#p2' },
    @{ id = 'g-p3'; title = 'P3 — ContextBundle, cold-start eval, system brief and docs sync'; priority = 40; deps = 'g-p2'; source = 'spec/NORMAL-CONTOUR-PLAN.md#p3' },
    @{ id = 'g-p4'; title = 'P4 — engine-aware lab runner, benchmark and closeout'; priority = 50; deps = 'g-p3'; source = 'spec/NORMAL-CONTOUR-PLAN.md#p4' }
)
foreach ($goal in $goals) {
    if ($ids -contains $goal.id) { Write-Host "[SKIP] $($goal.id) already exists"; continue }
    $addArgs = @('goal', 'add', $goal.title, '--id', $goal.id, '--type', 'contour', '--priority', "$($goal.priority)", '--source', $goal.source)
    if ($goal.deps) { $addArgs += @('--deps', $goal.deps) }
    & $exe @addArgs @dbArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "goal add failed for $($goal.id)" }
    Write-Host "[ADD] $($goal.id)"
}
# Старые C1–C10 и Wave-0 не должны продолжать висеть как open: новая очередь поглотила их.
foreach ($old in @('g-wave0', 'g-c1', 'g-c2', 'g-c3', 'g-c4', 'g-c5', 'g-c6', 'g-c7', 'g-c8', 'g-c9', 'g-c10')) {
    if ($ids -contains $old) {
        $newStatus = if ($old -eq 'g-wave0') { 'done' } else { 'superseded' }
        & $exe goal set-status $old $newStatus @dbArgs | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "goal status update failed for $old" }
        Write-Host "[STATUS] $old -> $newStatus"
    }
}
$out = Join-Path $RepoRoot 'GOAL-QUEUE.md'
& $exe goal export-md --out $out @dbArgs | Out-Null
if ($LASTEXITCODE -ne 0) { throw "goal export failed" }
& $exe goal export-md --out $out --check @dbArgs | Out-Null
if ($LASTEXITCODE -ne 0) { throw "goal export check failed" }
Write-Host "[PASS] Active Normal-Contour goals and generated GOAL-QUEUE.md are in sync."
