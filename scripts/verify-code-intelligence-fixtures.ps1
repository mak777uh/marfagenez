#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-Check {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "Code-intelligence fixture validation failed: $Message" }
    Write-Host "[PASS] $Message"
}

$repoRootPath = (Resolve-Path -LiteralPath $RepoRoot).Path
$corpusRoot = Join-Path $repoRootPath 'evals/code-intelligence'
$manifestPath = Join-Path $corpusRoot 'manifest.json'
Assert-Check (Test-Path -LiteralPath $manifestPath -PathType Leaf) 'Open code-intelligence manifest exists.'

$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
Assert-Check ([int]$manifest.schema_version -eq 1) 'Fixture manifest schema version is supported.'
Assert-Check ($manifest.corpus_id -eq 'MARFAGENEZ-CI-OPEN-001') 'Fixture corpus identity is stable.'
Assert-Check ($manifest.status -eq 'author_reviewed_not_independently_reviewed') 'Ground-truth status does not claim independent review.'
Assert-Check ($manifest.line_endings -eq 'LF') 'Fixture line-ending policy is explicit.'

$fixtureRoot = Join-Path $repoRootPath ([string]$manifest.fixture_root)
Assert-Check (Test-Path -LiteralPath $fixtureRoot -PathType Container) 'Fixture root exists.'
$fixtureRootResolved = (Resolve-Path -LiteralPath $fixtureRoot).Path
$fixturePrefix = $fixtureRootResolved.TrimEnd([char[]]@('\', '/')) + [System.IO.Path]::DirectorySeparatorChar

$fileMap = @{}
foreach ($entry in @($manifest.files)) {
    $relative = [string]$entry.path
    Assert-Check (-not [string]::IsNullOrWhiteSpace($relative)) 'Fixture file path is non-empty.'
    Assert-Check (($relative -notmatch '(^|[\\/])\.\.([\\/]|$)') -and -not [System.IO.Path]::IsPathRooted($relative)) "Fixture path is repository-relative: $relative"
    $candidate = Join-Path $fixtureRootResolved $relative
    Assert-Check (Test-Path -LiteralPath $candidate -PathType Leaf) "Fixture source exists: $relative"
    $resolved = (Resolve-Path -LiteralPath $candidate).Path
    Assert-Check ($resolved.StartsWith($fixturePrefix, [System.StringComparison]::OrdinalIgnoreCase)) "Fixture source stays under fixture root: $relative"
    $actualHash = (Get-FileHash -LiteralPath $resolved -Algorithm SHA256).Hash.ToLowerInvariant()
    Assert-Check ($actualHash -eq ([string]$entry.sha256).ToLowerInvariant()) "Fixture SHA-256 matches: $relative"
    $lineCount = ([System.IO.File]::ReadAllLines($resolved)).Count
    Assert-Check ($lineCount -eq [int]$entry.line_count) "Fixture line count matches: $relative"
    Assert-Check (-not $fileMap.ContainsKey($relative)) "Fixture path is unique: $relative"
    $fileMap[$relative] = @{ Path = $resolved; Lines = $lineCount }
}

$mutationMap = @{}
$mutationRoot = Join-Path $corpusRoot 'mutations'
Assert-Check (Test-Path -LiteralPath $mutationRoot -PathType Container) 'Mutation fixture root exists.'
$mutationPrefix = (Resolve-Path -LiteralPath $mutationRoot).Path.TrimEnd([char[]]@('\', '/')) + [System.IO.Path]::DirectorySeparatorChar
foreach ($entry in @($manifest.mutation_files)) {
    $relative = [string]$entry.path
    Assert-Check (-not [string]::IsNullOrWhiteSpace($relative)) 'Mutation file path is non-empty.'
    Assert-Check (($relative -notmatch '(^|[\\/])\.\.([\\/]|$)') -and -not [System.IO.Path]::IsPathRooted($relative)) "Mutation path is repository-relative: $relative"
    $candidate = Join-Path $corpusRoot $relative
    Assert-Check (Test-Path -LiteralPath $candidate -PathType Leaf) "Mutation fixture exists: $relative"
    $resolved = (Resolve-Path -LiteralPath $candidate).Path
    Assert-Check ($resolved.StartsWith($mutationPrefix, [System.StringComparison]::OrdinalIgnoreCase)) "Mutation fixture stays under mutation root: $relative"
    $actualHash = (Get-FileHash -LiteralPath $resolved -Algorithm SHA256).Hash.ToLowerInvariant()
    Assert-Check ($actualHash -eq ([string]$entry.sha256).ToLowerInvariant()) "Mutation SHA-256 matches: $relative"
    $lineCount = ([System.IO.File]::ReadAllLines($resolved)).Count
    Assert-Check ($lineCount -eq [int]$entry.line_count) "Mutation line count matches: $relative"
    Assert-Check (-not $mutationMap.ContainsKey($relative)) "Mutation path is unique: $relative"
    $mutationMap[$relative] = @{ Path = $resolved; Lines = $lineCount }
}

function Test-Locator {
    param(
        [object]$Locator,
        [hashtable]$RegularFiles,
        [hashtable]$MutationFiles
    )
    $path = [string]$Locator.path
    Assert-Check (-not [string]::IsNullOrWhiteSpace([string]$Locator.symbol)) "Locator symbol is present: $path"
    $line = [int]$Locator.line
    if ($RegularFiles.ContainsKey($path)) {
        Assert-Check (($line -ge 1) -and ($line -le $RegularFiles[$path].Lines)) "Source locator is in range: $path line $line"
    }
    elseif ($MutationFiles.ContainsKey($path)) {
        Assert-Check (($line -ge 1) -and ($line -le $MutationFiles[$path].Lines)) "Mutation locator is in range: $path line $line"
    }
    else {
        throw "Code-intelligence fixture validation failed: locator references an unregistered path: $path"
    }
}

$caseIds = @{}
foreach ($case in @($manifest.cases)) {
    $id = [string]$case.id
    Assert-Check ($id -match '^CI-[A-Z0-9-]+$') "Case ID is well-formed: $id"
    Assert-Check (-not $caseIds.ContainsKey($id)) "Case ID is unique: $id"
    $caseIds[$id] = $true
    Assert-Check (-not [string]::IsNullOrWhiteSpace([string]$case.query)) "Case query is present: $id"
    Assert-Check (-not [string]::IsNullOrWhiteSpace([string]$case.language)) "Case language is present: $id"

    $relations = @($case.expected_relations)
    $candidates = @()
    if ($case.PSObject.Properties.Name -contains 'expected_candidates') {
        $candidates = @($case.expected_candidates)
    }

    switch ([string]$case.expected_state) {
        'exact' {
            Assert-Check ($relations.Count -gt 0) "Exact case has at least one expected relation: $id"
            Assert-Check ($candidates.Count -eq 0) "Exact case has no ambiguous candidate list: $id"
            foreach ($relation in $relations) {
                Assert-Check (@('CALLS', 'IMPLEMENTS', 'REFERENCES', 'DOC_REFERENCES') -contains [string]$relation.kind) "Relation kind is supported: $id / $($relation.kind)"
                Test-Locator -Locator $relation.from -RegularFiles $fileMap -MutationFiles $mutationMap
                Test-Locator -Locator $relation.to -RegularFiles $fileMap -MutationFiles $mutationMap
            }
        }
        'ambiguous' {
            Assert-Check ($relations.Count -eq 0) "Ambiguous case does not assert a unique edge: $id"
            Assert-Check ($candidates.Count -ge 2) "Ambiguous case lists at least two candidates: $id"
            Assert-Check ($case.abstention_required -eq $true) "Ambiguous case requires abstention: $id"
            foreach ($candidate in $candidates) {
                Test-Locator -Locator $candidate -RegularFiles $fileMap -MutationFiles $mutationMap
            }
        }
        'unresolved' {
            Assert-Check ($relations.Count -eq 0) "Unresolved case asserts no edge: $id"
            Assert-Check ($candidates.Count -eq 0) "Unresolved case has no invented candidates: $id"
            Assert-Check ($case.abstention_required -eq $true) "Unresolved case requires abstention: $id"
        }
        'no_relation' {
            Assert-Check ($relations.Count -eq 0) "Negative control contains no expected call edge: $id"
            Assert-Check (@($case.scope).Count -gt 0) "Negative control has an explicit local scope: $id"
            foreach ($locator in @($case.scope)) {
                Test-Locator -Locator $locator -RegularFiles $fileMap -MutationFiles $mutationMap
            }
        }
        'stale' {
            Assert-Check ($relations.Count -eq 0) "Stale case does not accept an old index as current: $id"
            Assert-Check ($null -ne $case.mutation) "Stale case defines an edit fixture: $id"
            $mutation = $case.mutation
            Assert-Check ($mutation.index_state_before_refresh -eq 'stale') "Stale-case pre-refresh status is explicit: $id"
            Assert-Check ($fileMap.ContainsKey([string]$mutation.base_path)) "Stale-case base source is registered: $id"
            $baseEntries = @($manifest.files | Where-Object { $_.path -eq $mutation.base_path })
            Assert-Check (($baseEntries.Count -eq 1) -and ($mutation.base_sha256 -eq $baseEntries[0].sha256)) "Stale-case base hash matches source manifest: $id"
            Assert-Check ($mutationMap.ContainsKey([string]$mutation.replacement_path)) "Stale-case replacement is registered: $id"
            $replacementEntries = @($manifest.mutation_files | Where-Object { $_.path -eq $mutation.replacement_path })
            Assert-Check (($replacementEntries.Count -eq 1) -and ($mutation.replacement_sha256 -eq $replacementEntries[0].sha256)) "Stale-case replacement hash matches manifest: $id"
            Test-Locator -Locator $mutation.changed_source -RegularFiles $fileMap -MutationFiles $mutationMap
            Test-Locator -Locator $mutation.expected_before_refresh.from -RegularFiles $fileMap -MutationFiles $mutationMap
            Test-Locator -Locator $mutation.expected_before_refresh.to -RegularFiles $fileMap -MutationFiles $mutationMap
            Test-Locator -Locator $mutation.expected_after_refresh.from -RegularFiles $fileMap -MutationFiles $mutationMap
            Test-Locator -Locator $mutation.expected_after_refresh.to -RegularFiles $fileMap -MutationFiles $mutationMap
            Assert-Check ($mutation.expected_before_refresh.kind -eq 'CALLS') "Stale-case prior edge is explicit: $id"
            Assert-Check ($mutation.expected_after_refresh.kind -eq 'CALLS') "Stale-case post-refresh edge is explicit: $id"
        }
        default { throw "Code-intelligence fixture validation failed: unsupported expected_state for $id" }
    }
}

Assert-Check ($fileMap.Count -ge 5) 'Fixture corpus spans multiple source artifacts.'
Assert-Check (@($manifest.cases).Count -ge 8) 'Fixture corpus has a useful minimum number of cases.'
Write-Host "Code-intelligence fixture corpus verified: $(@($manifest.cases).Count) cases, $($fileMap.Count) source files, $($mutationMap.Count) mutation files."
