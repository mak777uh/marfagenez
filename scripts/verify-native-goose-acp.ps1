[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Pinned, low-trust ACP conformance probe. The binary is executed only inside
# the adapter's zero-capability AppContainer workspace on an ephemeral runner.
$version = '1.64.0'
$archiveUri = 'https://github.com/aaif-goose/goose/releases/download/v1.64.0/goose-x86_64-pc-windows-msvc.zip'
$expectedSha256 = 'a02da1200886369806c601bc0772acfdd8da6814d20b936a6ff3928b6537ba60'
$repoRoot = Split-Path -Parent $PSScriptRoot
$project = Join-Path $repoRoot 'tests/Marfagenez.Harness.Acp.Tests/Marfagenez.Harness.Acp.Tests.csproj'
$temporaryRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('marfagenez-goose-acp-' + [Guid]::NewGuid().ToString('N'))
$archivePath = Join-Path $temporaryRoot 'goose.zip'
$extractPath = Join-Path $temporaryRoot 'extract'

try {
    New-Item -ItemType Directory -Path $temporaryRoot, $extractPath | Out-Null
    Invoke-WebRequest -Uri $archiveUri -OutFile $archivePath
    $actualSha256 = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualSha256 -ne $expectedSha256) {
        throw "Pinned Goose $version archive digest mismatch: $actualSha256"
    }
    Expand-Archive -LiteralPath $archivePath -DestinationPath $extractPath -Force
    $executable = Join-Path $extractPath 'goose-package/goose.exe'
    if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
        throw 'Pinned Goose archive did not contain goose-package/goose.exe.'
    }
    $reportedVersion = (& $executable --version | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $reportedVersion -notmatch [regex]::Escape($version)) {
        throw "Pinned Goose binary version mismatch: expected $version, got '$reportedVersion'."
    }
    Write-Host "[INFO] Running Goose $version ACP smoke in a zero-capability AppContainer."
    & dotnet run --project $project --configuration Release --no-restore -- --real-acp-smoke $executable
    if ($LASTEXITCODE -ne 0) { throw "Goose ACP smoke failed with exit code $LASTEXITCODE." }

    $gatewayPackage = $env:MFZ_TEST_MCP_GATEWAY_PACKAGE
    if ([string]::IsNullOrWhiteSpace($gatewayPackage) -or -not (Test-Path -LiteralPath $gatewayPackage -PathType Container)) {
        throw 'Published MCP Gateway package path is required for real Goose Gateway conformance.'
    }
    & dotnet run --project $project --configuration Release --no-restore -- --real-goose-gateway-smoke $executable $gatewayPackage
    if ($LASTEXITCODE -ne 0) { throw "Real Goose MCP Gateway smoke failed with exit code $LASTEXITCODE." }
}
finally {
    if (Test-Path -LiteralPath $temporaryRoot) {
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
