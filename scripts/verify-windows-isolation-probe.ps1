#requires -Version 7.0
[CmdletBinding()]
param([string]$RepoRoot = (Split-Path -Parent $PSScriptRoot))
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'Windows-only probe.' }
$project = Join-Path $RepoRoot 'src/Marfagenez.WindowsIsolation.Probe/Marfagenez.WindowsIsolation.Probe.csproj'
$output = & dotnet run --project $project --configuration Release --no-launch-profile 2>&1
if ($LASTEXITCODE -ne 0) { throw "Probe failed: $($output -join [Environment]::NewLine)" }
$json = @($output | Where-Object { "$_".TrimStart().StartsWith('{') } | Select-Object -Last 1)
if ($json.Count -ne 1) { throw "Probe did not emit one JSON report: $($output -join [Environment]::NewLine)" }
$r = $json[0] | ConvertFrom-Json -ErrorAction Stop
if ($r.SchemaVersion -ne 1 -or -not $r.TokenIsAppContainer -or -not $r.ProcessInExpectedJob -or
    -not $r.CreationSuspended -or -not $r.ResumedAfterVerification -or $r.ChildExitCode -ne 0 -or
    $r.ExpectedPackageSid -ne $r.ActualPackageSid) {
    throw "Acceptance failed: $($r | ConvertTo-Json -Depth 5)"
}
if (-not $r.WorkspaceAcl.WorkspaceReadSucceeded -or -not $r.WorkspaceAcl.WorkspaceWriteSucceeded -or
    -not $r.WorkspaceAcl.OutsideReadDenied -or -not $r.WorkspaceAcl.OutsideWriteDenied -or
    -not $r.WorkspaceAcl.OutsideWriteTargetAbsent) {
    throw "Workspace ACL acceptance failed: $($r.WorkspaceAcl | ConvertTo-Json -Depth 5)"
}
Write-Host '[PASS] AppContainer token/package SID and creation-time Job Object membership verified before resume.'
Write-Host '[PASS] AppContainer can read/write its workspace and is denied read/write access to a protected sibling.'
Write-Host "[INFO] $($r.Scope)"
