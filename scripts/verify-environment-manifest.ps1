#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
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
if ([string]$run.note -notmatch 'later') { throw 'environment manifest must distinguish the confirmed CI snapshot from later unverified commits.' }
Write-Host '[PASS] Environment manifest declares current pinned toolchain, archive immutability, and confirmed CI snapshot.'
