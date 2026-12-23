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
if ($LASTEXITCODE -ne 0 -or (($sdks -join [Environment]::NewLine) -notmatch '(?m)^10\.')) {
    throw '.NET 10 SDK is required to run the code-intelligence tests.'
}

& dotnet restore $project --force-evaluate
if ($LASTEXITCODE -ne 0) {
    throw "NuGet restore failed with exit code $LASTEXITCODE."
}

$lockFiles = @(
    (Join-Path $RepoRoot 'src/Marfagenez.CodeIntelligence/packages.lock.json'),
    (Join-Path $RepoRoot 'tests/Marfagenez.CodeIntelligence.Tests/packages.lock.json')
)
foreach ($lockFile in $lockFiles) {
    if (-not (Test-Path -LiteralPath $lockFile -PathType Leaf)) {
        throw "NuGet lock file was not generated: $lockFile"
    }
    Write-Host "=== LOCKFILE BEGIN: $(Split-Path -Leaf (Split-Path -Parent $lockFile)) ==="
    Get-Content -LiteralPath $lockFile -Raw -Encoding utf8 | Write-Output
    Write-Host "=== LOCKFILE END ==="
}

& dotnet run --project $project --configuration Release --no-launch-profile --no-restore
if ($LASTEXITCODE -ne 0) {
    throw "Code-intelligence tests failed with exit code $LASTEXITCODE."
}

Write-Host '[PASS] First-party code-intelligence snapshot tests passed.'

$entrypoint = Join-Path $RepoRoot 'run.ps1'
$entrypointArguments = @('code', 'inventory', '--workspace', $RepoRoot)
$jsonOutput = & $entrypoint @entrypointArguments 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "run.ps1 code inventory failed with exit code $LASTEXITCODE."
}

$jsonText = $jsonOutput -join [Environment]::NewLine
try {
    $snapshot = $jsonText | ConvertFrom-Json -ErrorAction Stop
}
catch {
    throw "The code inventory CLI did not return valid JSON: $($_.Exception.Message)"
}

if ([string]$snapshot.WorkspaceId -notmatch '^[0-9a-f]{64}$') {
    throw 'Inventory result is missing a stable hashed workspace identity.'
}
if ([string]$snapshot.SnapshotId -notmatch '^[0-9a-f]{64}$') {
    throw 'Inventory result is missing a content-derived snapshot identity.'
}
if (@($snapshot.Files | Where-Object { $_.RelativePath -match '^(?i:marfagenez1)/' }).Count -gt 0) {
    throw 'Inventory included the immutable marfagenez1 archive.'
}
if (@($snapshot.ExcludedPaths | Where-Object { $_.RelativePath -eq 'marfagenez1' }).Count -ne 1) {
    throw 'Inventory did not report the immutable archive exclusion.'
}
if ($jsonText.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Inventory output leaked the absolute workspace path.'
}

Write-Host '[PASS] run.ps1 code inventory returns a source-bound, archive-excluding JSON snapshot.'

