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

$entrypoint = Join-Path $RepoRoot 'run.ps1'
$jsonOutput = & $entrypoint code inventory --workspace $RepoRoot 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "run.ps1 code inventory failed with exit code $LASTEXITCODE."
}

$jsonText = $jsonOutput -join "`n"
try {
    $snapshot = $jsonText | ConvertFrom-Json -ErrorAction Stop
}
catch {
    throw "The code inventory CLI did not return valid JSON: $($_.Exception.Message)"
}

if ([string]$snapshot.workspaceId -notmatch '^[0-9a-f]{64}
    throw 'Inventory result is missing a stable hashed workspace identity.'
}
if ([string]$snapshot.snapshotId -notmatch '^[0-9a-f]{64}) {
    throw 'Inventory result is missing a content-derived snapshot identity.'
}
if (@($snapshot.files | Where-Object { $_.relativePath -match '^(?i:marfagenez1)/' }).Count -gt 0) {
    throw 'Inventory included the immutable marfagenez1 archive.'
}
if (@($snapshot.excludedPaths | Where-Object { $_.relativePath -eq 'marfagenez1' }).Count -ne 1) {
    throw 'Inventory did not report the immutable archive exclusion.'
}
if ($jsonText.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Inventory output leaked the absolute workspace path.'
}

Write-Host '[PASS] run.ps1 code inventory returns a source-bound, archive-excluding JSON snapshot.'
) {
    throw 'Inventory result is missing a stable hashed workspace identity.'
}
if ([string]$snapshot.snapshotId -notmatch '^[0-9a-f]{64}) {
    throw 'Inventory result is missing a content-derived snapshot identity.'
}
if (@($snapshot.files | Where-Object { $_.relativePath -match '^(?i:marfagenez1)/' }).Count -gt 0) {
    throw 'Inventory included the immutable marfagenez1 archive.'
}
if (@($snapshot.excludedPaths | Where-Object { $_.relativePath -eq 'marfagenez1' }).Count -ne 1) {
    throw 'Inventory did not report the immutable archive exclusion.'
}
if ($jsonText.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Inventory output leaked the absolute workspace path.'
}

Write-Host '[PASS] run.ps1 code inventory returns a source-bound, archive-excluding JSON snapshot.'
