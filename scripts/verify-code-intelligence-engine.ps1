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

& dotnet restore $project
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
    Write-Host '[TRACE] code index smoke command.'
    $indexOutput = & $entrypoint @indexArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $indexOutput -join [Environment]::NewLine
        throw "run.ps1 code index failed with exit code $LASTEXITCODE. Output: $diagnostic"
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

    $statusDatabasePath = Join-Path $smokeIndexRoot 'code-index.sqlite3'
    $statusHashBefore = (Get-FileHash -LiteralPath $statusDatabasePath -Algorithm SHA256).Hash
    $statusArguments = @('code', 'status', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)
    Write-Host '[TRACE] code status smoke command.'
    $statusOutput = & $entrypoint @statusArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $statusOutput -join [Environment]::NewLine
        throw "run.ps1 code status failed with exit code $LASTEXITCODE. Output: $diagnostic"
    }
    $status = (($statusOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($status.Operation -ne 'status' -or $status.Status.GenerationId -ne $indexed.Status.GenerationId) {
        throw 'The status command did not read back the active generation.'
    }

    $statusHashAfter = (Get-FileHash -LiteralPath $statusDatabasePath -Algorithm SHA256).Hash
    if ($statusHashBefore -ne $statusHashAfter) {
        throw 'The status command changed the SQLite database file.'
    }

    $coverageArguments = @('code', 'coverage', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)
    Write-Host '[TRACE] code coverage smoke command.'
    $coverageOutput = & $entrypoint @coverageArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $coverageOutput -join [Environment]::NewLine
        throw "run.ps1 code coverage failed with exit code $LASTEXITCODE. Output: $diagnostic"
    }
    $coverage = (($coverageOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    $roslynCoverage = @($coverage.Parsers | Where-Object { $_.ParserId -eq 'roslyn-csharp-5.13.0' })
    if ($coverage.Operation -ne 'coverage' -or $roslynCoverage.Count -ne 1 -or
        $roslynCoverage[0].SemanticContextState -ne 'PROJECT_CONFIGURATION_NOT_EVALUATED' -or
        $roslynCoverage[0].FilesParsed -lt 1) {
        throw 'Roslyn coverage or project-context provenance is missing.'
    }

    $symbolsArguments = @('code', 'symbols', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot, '--contains', 'CSharpIndexer', '--kind', 'NamedType', '--limit', '10')
    Write-Host '[TRACE] code symbols smoke command.'
    $symbolsOutput = & $entrypoint @symbolsArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $symbolsOutput -join [Environment]::NewLine
        throw "run.ps1 code symbols failed with exit code $LASTEXITCODE. Output: $diagnostic"
    }
    $symbols = (($symbolsOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($symbols.Operation -ne 'symbols' -or
        -not ($symbols.Symbols | Where-Object { $_.Name -eq 'CSharpIndexer' -and $_.ProjectRoot -eq 'src/Marfagenez.CodeIntelligence' })) {
        throw 'Roslyn symbol search did not return the exact type and project locator.'
    }

    $callsArguments = @('code', 'calls', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot, '--symbol', 'Scan', '--limit', '20')
    Write-Host '[TRACE] code calls smoke command.'
    $callsOutput = & $entrypoint @callsArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $callsOutput -join [Environment]::NewLine
        throw "run.ps1 code calls failed with exit code $LASTEXITCODE. Output: $diagnostic"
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
    Write-Host '[TRACE] code files smoke command.'
    $filesOutput = & $entrypoint @filesArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $filesOutput -join [Environment]::NewLine
        throw "run.ps1 code files failed with exit code $LASTEXITCODE. Output: $diagnostic"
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

    Write-Host '[TRACE] repeated code index smoke command.'
    $repeatOutput = & $entrypoint @indexArguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $diagnostic = $repeatOutput -join [Environment]::NewLine
        throw "Repeated run.ps1 code index failed with exit code $LASTEXITCODE. Output: $diagnostic"
    }
    $repeated = (($repeatOutput -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop)
    if ($repeated.Operation -ne 'unchanged' -or $repeated.Status.GenerationId -ne $indexed.Status.GenerationId) {
        throw 'Re-indexing an unchanged snapshot created a redundant generation.'
    }


    $mcpDatabasePath = Join-Path $smokeIndexRoot 'code-index.sqlite3'
    $mcpDatabaseHashBefore = (Get-FileHash -LiteralPath $mcpDatabasePath -Algorithm SHA256).Hash
    $entrypoint = Join-Path $RepoRoot 'run.ps1'
    $pwsh = (Get-Command pwsh -ErrorAction Stop).Source
    $processInfo = [System.Diagnostics.ProcessStartInfo]::new()
    $processInfo.FileName = $pwsh
    $processInfo.UseShellExecute = $false
    $processInfo.RedirectStandardInput = $true
    $processInfo.RedirectStandardOutput = $true
    $processInfo.RedirectStandardError = $true
    foreach ($argument in @('-NoLogo', '-NoProfile', '-File', $entrypoint, 'code', 'mcp', '--workspace', $RepoRoot, '--index-root', $smokeIndexRoot)) {
        [void]$processInfo.ArgumentList.Add($argument)
    }

    $mcpProcess = [System.Diagnostics.Process]::new()
    $mcpProcess.StartInfo = $processInfo
    if (-not $mcpProcess.Start()) {
        throw 'Failed to start the read-only MCP process.'
    }
    $stdoutTask = $mcpProcess.StandardOutput.ReadToEndAsync()
    $stderrTask = $mcpProcess.StandardError.ReadToEndAsync()
    $mcpRequests = @(
        '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"ci-smoke","version":"1"}}}',
        '{"jsonrpc":"2.0","method":"notifications/initialized"}',
        '{"jsonrpc":"2.0","id":2,"method":"tools/list"}',
        '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"code.status","arguments":{}}}',
        '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"code.symbols","arguments":{"contains":"CSharpIndexer","kind":"NamedType","limit":10}}}',
        '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"code.index","arguments":{}}}'
    )
    foreach ($request in $mcpRequests) {
        $mcpProcess.StandardInput.WriteLine($request)
    }
    $mcpProcess.StandardInput.Close()

    if (-not $mcpProcess.WaitForExit(30000)) {
        $mcpProcess.Kill($true)
        throw 'Read-only MCP stdio process exceeded its 30-second test bound.'
    }
    $mcpStdout = $stdoutTask.GetAwaiter().GetResult()
    $mcpStderr = $stderrTask.GetAwaiter().GetResult()
    if ($mcpProcess.ExitCode -ne 0) {
        throw "Read-only MCP process exited with $($mcpProcess.ExitCode): $mcpStderr"
    }

    $mcpResponses = @($mcpStdout -split '\r?\n' | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($mcpResponses.Count -ne 5) {
        throw "MCP stdio returned $($mcpResponses.Count) JSON-RPC responses; expected 5."
    }
    $mcpJson = @($mcpResponses | ForEach-Object { $_ | ConvertFrom-Json -ErrorAction Stop })
    if ($mcpJson[0].result.protocolVersion -ne '2025-11-25') {
        throw 'MCP initialize did not negotiate the requested protocol version.'
    }
    $mcpToolNames = @($mcpJson[1].result.tools | ForEach-Object { $_.name })
    if (-not ($mcpToolNames -contains 'code.status') -or
        -not ($mcpToolNames -contains 'code.symbols') -or
        -not ($mcpToolNames -contains 'code.calls') -or
        -not ($mcpToolNames -contains 'code.references') -or
        -not ($mcpToolNames -contains 'code.coverage') -or
        -not ($mcpToolNames -contains 'code.files') -or
        ($mcpToolNames -contains 'code.index')) {
        throw 'MCP exposed an incomplete or over-privileged tool list.'
    }
    $mcpSymbolPayload = $mcpJson[2].result.content[0].text | ConvertFrom-Json -ErrorAction Stop
    if (-not $mcpSymbolPayload.status.hasActiveGeneration) {
        throw 'MCP code.status did not return the active generation.'
    }
    $mcpSymbolsPayload = $mcpJson[3].result.content[0].text | ConvertFrom-Json -ErrorAction Stop
    if (-not ($mcpSymbolsPayload.symbols | Where-Object { $_.name -eq 'CSharpIndexer' })) {
        throw 'MCP code.symbols did not return the CSharpIndexer declaration.'
    }
    if (-not $mcpJson[4].result.isError) {
        throw 'MCP accepted the forbidden code.index administrative tool.'
    }
    if ($mcpStdout.Contains($RepoRoot, [System.StringComparison]::OrdinalIgnoreCase) -or
        $mcpStdout.Contains($smokeIndexRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'MCP stdout disclosed an absolute workspace or index-root path.'
    }

    $mcpDatabaseHashAfter = (Get-FileHash -LiteralPath $mcpDatabasePath -Algorithm SHA256).Hash
    if ($mcpDatabaseHashBefore -ne $mcpDatabaseHashAfter) {
        throw 'Read-only MCP changed the SQLite database file.'
    }
    Write-Host '[PASS] MCP stdio initialize/tools/list/tools/call runs read-only and rejects index administration.'
    Write-Host '[PASS] CLI index/status/file-search/symbols/calls/coverage/unchanged flow uses the owned SQLite store.'
}
finally {
    if (Test-Path -LiteralPath $smokeIndexRoot) {
        Remove-Item -LiteralPath $smokeIndexRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
