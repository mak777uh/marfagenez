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
if ($r.SchemaVersion -ne 2 -or -not $r.TokenIsAppContainer -or -not $r.ProcessInExpectedJob -or
    -not $r.CreationSuspended -or -not $r.ResumedAfterVerification -or $r.ChildExitCode -ne 0 -or
    $r.ExpectedPackageSid -ne $r.ActualPackageSid) {
    throw "Acceptance failed: $($r | ConvertTo-Json -Depth 5)"
}
if (-not $r.BrokerIpc.HandshakeVerified -or -not $r.BrokerIpc.ClientPidMatches -or
    -not $r.BrokerIpc.ClientCreationTimeMatches -or -not $r.BrokerIpc.ClientPackageSidMatches -or
    -not $r.BrokerIpc.ClientInExpectedJob -or -not $r.BrokerIpc.RemoteClientRejectionConfigured -or
    -not $r.BrokerIpc.SameUserNonAppContainerPeerRejected) {
    throw "Broker IPC peer identity acceptance failed: $($r.BrokerIpc | ConvertTo-Json -Depth 4)"
}
Write-Host '[PASS] AppContainer named-pipe peer is bound to the OS-reported PID, creation time, package SID and exact Job Object.'
Write-Host '[PASS] Broker pipe is local-only, package-SID-only, and rejects a same-user non-AppContainer peer after OS identity inspection.'

if (-not $r.JobEmptyBeforeWorkspaceCleanup) { throw 'AppContainer Job Object remained active before workspace cleanup.' }
if (-not $r.WorkspaceAcl.LoopbackNotConnected -or $r.LoopbackParentAcceptedConnection) {
    throw "AppContainer loopback probe unexpectedly connected: $($r.WorkspaceAcl | ConvertTo-Json -Depth 4)"
}
Write-Host "[INFO] AppContainer loopback outcome: $($r.WorkspaceAcl.LoopbackOutcome); socket error: $($r.WorkspaceAcl.LoopbackSocketErrorCode). This is a bounded non-connect observation, not a general outbound-network denial proof."
if (-not $r.WorkspaceAcl.WorkspaceReadSucceeded -or -not $r.WorkspaceAcl.WorkspaceWriteSucceeded -or
    -not $r.WorkspaceAcl.OutsideReadDenied -or -not $r.WorkspaceAcl.OutsideWriteDenied -or
    -not $r.WorkspaceAcl.OutsideWriteTargetAbsent -or
    -not $r.WorkspaceAcl.ChildInAnyJob -or -not $r.WorkspaceAcl.DescendantCreated -or
    -not $r.WorkspaceAcl.DescendantInAnyJob -or
    -not $r.WorkspaceAcl.DescendantTokenIsAppContainer -or
    -not $r.WorkspaceAcl.DescendantPackageSidMatches -or
    -not $r.DescendantInExpectedJob -or
    $r.WorkspaceAcl.DescendantExitCode -ne 0) {
    throw "Workspace ACL acceptance failed: $($r.WorkspaceAcl | ConvertTo-Json -Depth 5)"
}
Write-Host '[PASS] AppContainer token/package SID and creation-time Job Object membership verified before resume.'
Write-Host '[PASS] AppContainer child can access only its workspace and is denied protected-sibling read/write.'
Write-Host '[PASS] AppContainer child creates a descendant that remains in a Job Object with the same AppContainer package SID.'
Write-Host "[INFO] $($r.Scope)"

$treeOutput = & dotnet run --project $project --configuration Release --no-launch-profile -- --job-tree 2>&1
if ($LASTEXITCODE -ne 0) { throw "Job-tree lifecycle probe failed: $($treeOutput -join [Environment]::NewLine)" }
$treeJson = @($treeOutput | Where-Object { "$_".TrimStart().StartsWith('{') } | Select-Object -Last 1)
if ($treeJson.Count -ne 1) { throw "Job-tree probe did not emit one JSON report: $($treeOutput -join [Environment]::NewLine)" }
$tree = $treeJson[0] | ConvertFrom-Json -ErrorAction Stop
$breakawayVerified = $true
foreach ($case in @($tree.ExplicitTerminate, $tree.LastJobHandleClose)) {
    if (-not $case.Passed -or -not $case.ChildObservedInJob -or -not $case.GrandchildObservedInJob -or
        -not $case.ChildExited -or -not $case.GrandchildExited) {
        throw "Job-tree lifecycle acceptance failed: $($tree | ConvertTo-Json -Depth 6)"
    }
    if ($case.Breakaway.ParentInAnyJob) {
        if ($case.Breakaway.Status -ne 'inconclusive-parent-already-in-job') {
            throw "Breakaway result was not conservatively classified: $($case.Breakaway | ConvertTo-Json -Depth 4)"
        }
        $breakawayVerified = $false
    }
    elseif (-not $case.Breakaway.Denied -or $case.Breakaway.ErrorCode -ne 5 -or $case.Breakaway.Created) {
        throw "CREATE_BREAKAWAY_FROM_JOB was not denied with ERROR_ACCESS_DENIED: $($case.Breakaway | ConvertTo-Json -Depth 4)"
    }
}
Write-Host '[PASS] TerminateJobObject terminates an observed child and grandchild in the Job Object.'
Write-Host '[PASS] Closing the last Job Object handle terminates an observed child and grandchild.'
Write-Host "[INFO] $($tree.Scope)"

if ($breakawayVerified) {
    Write-Host '[PASS] Breakaway is denied when the runner is not already constrained by an outer Job Object.'
}
else {
    Write-Warning 'Breakaway denial is inconclusive because the CI runner was already inside an outer Job Object.'
}
