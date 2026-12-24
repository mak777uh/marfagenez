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
    @{ id = 'g-wave0'; title = 'Wave 0 — integrity foundation after audit'; priority = 5; deps = ''; source = 'GOAL-QUEUE.md#wave-0' },
    @{ id = 'g-c3'; title = 'C3 — backup/restore, integrity and crash safety'; priority = 15; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c3' },
    @{ id = 'g-c1'; title = 'C1 — code map integration, freshness and map-digest'; priority = 20; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c1' },
    @{ id = 'g-c4'; title = 'C4 — Workbench lifecycle, ownership and context bundle'; priority = 25; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c4' },
    @{ id = 'g-c2'; title = 'C2 — MCP stdio facade and universal adapter'; priority = 30; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c2' },
    @{ id = 'g-c5'; title = 'C5 — Audit Ledger full coverage'; priority = 35; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c5' },
    @{ id = 'g-c6'; title = 'C6 — MathGraph format from first principles and selective import'; priority = 40; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c6' },
    @{ id = 'g-c7'; title = 'C7 — Scientific/Publication graph from first principles'; priority = 45; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c7' },
    @{ id = 'g-c8'; title = 'C8 — laboratory runner and resource selection'; priority = 50; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c8' },
    @{ id = 'g-c9'; title = 'C9 — impact, practical utility and metrics'; priority = 60; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c9' },
    @{ id = 'g-c10'; title = 'C10 — queue as data and operations'; priority = 70; deps = 'g-wave0'; source = 'GOAL-QUEUE.md#c10' }
)
foreach ($goal in $goals) {
    if ($ids -contains $goal.id) { Write-Host "[SKIP] $($goal.id) already exists"; continue }
    $addArgs = @('goal', 'add', $goal.title, '--id', $goal.id, '--type', 'contour', '--priority', "$($goal.priority)", '--source', $goal.source)
    if ($goal.deps) { $addArgs += @('--deps', $goal.deps) }
    & $exe @addArgs @dbArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "goal add failed for $($goal.id)" }
    Write-Host "[ADD] $($goal.id)"
}
Write-Host "[PASS] Normal-contour queue imported into Workbench goal table."
