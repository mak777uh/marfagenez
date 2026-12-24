[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$testProject = Join-Path $RepoRoot 'tests/Marfagenez.Harness.McpGateway.Tests/Marfagenez.Harness.McpGateway.Tests.csproj'
$gatewayProject = Join-Path $RepoRoot 'src/Marfagenez.Harness.McpGateway/Marfagenez.Harness.McpGateway.csproj'
if (-not (Test-Path -LiteralPath $testProject -PathType Leaf) -or
    -not (Test-Path -LiteralPath $gatewayProject -PathType Leaf)) {
    throw 'MCP gateway project or tests are missing.'
}

& dotnet restore $testProject
if ($LASTEXITCODE -ne 0) {
    throw "MCP gateway test restore failed with exit code $LASTEXITCODE."
}
& dotnet run --project $testProject --configuration Release --no-launch-profile --no-restore
if ($LASTEXITCODE -ne 0) {
    throw "MCP gateway transport tests failed with exit code $LASTEXITCODE."
}

$publishRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('marfagenez-mcp-gateway-' + [guid]::NewGuid().ToString('N'))
try {
    & dotnet publish $gatewayProject --configuration Release --no-restore --self-contained true --output $publishRoot
    if ($LASTEXITCODE -ne 0) {
        throw "MCP gateway publish failed with exit code $LASTEXITCODE."
    }
    $executable = Join-Path $publishRoot 'Marfagenez.Harness.McpGateway.exe'
    if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
        throw 'Self-contained Windows MCP gateway executable was not produced.'
    }
    Write-Host '[PASS] Self-contained Windows MCP gateway executable published.'
}
finally {
    if (Test-Path -LiteralPath $publishRoot -PathType Container) {
        Remove-Item -LiteralPath $publishRoot -Recurse -Force
    }
}
Write-Host '[PASS] MCP gateway transport and publish checks.'
