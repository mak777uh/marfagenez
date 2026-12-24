#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$userDotnet = Join-Path $env:USERPROFILE '.dotnet'
if (Test-Path -LiteralPath (Join-Path $userDotnet 'dotnet.exe')) { $env:PATH = "$userDotnet;$env:PATH" }

$checks = @(
    @{ Script = 'verify-harness-acp.ps1'; Message = 'Native ACP v1 process transport and mock-agent tests passed.' },
    @{ Script = 'verify-native-goose-acp.ps1'; Message = 'Pinned real Goose ACP v1 initialize handshake passed inside zero-capability AppContainer.' },
    @{ Script = 'verify-windows-isolation-probe.ps1'; Message = 'Windows AppContainer suspended-launch probe passed.' },
    @{ Script = 'verify-harness-broker.ps1'; Message = 'Task-scoped broker authorization and journal tests passed.' },
    @{ Script = 'verify-harness-mcp-gateway.ps1'; Message = 'MCP gateway transport tests and self-contained publish passed.' }
)
foreach ($check in $checks) {
    $script = Join-Path $RepoRoot ('scripts/' + $check.Script)
    if (-not (Test-Path -LiteralPath $script)) { throw "Hardened check script not found: $script" }
    & $script -RepoRoot $RepoRoot
    if (-not $?) { throw $check.Message }
    Write-Host "[PASS] $($check.Message)"
}
Write-Host '[PASS] Optional hardened profile checks passed.'
