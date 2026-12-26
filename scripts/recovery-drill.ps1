[CmdletBinding()]
param(
    [string]$SourceDb = 'C:\MarfagenezData\workbench.db',
    [Parameter(Mandatory = $true)][string]$WorkDir,
    [string]$Exe = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Exe)) {
    $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
}
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Workbench executable not found: $Exe" }
if (-not (Test-Path -LiteralPath $SourceDb -PathType Leaf)) { throw "Source database not found: $SourceDb" }
$work = [IO.Path]::GetFullPath($WorkDir)
if (Test-Path -LiteralPath $work) { throw "Recovery drill WorkDir already exists (choose a fresh path): $work" }
New-Item -ItemType Directory -Path $work -Force | Out-Null
$backupDir = Join-Path $work 'backup'
$restoreDir = Join-Path $work 'restored'
$rebuiltDb = Join-Path $work 'rebuilt.db'
$summaryPath = Join-Path $work 'recovery-summary.json'

function Invoke-Cli {
    param([string[]]$Arguments)
    $output = & $Exe @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "mzf $($Arguments -join ' ') failed ($LASTEXITCODE): $($output -join "`n")" }
    return ($output -join "`n")
}

$backupOut = Invoke-Cli @('backup', $backupDir, '--db', $SourceDb)
$restoreOut = Invoke-Cli @('restore', $backupDir, '--to', $restoreDir, '--db', $SourceDb)
$restoredDb = Join-Path $restoreDir 'workbench.db'
if (-not (Test-Path -LiteralPath $restoredDb -PathType Leaf)) { throw "Restored database not found: $restoredDb" }
$rebuildOut = Invoke-Cli @('event', 'rebuild', '--to', $rebuiltDb, '--db', $restoredDb, '--cabinet', 'cab-main')
$mainDigest = (Invoke-Cli @('graph', 'digest', '--db', $SourceDb)) | ConvertFrom-Json
$restoredDigest = (Invoke-Cli @('graph', 'digest', '--db', $restoredDb)) | ConvertFrom-Json
$rebuiltDigest = (Invoke-Cli @('graph', 'digest', '--db', $rebuiltDb)) | ConvertFrom-Json
$rebuildJson = $rebuildOut | ConvertFrom-Json
$digestEqual = ($mainDigest.digest -eq $restoredDigest.digest) -and ($mainDigest.digest -eq $rebuiltDigest.digest)
$eventEqual = ($rebuildJson.source_digest -eq $rebuildJson.target_digest)
$ok = $digestEqual -and $eventEqual -and $rebuildJson.ok -and $rebuildJson.event_chain_ok -and $rebuildJson.integrity_ok -and -not $rebuildJson.object_link_mismatch
$summary = [ordered]@{
    ok = [bool]$ok
    source_db = [IO.Path]::GetFullPath($SourceDb)
    work_dir = $work
    backup_dir = $backupDir
    restored_db = $restoredDb
    rebuilt_db = $rebuiltDb
    source_digest = $mainDigest.digest
    restored_digest = $restoredDigest.digest
    rebuilt_digest = $rebuiltDigest.digest
    event_rebuild = $rebuildJson
    source_graph_v1_counts = $mainDigest.counts
    backup_output = $backupOut
    restore_output = $restoreOut
    checked_at_utc = (Get-Date).ToUniversalTime().ToString('o')
}
$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $summaryPath -Encoding UTF8
if (-not $ok) { throw "Recovery drill failed parity checks; see $summaryPath" }
Write-Output "[PASS] Recovery drill parity: digest=$($mainDigest.digest) rebuild_events=$($rebuildJson.events)"
Write-Output ($summary | ConvertTo-Json -Depth 12)
exit 0
