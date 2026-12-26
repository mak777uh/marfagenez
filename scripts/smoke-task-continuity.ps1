[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$project = Join-Path $RepoRoot 'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj'
$build = & dotnet build $project -c Release --nologo 2>&1
if ($LASTEXITCODE -ne 0) { throw "Workbench build failed: $($build -join [Environment]::NewLine)" }
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
$root = Join-Path ([IO.Path]::GetTempPath()) ('marfagenez-task-continuity-' + [guid]::NewGuid().ToString('N'))
$oldActor = $env:MZF_ACTOR
$env:MZF_ACTOR = 'system'
function Invoke-Cli {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    $out = & $exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "CLI failed: $($Arguments -join ' ')`n$($out -join [Environment]::NewLine)" }
    return ($out -join [Environment]::NewLine)
}
try {
    New-Item -ItemType Directory -Path $root | Out-Null
    $db = Join-Path $root 'continuity.db'
    $null = Invoke-Cli init --db $db
    $null = Invoke-Cli cabinet create Main --role main --id cab-main --db $db
    $null = Invoke-Cli cabinet create Math --role mathematician --id cab-math --db $db
    $null = Invoke-Cli goal add 'Continuity smoke' --id g-cont --priority 10 --db $db
    $null = Invoke-Cli work add 'Recover after worker loss' --role mathematician --goal g-cont --id w-cont --db $db
    $claimed = Invoke-Cli work claim w-cont --cabinet cab-math --lease-seconds 1 --db $db
    if ($claimed -notmatch '"attempt_no": 1') { throw 'initial claim did not start attempt 1' }
    $null = Invoke-Cli checkpoint add --cabinet cab-math --work-item w-cont --summary 'Step one artifact prepared' --cursor 'step-1' --db $db
    $bundle = Invoke-Cli context-bundle --cabinet cab-math --token-budget 100000 --db $db
    if ($bundle -notmatch 'Step one artifact prepared') { throw 'fresh process did not see checkpoint in ContextBundle' }
    Write-Host 'PASS: task state and checkpoint visible to a fresh CLI process'
    Start-Sleep -Seconds 2
    $stale = Invoke-Cli work stale --db $db
    if ($stale -notmatch 'w-cont') { throw 'expired lease not reported as stale' }
    $requeued = Invoke-Cli work requeue-stale --db $db
    if ($requeued -notmatch '"requeued": 1') { throw 'stale lease was not requeued' }
    $reclaimed = Invoke-Cli work claim w-cont --cabinet cab-math --lease-seconds 60 --db $db
    if ($reclaimed -notmatch '"attempt_no": 2') { throw 'recovery claim did not start attempt 2' }
    $null = Invoke-Cli checkpoint add --cabinet cab-math --work-item w-cont --summary 'Step two resumed from checkpoint' --cursor 'step-2' --db $db
    $artifactFile = Join-Path $root 'continuity-artifact.txt'
    Set-Content -LiteralPath $artifactFile -Value 'continuity artifact from attempt two' -Encoding UTF8
    $artifact = Invoke-Cli artifact put $artifactFile --kind continuity --db $db
    $artifactId = [regex]::Match($artifact, '"sha256"\s*:\s*"([0-9a-f]{64})"').Groups[1].Value
    if ($artifactId.Length -ne 64) { throw 'artifact put did not return a SHA-256' }
    $resultRef = 'artifact:' + $artifactId
    $null = Invoke-Cli work done w-cont --cabinet cab-math --result-ref $resultRef --db $db
    $null = Invoke-Cli work accept w-cont --db $db
    $shown = Invoke-Cli work show w-cont --db $db
    if ($shown -notmatch [regex]::Escape($resultRef) -or $shown -notmatch 'accepted_at') { throw 'accepted result not durable' }
    Write-Host 'PASS: lease expiry -> stale -> requeue -> second attempt -> submitted/accepted artifact'
    Write-Host 'SCOPE: Workbench task state across separate processes; Broker/native DeepSeek Harness/ACP end-to-end is covered by broker/gateway suites, not by this smoke.'
}
finally {
    if ($null -eq $oldActor) { Remove-Item Env:MZF_ACTOR -ErrorAction SilentlyContinue } else { $env:MZF_ACTOR = $oldActor }
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue }
}
