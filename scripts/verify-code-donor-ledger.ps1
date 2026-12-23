[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-DonorCondition {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
    Write-Host "[PASS] $Message"
}

$ledgerPath = Join-Path $RepoRoot 'third_party/COMPONENT-LEDGER.json'
if (-not (Test-Path -LiteralPath $ledgerPath -PathType Leaf)) {
    throw 'third_party/COMPONENT-LEDGER.json is missing.'
}

$ledger = Get-Content -LiteralPath $ledgerPath -Raw -Encoding utf8 | ConvertFrom-Json -Depth 100
Assert-DonorCondition ($ledger.schema_version -eq 1) 'Donor ledger schema version is supported.'
Assert-DonorCondition ($ledger.reviewed_as_of -match '^\d{4}-\d{2}-\d{2}$') 'Donor ledger has an explicit review date.'

$allowed = @($ledger.policy.default_core_license_allowlist | ForEach-Object { [string]$_ })
Assert-DonorCondition ($allowed.Count -gt 0) 'Default-core license allowlist is non-empty.'
$excluded = @($ledger.policy.excluded_from_default_core | ForEach-Object { [string]$_ })
Assert-DonorCondition ($excluded -contains 'NOASSERTION' -and $excluded -contains 'PolyForm-Noncommercial-1.0.0') 'Unknown and non-commercial-only source licenses are explicitly excluded.'

$sourceIds = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$sourceById = @{}
foreach ($source in @($ledger.sources)) {
    $id = [string]$source.id
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace($id)) 'Every donor has an id.'
    Assert-DonorCondition ($sourceIds.Add($id)) "Donor id is unique: $id"
    Assert-DonorCondition ([string]$source.repository -match '^https://github\.com/[^/]+/[^/]+$') "Repository URL is canonical for $id"
    Assert-DonorCondition ([string]$source.pinned_commit -match '^[0-9a-f]{40}$') "Exact 40-character source commit is pinned for $id"
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace([string]$source.license_spdx)) "Top-level license status is recorded for $id"
    Assert-DonorCondition ([string]$source.license_evidence -match '^https://') "License evidence URL is recorded for $id"
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace([string]$source.license_scope)) "License scope/caveat is recorded for $id"
    Assert-DonorCondition (@($source.candidate_components).Count -gt 0) "Candidate component paths/roles are recorded for $id"
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace([string]$source.decision)) "Disposition is recorded for $id"
    $sourceById[$id] = $source
}

Assert-DonorCondition (@($ledger.sources).Count -ge 5) 'Donor ledger contains a meaningful multi-repository comparison.'
Assert-DonorCondition (@($ledger.reuse_decisions.PSObject.Properties).Count -ge 8) 'Component-level reuse decisions are recorded for the donor portfolio.'
Assert-DonorCondition ([string]$ledger.source_reuse_status -match '^No third-party source files have been copied') 'Current source-copy baseline is explicit and auditable.'

$dependencies = @($ledger.build_dependencies)
Assert-DonorCondition ($dependencies.Count -gt 0) 'Exact build dependency versions and licenses are recorded.'
$dependencyIds = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
foreach ($dependency in $dependencies) {
    $packageId = [string]$dependency.package_id
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace($packageId)) 'Build dependency has a package id.'
    Assert-DonorCondition ($dependencyIds.Add($packageId)) "Build dependency id is unique: $packageId"
    Assert-DonorCondition ([string]$dependency.version -match '^\d+\.\d+\.\d+') "Exact build dependency version is pinned: $packageId"
    Assert-DonorCondition ($allowed -contains [string]$dependency.license_spdx) "Build dependency license is approved: $packageId"
    Assert-DonorCondition ([string]$dependency.package_url -match '^https://www\.nuget\.org/packages/') "NuGet package provenance is recorded: $packageId"
    Assert-DonorCondition ([string]$dependency.license_evidence -match '^https://') "Build dependency license evidence is recorded: $packageId"
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace([string]$dependency.role)) "Build dependency role is described: $packageId"
    Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace([string]$dependency.reason)) "Build dependency rationale is recorded: $packageId"
}

$dependencyById = @{}
foreach ($dependency in $dependencies) {
    $dependencyById[[string]$dependency.package_id] = [string]$dependency.version
}

