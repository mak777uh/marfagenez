[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$BundleDir = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = 'system'

if ([string]::IsNullOrWhiteSpace($BundleDir)) { $BundleDir = Join-Path $RepoRoot 'proof-artifact' }
$bundle = [IO.Path]::GetFullPath($BundleDir)
$db = Join-Path $bundle 'checker.db'
$shaFile = Join-Path $bundle 'artifact-sha.txt'
$project = Join-Path $RepoRoot 'pilots/def11-organization'
if (-not (Test-Path -LiteralPath $db -PathType Leaf)) { throw "Artifact bundle database not found: $db" }
if (-not (Test-Path -LiteralPath $shaFile -PathType Leaf)) { throw "Artifact SHA manifest not found: $shaFile" }
$artifactSha = (Get-Content -LiteralPath $shaFile -Raw).Trim()
if ($artifactSha -notmatch '^[0-9a-f]{64}$') { throw 'Artifact bundle has no valid artifact-sha256.' }
$projectFile = Join-Path $RepoRoot 'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj'
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    $build = & dotnet build $projectFile -c Release --nologo 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Workbench build failed: $($build -join [Environment]::NewLine)" }
}
$out = & $exe math proof replay-artifact $artifactSha --project $project --db $db 2>&1
if ($LASTEXITCODE -ne 0) { throw "external artifact replay failed: $($out -join [Environment]::NewLine)" }
$text = $out -join [Environment]::NewLine
if ($text -notmatch '"axioms_match"\s*:\s*true') { throw "external artifact replay did not confirm axioms match: $text" }
Write-Host "[PASS] External Lean verification artifact replay: $text"
exit 0
