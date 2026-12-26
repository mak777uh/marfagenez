[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$DatabasePath = 'C:\MarfagenezData\workbench.db',
    [string]$Exe = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($Exe)) { $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe' }
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Workbench executable not found: $Exe" }
if (-not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) { Write-Host '[SKIP] Goal-queue consistency gate: DB not found.'; exit 0 }
$metaPath = Join-Path $RepoRoot 'spec/goal-gate-metadata.json'
if (-not (Test-Path -LiteralPath $metaPath -PathType Leaf)) { throw "Goal gate metadata missing: $metaPath" }
$metadata = Get-Content -LiteralPath $metaPath -Raw | ConvertFrom-Json
$rawGoals = & $Exe goal list --all --db $DatabasePath 2>&1
if ($LASTEXITCODE -ne 0) { throw "goal list failed: $($rawGoals -join "`n")" }
$goals = ($rawGoals -join "`n") | ConvertFrom-Json
$byId = @{}
foreach ($g in $goals) { $byId[$g.id] = $g }
$expectedIds = @($metadata.goals.PSObject.Properties.Name)
$present = @($expectedIds | Where-Object { $byId.ContainsKey($_) })
if ($present.Count -eq 0) { Write-Host '[SKIP] Goal-queue consistency gate: queue goals not present in this DB.'; exit 0 }
$errors = New-Object System.Collections.Generic.List[string]
foreach ($id in $expectedIds) {
    if (-not $byId.ContainsKey($id)) { $errors.Add("missing goal: $id"); continue }
    $g = $byId[$id]
    $emp = $metadata.goals.$id
    $expectedDeps = @($emp.trigger_deps | Sort-Object)
    $actualDeps = @()
    if ($null -ne $g.deps_json) { $actualDeps = @((ConvertFrom-Json $g.deps_json) | Sort-Object) }
    if (($expectedDeps -join ',') -ne ($actualDeps -join ',')) { $errors.Add("goal $id dependency mismatch: expected [$($expectedDeps -join ',')], actual [$($actualDeps -join ',')]") }
    if ($null -ne $emp.priority -and [int]$g.priority -ne [int]$emp.priority) { $errors.Add("goal $id priority mismatch: expected $($emp.priority), actual $($g.priority)") }
    $text = [string]$g.title + "`n" + [string]$g.source
    $forbiddenProperty = $emp.PSObject.Properties['forbidden_patterns']
    if ($null -ne $forbiddenProperty -and $null -ne $forbiddenProperty.Value) {
        foreach ($pattern in @($forbiddenProperty.Value)) {
            if ($text -match $pattern) { $errors.Add("goal $id contains stale/contradictory phrase matching /$pattern/") }
        }
    }
}
if ($errors.Count -gt 0) {
    $errors | ForEach-Object { Write-Host "[FAIL] $_" }
    throw 'Goal-queue consistency gate failed'
}
Write-Host "[PASS] Goal-queue consistency gate: $($expectedIds.Count) goals match trigger_deps, priority and forbidden stale-phrase checks."
exit 0