foreach ($lockRelativePath in @(
    'src/Marfagenez.CodeIntelligence/packages.lock.json',
    'tests/Marfagenez.CodeIntelligence.Tests/packages.lock.json'
)) {
    $lockPath = Join-Path $RepoRoot $lockRelativePath
    Assert-DonorCondition (Test-Path -LiteralPath $lockPath -PathType Leaf) "NuGet lockfile exists: $lockRelativePath"
    $lock = Get-Content -LiteralPath $lockPath -Raw -Encoding utf8 | ConvertFrom-Json -Depth 100
    Assert-DonorCondition ($null -ne $lock.dependencies) "NuGet lockfile has dependency graph: $lockRelativePath"

    foreach ($target in $lock.dependencies.PSObject.Properties) {
        foreach ($packageProperty in $target.Value.PSObject.Properties) {
            $packageId = [string]$packageProperty.Name
            $package = $packageProperty.Value
            if ([string]$package.type -eq 'Project') {
                continue
            }

            $resolved = [string]$package.resolved
            Assert-DonorCondition (-not [string]::IsNullOrWhiteSpace($resolved)) "NuGet lock entry has a resolved version: $packageId"
            Assert-DonorCondition ($dependencyById.ContainsKey($packageId)) "NuGet lock entry has a reviewed license record: $packageId"
            Assert-DonorCondition ($dependencyById[$packageId] -eq $resolved) "NuGet lock version matches the reviewed ledger: $packageId / $resolved"
        }
    }
}

$imports = @($ledger.imports)
if ($ledger.policy.no_donor_source_copied_yet -eq $true) {
    Assert-DonorCondition ($imports.Count -eq 0) 'Ledger claims no source intake and import list is empty.'
}

foreach ($import in $imports) {
    $sourceId = [string]$import.source_id
    Assert-DonorCondition ($sourceById.ContainsKey($sourceId)) "Imported source exists in donor ledger: $sourceId"
    $source = $sourceById[$sourceId]
    Assert-DonorCondition ([string]$import.source_commit -eq [string]$source.pinned_commit) "Imported source commit matches its reviewed pin: $sourceId"
    $license = [string]$import.license_spdx
    Assert-DonorCondition ($allowed -contains $license -and -not ($excluded -contains $license)) "Imported license is approved for the default core: $sourceId / $license"
    Assert-DonorCondition (@($import.files).Count -gt 0) "Imported component lists exact source files: $sourceId"
    $noticePath = Join-Path $RepoRoot ([string]$import.license_notice)
    $upstreamPath = Join-Path $RepoRoot ([string]$import.upstream_manifest)
    Assert-DonorCondition (Test-Path -LiteralPath $noticePath -PathType Leaf) "Upstream license notice is retained: $sourceId"
    Assert-DonorCondition (Test-Path -LiteralPath $upstreamPath -PathType Leaf) "UPSTREAM.md attribution manifest is retained: $sourceId"

    foreach ($file in @($import.files)) {
        $targetRelative = ([string]$file.target_path).Replace('/', '\')
        $requiredPrefix = "third_party\$sourceId\"
        Assert-DonorCondition ($targetRelative.StartsWith($requiredPrefix, [System.StringComparison]::OrdinalIgnoreCase)) "Imported file remains isolated under third_party/$sourceId/"
        Assert-DonorCondition ([string]$file.upstream_path -match '^[^/].*' -and ([string]$file.upstream_path).IndexOf('..', [System.StringComparison]::Ordinal) -lt 0) "Upstream path is repository-relative and traversal-free: $sourceId"
        Assert-DonorCondition ([string]$file.upstream_sha256 -match '^[0-9a-f]{64}$') "Exact upstream file SHA-256 is recorded: $sourceId"
        Assert-DonorCondition ([string]$file.target_sha256 -match '^[0-9a-f]{64}$') "Imported file SHA-256 is recorded: $sourceId"
        Assert-DonorCondition ($allowed -contains [string]$file.license_spdx) "Per-file license is approved: $sourceId / $($file.upstream_path)"
        $targetPath = Join-Path $RepoRoot $targetRelative
        Assert-DonorCondition (Test-Path -LiteralPath $targetPath -PathType Leaf) "Imported file exists: $targetRelative"
        $actualHash = (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash.ToLowerInvariant()
        Assert-DonorCondition ($actualHash -eq [string]$file.target_sha256) "Imported file hash matches its ledger record: $targetRelative"
    }
}

if ($imports.Count -eq 0) {
    Write-Host '[INFO] No donor code has been copied. Candidate pins do not authorize copying.'
}
Write-Host "Donor ledger verified: $(@($ledger.sources).Count) sources, $($imports.Count) imported components."
