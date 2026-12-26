#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [switch]$AllowPendingLocalRehearsal
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$manifestPath = Join-Path $RepoRoot 'environment-manifest.json'
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw 'environment-manifest.json is missing.' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if ($manifest.platform.mode -ne 'windows_only') { throw 'environment manifest must declare windows_only.' }
if ($manifest.archive.immutable -ne $true) { throw 'environment manifest archive must remain immutable.' }
$formal = [string]$manifest.toolchain.formal
if ($formal -notmatch 'Lean 4\.35\.0') { throw 'environment manifest formal toolchain must pin Lean 4.35.0.' }
if ($formal -notmatch '56a005855ea17e0b0958f73ec801ae140b0a1679') { throw 'environment manifest formal toolchain must record the Mathlib pilot pin.' }
$run = $manifest.ci.latest_confirmed_run
if ($null -eq $run) { throw 'environment manifest must record the latest confirmed CI run.' }
if ($run.conclusion -ne 'success') { throw 'environment manifest latest confirmed CI run is not success.' }
if ([string]$run.commit_sha -notmatch '^[0-9a-f]{40}$') { throw 'environment manifest latest confirmed run commit must be a 40-hex SHA.' }
if ([long]$run.run_id -le 0) { throw 'environment manifest latest confirmed run must carry a positive run_id.' }
if ([string]::IsNullOrWhiteSpace([string]$run.verified_on)) { throw 'environment manifest latest confirmed run must record verified_on.' }
$localRehearsal = [string]$manifest.ci.local_windows_11_validation
if ([string]::IsNullOrWhiteSpace($localRehearsal) -or $localRehearsal -match '^pending') {
    if ($AllowPendingLocalRehearsal) { Write-Warning 'Local Windows 11 rehearsal is still pending; allowed only for pre-rehearsal diagnostics.' }
    else { throw 'environment manifest local Windows 11 rehearsal is still pending.' }
}
$head = (& git -C $RepoRoot rev-parse HEAD 2>$null).Trim()
if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') { throw 'could not resolve repository HEAD for manifest snapshot check.' }
$shallow = (& git -C $RepoRoot rev-parse --is-shallow-repository 2>$null).Trim()
if ($shallow -eq 'true') { throw 'manifest snapshot ancestry check requires full git history; set actions/checkout fetch-depth: 0.' }
& git -C $RepoRoot merge-base --is-ancestor ([string]$run.commit_sha) $head 2>$null
if ($LASTEXITCODE -ne 0) { throw "confirmed CI snapshot $($run.commit_sha) is not an ancestor of HEAD $head." }
$headConfirmed = [string]$run.commit_sha -eq $head
if ($headConfirmed) {
    Write-Host "[PASS] Environment manifest CI snapshot matches HEAD ($head); local Windows 11 rehearsal recorded."
}
else {
    Write-Host "[PASS] Environment manifest CI snapshot $($run.commit_sha) is an ancestor of HEAD $head; later commits are locally verified, fresh CI is not claimed."
}