$smokeIndexRoot = Join-Path $env:TEMP ("marfagenez-code-index-smoke-" + [Guid]::NewGuid().ToString("N"))
try {
    $indexArguments = @('code', 'index', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)
    $indexOutput = & $entrypoint @indexArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code index failed with exit code $LASTEXITCODE."
    }
    $indexText = $indexOutput -join [Environment]::NewLine
    $indexed = ($indexText | ConvertFrom-Json -ErrorAction Stop)
    if ($indexText.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase) -or
        $indexText.Contains($smokeIndexRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Index command output leaked an absolute workspace or index-root path.'
    }
    if ($indexed.Operation -ne 'indexed' -or -not $indexed.Status.HasActiveGeneration) {
        throw 'The index command did not publish an active generation.'
    }
    if ($indexed.Status.SnapshotId -ne $indexed.SnapshotId) {
        throw 'The index status is not bound to the returned source snapshot.'
    }

    $statusArguments = @('code', 'status', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)
    $statusOutput = & $entrypoint @statusArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code status failed with exit code $LASTEXITCODE."
    }
    $status = (($statusOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($status.Operation -ne 'status' -or $status.Status.GenerationId -ne $indexed.Status.GenerationId) {
        throw 'The status command did not read back the active generation.'
    }

    $coverageArguments = @('code', 'coverage', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)
    $coverageOutput = & $entrypoint @coverageArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code coverage failed with exit code $LASTEXITCODE."
    }
    $coverage = (($coverageOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    $roslynCoverage = @($coverage.Parsers | Where-Object { $_.ParserId -eq 'roslyn-csharp-5.13.0' })
    if ($coverage.Operation -ne 'coverage' -or $roslynCoverage.Count -ne 1 -or
        $roslynCoverage[0].SemanticContextState -ne 'PROJECT_CONFIGURATION_NOT_EVALUATED' -or
        $roslynCoverage[0].FilesParsed -lt 1) {
        throw 'Roslyn coverage or project-context provenance is missing.'
    }

    $symbolsArguments = @('code', 'symbols', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot, '--contains', 'CSharpIndexer', '--kind', 'NamedType', '--limit', '10')
    $symbolsOutput = & $entrypoint @symbolsArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code symbols failed with exit code $LASTEXITCODE."
    }
    $symbols = (($symbolsOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($symbols.Operation -ne 'symbols' -or
        -not ($symbols.Symbols | Where-Object { $_.Name -eq 'CSharpIndexer' -and $_.ProjectRoot -eq 'src/Marfagenez.CodeIntelligence' })) {
        throw 'Roslyn symbol search did not return the exact type and project locator.'
    }

    $callsArguments = @('code', 'calls', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot, '--symbol', 'Scan', '--limit', '20')
    $callsOutput = & $entrypoint @callsArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code calls failed with exit code $LASTEXITCODE."
    }
    $calls = (($callsOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($calls.Operation -ne 'calls' -or
        -not ($calls.Relations | Where-Object {
            $_.Relation.RelationKind -eq 'CALLS' -and
            $_.Relation.EvidenceRelativePath -eq 'src/Marfagenez.CodeIntelligence/Program.cs' -and
            $_.Relation.ResolutionState -eq 'COMPILER_RESOLVED'
        })) {
        throw 'Roslyn incoming-call query did not return the source-bound compiler-resolved call site.'
    }

    $filesArguments = @('code', 'files', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot, '--contains', 'CodeIndexStore.cs', '--limit', '10')
    $filesOutput = & $entrypoint @filesArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "run.ps1 code files failed with exit code $LASTEXITCODE."
    }
    $filesText = $filesOutput -join [Environment]::NewLine
    $fileSearch = $filesText | ConvertFrom-Json -ErrorAction Stop
    if ($fileSearch.Operation -ne 'files' -or
        $fileSearch.FreshnessState -ne 'NOT_RECHECKED' -or
        -not ($fileSearch.Files | Where-Object { $_.RelativePath -eq 'src/Marfagenez.CodeIntelligence/CodeIndexStore.cs' })) {
        throw 'The bounded file query did not return the expected locator and explicit freshness state.'
    }
    if ($filesText.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase) -or
        $filesText.Contains($smokeIndexRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'File search output leaked an absolute workspace or index-root path.'
    }

    $repeatOutput = & $entrypoint @indexArguments 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Repeated run.ps1 code index failed with exit code $LASTEXITCODE."
    }
    $repeated = (($repeatOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($repeated.Operation -ne 'unchanged' -or $repeated.Status.GenerationId -ne $indexed.Status.GenerationId) {
        throw 'Re-indexing an unchanged snapshot created a redundant generation.'
    }

    Write-Host '[PASS] CLI index/status/file-search/symbols/calls/coverage/unchanged flow uses the owned SQLite store.'
}
finally {
    if (Test-Path -LiteralPath $smokeIndexRoot) {
        Remove-Item -LiteralPath $smokeIndexRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
