[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$WorkDir,
    [string]$BackupDir = 'C:\MarfagenezData\backups\20261226-audit009-recovery-drill',
    [Parameter(Mandatory = $true)][string]$ReportPath,
    [string]$Exe = '',
    [switch]$Cleanup
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Exe)) { $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe' }
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Workbench executable not found: $Exe" }
$work = [IO.Path]::GetFullPath($WorkDir)
if (Test-Path -LiteralPath $work) { throw "Rehearsal WorkDir must be fresh/absent: $work" }
if (-not (Test-Path -LiteralPath $BackupDir -PathType Container)) { throw "BackupDir not found: $BackupDir" }
$reportFull = [IO.Path]::GetFullPath($ReportPath)
New-Item -ItemType Directory -Path (Split-Path -Parent $reportFull) -Force | Out-Null
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')

function Invoke-Mzf {
    param([string[]]$Arguments)
    $out = & $Exe @Arguments 2>&1
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "mzf $($Arguments -join ' ') failed ($code): $($out -join "`n")" }
    return ($out -join "`n")
}
function Actor {
    param([string]$Cabinet, [string[]]$Arguments)
    return Invoke-Mzf (@($Arguments) + @('--cabinet', $Cabinet, '--db', $Db))
}
function As-Json {
    param([string]$Cabinet, [string[]]$Arguments)
    return (Actor $Cabinet $Arguments) | ConvertFrom-Json
}

try {
    New-Item -ItemType Directory -Path $work -Force | Out-Null
    Invoke-Mzf @('restore', $BackupDir, '--to', $work, '--db', (Join-Path $BackupDir 'workbench.db')) | Out-Null
    $Db = Join-Path $work 'workbench.db'
    if (-not (Test-Path -LiteralPath $Db -PathType Leaf)) { throw "Restored rehearsal DB missing: $Db" }

    $math = 'cab-math'; $lit = 'cab-lit'; $lab = 'cab-lab'; $main = 'cab-main'
    $goalId = 'g-cycle1-rehearsal'; $mathWork = 'w-rehearsal-math'; $litWork = 'w-rehearsal-lit'; $labWork = 'w-rehearsal-lab'

    # Main creates the rehearsal goal and typed work items; actors perform their own work.
    Actor $main @('goal', 'add', 'Cycle-1 rehearsal: constructive identity and source-supported theorem', '--id', $goalId, '--priority', '10') | Out-Null
    Actor $main @('work', 'add', 'Formalize and verify n + 0 = n', '--role', 'mathematician', '--goal', $goalId, '--id', $mathWork) | Out-Null
    Actor $main @('work', 'add', 'Verify a source passage and record a supporting stance', '--role', 'literature', '--goal', $goalId, '--id', $litWork) | Out-Null
    Actor $main @('work', 'add', 'Run a governed reproducible arithmetic check', '--role', 'lab', '--goal', $goalId, '--id', $labWork) | Out-Null

    # Mathematician: Concept, Definition, theorem, real Lean proof, formalization.
    Actor $math @('work', 'claim', $mathWork, '--lease-seconds', '900') | Out-Null
    Actor $math @('math', 'concept', 'add', 'rehearsal-natural-identity', '--label', 'Constructive additive identity on natural numbers', '--summary', 'Owner-authored rehearsal concept: n + 0 = n for Nat') | Out-Null
    Actor $math @('math', 'assertion', 'add', 'rehearsal-definition', '--kind', 'definition', '--concept', 'rehearsal-natural-identity', '--statement', 'Natural-number addition has 0 as a right identity.', '--context', '{"scope":"natural numbers with constructive addition","source":"owner-authored rehearsal definition"}') | Out-Null
    Actor $math @('math', 'assertion', 'add', 'rehearsal-theorem-zero', '--kind', 'theorem', '--statement', 'For every natural number n, n + 0 = n.', '--context', '{"scope":"natural numbers; constructive identity","source":"owner-authored rehearsal theorem"}') | Out-Null
    $zeroProject = Join-Path $RepoRoot 'pilots/zero-axiom-lean'
    $zeroSourceSha = Get-CanonicalTextSha256 -Path (Join-Path $zeroProject 'ZeroAxiom.lean')
    $zeroManifestSha = (Get-FileHash -LiteralPath (Join-Path $zeroProject 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    Actor $math @('math', 'proof', 'add', 'rehearsal-proof-zero', '--target', 'rehearsal-theorem-zero', '--kind', 'lean', '--status', 'unknown', '--toolchain', '4.35.0', '--source-sha', $zeroSourceSha, '--command', 'lake build', '--core-only', '--manifest-sha', $zeroManifestSha, '--non-vacuity', '{"witness":"n = 0 and arbitrary symbolic n; reduction by rfl"}') | Out-Null
    $verify = As-Json $math @('math', 'proof', 'verify', 'rehearsal-proof-zero', '--project', $zeroProject, '--source', 'ZeroAxiom.lean', '--module', 'ZeroAxiom', '--declaration', 'zero_axiom_nat_add_zero')
    if (-not $verify.ok -or @($verify.axioms).Count -ne 0 -or $verify.exit_code -ne 0 -or $verify.recheck_exit_code -ne 0) { throw 'real Lean verification did not produce a zero-axiom checked artifact' }
    Actor $math @('math', 'formalization', 'add', 'rehearsal-formal-zero', '--assertion', 'rehearsal-theorem-zero', '--formal-statement', '∀ n : Nat, n + 0 = n', '--module', 'ZeroAxiom', '--declaration', 'zero_axiom_nat_add_zero', '--mapping-kind', 'proves') | Out-Null
    Actor $main @('math', 'formalization', 'review', 'rehearsal-formal-zero', '--status', 'approved', '--rationale', 'Main reviewed the constructive formalization against the owner-authored statement') | Out-Null
    Actor $main @('math', 'accept', 'assertion', 'rehearsal-theorem-zero', '--rationale', 'zero-axiom Lean proof checked and formalization approved', '--evidence-refs', 'rehearsal-proof-zero') | Out-Null
    Actor $main @('math', 'accept', 'assertion', 'rehearsal-definition', '--rationale', 'owner-authored definition bounded to natural numbers and linked to concept') | Out-Null
    Actor $math @('work', 'done', $mathWork, '--result-ref', 'proof:rehearsal-proof-zero') | Out-Null
    Actor $main @('work', 'accept', $mathWork, '--rationale', 'typed zero-axiom proof and formalization result accepted for rehearsal') | Out-Null

    # Literature: own CC0 local note, rights, verbatim passage verify --record, review, stance, review.
    Actor $lit @('work', 'claim', $litWork, '--lease-seconds', '900') | Out-Null
    $sourceDir = Join-Path $work 'sources'
    New-Item -ItemType Directory -Path $sourceDir -Force | Out-Null
    $sourceFile = Join-Path $sourceDir 'rehearsal-note.txt'
    $quote = 'The identity n + 0 = n holds constructively for every natural number n by definitional reduction.'
    $noteText = "Cycle-1 rehearsal note (owner-authored; CC0-1.0; disposable staging text)`n$quote`nThis note is not an external publication and is used only for the staging canary rehearsal.`n"
    [IO.File]::WriteAllText($sourceFile, $noteText, [Text.UTF8Encoding]::new($false))
    $sourceSha = ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([IO.File]::ReadAllBytes($sourceFile)))).ToLowerInvariant()
    Actor $lit @('sci', 'work', 'add', 'rehearsal-work-1', '--title', 'Cycle-1 rehearsal note on constructive additive identity', '--type', 'note', '--year', '2026', '--locator', 'local:cycle1-rehearsal-note') | Out-Null
    Actor $lit @('sci', 'version', 'add', 'rehearsal-version-1', '--work', 'rehearsal-work-1', '--license', 'CC0-1.0; owner-authored staging rehearsal text', '--url', 'local:cycle1-rehearsal-note', '--payload', '{"scope":"staging rehearsal only"}') | Out-Null
    Actor $lit @('sci', 'snapshot', 'add', 'rehearsal-snapshot-1', '--provider', 'local-owner-authored', '--retrieved-at', '2026-12-26T13:45:00Z', '--http-status', '200', '--payload', '{"license":"CC0-1.0","scope":"owner-authored staging rehearsal note"}') | Out-Null
    Actor $main @('sci', 'rights', 'add', 'rehearsal-rights-1', '--source', 'owner-authored cycle1 rehearsal note', '--content-type', 'full_text', '--licence-uri', 'https://creativecommons.org/publicdomain/zero/1.0/', '--ownership-basis', 'owner-authored original text created for this reusable staging rehearsal', '--scope', 'Cycle-1 staging rehearsal; no third-party copyrighted text', '--work-version', 'rehearsal-version-1', '--document-sha', $sourceSha, '--expires-at', '2027-12-31T00:00:00Z') | Out-Null
    Actor $lit @('sci', 'passage', 'add', 'rehearsal-passage-1', '--work', 'rehearsal-work-1', '--version', 'rehearsal-version-1', '--snapshot', 'rehearsal-snapshot-1', '--locator-json', '{"line_start":2,"line_end":2}', '--quote-original', $quote, '--access-level', 'full_text_examined') | Out-Null
    $record = (Actor $lit @('sci', 'passage', 'verify', 'rehearsal-passage-1', '--source-file', $sourceFile, '--rights-record', 'rehearsal-rights-1', '--record')) | ConvertFrom-Json
    if (-not $record.recorded -or -not $record.source_verified -or $record.status -ne 'recorded_semantic_verified') { throw 'source verification did not record a semantic verification' }
    $verificationId = $record.verification_id
    Actor $main @('sci', 'passage', 'review', 'rehearsal-passage-1', '--status', 'verified', '--rationale', 'exact line locator and local source verified against CC0 owner-authored note', '--verification', $verificationId) | Out-Null
    Actor $lit @('sci', 'stance', 'add', 'rehearsal-stance-1', '--passage', 'rehearsal-passage-1', '--target-kind', 'assertion', '--target-id', 'rehearsal-theorem-zero', '--rel', 'supports', '--decision-delta', '{"kind":"prediction","explanation":"The note explicitly states the natural-number additive identity that is formalized by the theorem."}', '--rationale', 'owner-authored source supports the theorem statement; no truth claim outside scope') | Out-Null
    Actor $main @('sci', 'stance', 'review', 'rehearsal-stance-1', '--status', 'verified', '--rationale', 'direct support relation reviewed against verified passage and current theorem revision') | Out-Null
    Actor $lit @('work', 'done', $litWork, '--result-ref', 'passage:rehearsal-passage-1') | Out-Null
    Actor $main @('work', 'accept', $litWork, '--rationale', 'typed passage result accepted for rehearsal') | Out-Null

    # Laboratory: governed deterministic command with input hash, env, seeds, run result.
    Actor $lab @('work', 'claim', $labWork, '--lease-seconds', '900') | Out-Null
    $inputFile = Join-Path $work 'lab-input.txt'
    [IO.File]::WriteAllText($inputFile, "identity: n + 0 = n`ncheck: 2 + 2 = 4`n", [Text.UTF8Encoding]::new($false))
    $inputSha = ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([IO.File]::ReadAllBytes($inputFile)))).ToLowerInvariant()
    Actor $lab @('resource', 'add', 'cpu-rehearsal', '--kind', 'cpu', '--model', 'Rehearsal local CPU') | Out-Null
    Actor $lab @('experiment', 'add', 'Cycle-1 governed arithmetic identity check', '--requester', $math, '--size', 'small', '--id', 'x-rehearsal') | Out-Null
    $plan = As-Json $lab @('experiment', 'plan', 'x-rehearsal', '--resource', 'cpu-rehearsal', '--engine', 'cmd', '--rationale', 'deterministic arithmetic identity check with bounded output')
    $planId = $plan.id
    if (-not $planId) { throw 'experiment plan id missing' }
    $run = As-Json $lab @('experiment', 'run', $planId, '--command', 'cmd.exe', '--args-json', '["/c","set /a 2+2 & echo MZF_REHEARSAL=%MZF_REHEARSAL% MZF_SEED=%MZF_SEED%"]', '--env-json', '{"MZF_REHEARSAL":"n+0=n","MZF_SEED":"7"}', '--seeds-json', '{"seed":7}', '--input-hashes-json', ('{"lab-input.txt":"' + $inputSha + '"}'), '--working-dir', $work, '--max-output-bytes', '10000')
    $runId = $run.run_id
    if (-not $runId) { throw 'experiment run id missing' }
    $runStdoutPath = Join-Path $work ('cas\' + $run.stdout_sha256)
    $runStdout = Get-Content -LiteralPath $runStdoutPath -Raw
    if ($runStdout -notmatch '4' -or $runStdout -notmatch 'MZF_REHEARSAL=n\+0=n' -or $runStdout -notmatch 'MZF_SEED=7') { throw "experiment stdout did not contain governed arithmetic output: $runStdout" }
    Actor $lab @('work', 'done', $labWork, '--result-ref', ('run:' + $runId)) | Out-Null
    Actor $main @('work', 'accept', $labWork, '--rationale', 'typed governed run result accepted for rehearsal') | Out-Null

    # Semantic state readback.
    $axes = (Actor $main @('math', 'v1', 'show', 'rehearsal-theorem-zero')) | ConvertFrom-Json
    if ($axes.assertion_axes.admission_status -ne 'admitted' -or $axes.assertion_axes.formal_axis -ne 'lean_checked' -or $axes.assertion_axes.assumption_axis -ne 'unconditional' -or $axes.assertion_axes.formalization_axis -ne 'approved' -or $axes.assertion_axes.literature_axis -ne 'supported' -or $axes.assertion_axes.empirical_axis -ne 'not_tested' -or $axes.assertion_axes.truth_claimed -ne $false) { throw 'rehearsal axes did not show the expected independent states' }
    $health = (Actor $main @('health')) | ConvertFrom-Json
    if ($health.v1_scientific_status.assertions_accepted_current -lt 2 -or $health.v1_scientific_status.assertions_candidate_or_unadmitted -lt 0) { throw 'V1 health did not see accepted rehearsal assertions' }
    $eventCheck = Actor $main @('event', 'replay', '--check')
    if ($eventCheck -notmatch '"ok"\s*:\s*true') { throw 'event replay check failed after rehearsal' }
    $graphDigest = (Actor $main @('graph', 'digest')) | ConvertFrom-Json

    # Post-rehearsal recovery drill with non-empty V1 scientific rows (staging only).
    $backupDir = Join-Path $work 'rehearsal-backup'
    $restoreDir = Join-Path $work 'rehearsal-restored'
    $rebuiltDb = Join-Path $work 'rehearsal-rebuilt.db'
    Invoke-Mzf @('backup', $backupDir, '--db', $Db) | Out-Null
    Invoke-Mzf @('restore', $backupDir, '--to', $restoreDir, '--db', $Db) | Out-Null
    $restoredDb = Join-Path $restoreDir 'workbench.db'
    $rebuildOut = Invoke-Mzf @('event', 'rebuild', '--to', $rebuiltDb, '--db', $restoredDb, '--cabinet', 'cab-main')
    $rebuildJson = $rebuildOut | ConvertFrom-Json
    $sourceRecoveryDigest = (Actor $main @('graph', 'digest')) | ConvertFrom-Json
    $restoredDigest = (Invoke-Mzf @('graph', 'digest', '--db', $restoredDb)) | ConvertFrom-Json
    $rebuiltDigest = (Invoke-Mzf @('graph', 'digest', '--db', $rebuiltDb)) | ConvertFrom-Json
    if (-not $rebuildJson.ok -or -not $rebuildJson.event_chain_ok -or -not $rebuildJson.integrity_ok -or $rebuildJson.object_link_mismatch -or
        $sourceRecoveryDigest.digest -ne $restoredDigest.digest -or $sourceRecoveryDigest.digest -ne $rebuiltDigest.digest -or
        $rebuildJson.source_digest -ne $rebuildJson.target_digest) {
        throw 'post-rehearsal recovery drill failed digest parity with non-empty V1 rows'
    }

    $summary = [ordered]@{
        ok = $true
        rehearsal = 'cycle1-staging'
        staging_db = $Db
        cleaned_up = $false
        goal_id = $goalId
        math_work = $mathWork
        lit_work = $litWork
        lab_work = $labWork
        proof_id = 'rehearsal-proof-zero'
        artifact_sha256 = $verify.artifact_sha256
        source_sha256 = $verify.source_sha256
        axioms = @($verify.axioms)
        formalization_id = 'rehearsal-formal-zero'
        verification_id = $verificationId
        work_id = 'rehearsal-work-1'
        version_id = 'rehearsal-version-1'
        passage_id = 'rehearsal-passage-1'
        stance_id = 'rehearsal-stance-1'
        source_file = $sourceFile
        source_sha256_recorded = $sourceSha
        stance = 'supports'
        roots = @('math:rehearsal-theorem-zero', 'math:rehearsal-definition', 'sci:rehearsal-work-1', 'run:' + $runId)
        axes = $axes.assertion_axes
        v1_health = $health.v1_scientific_status
        lab_plan_id = $planId
        lab_run_id = $runId
        lab_stdout_sha256 = $run.stdout_sha256
        lab_stdout = $runStdout.Trim()
        graph_digest = $graphDigest.digest
        recovery_drill = [ordered]@{
            ok = $true
            events = $rebuildJson.events
            source_digest = $sourceRecoveryDigest.digest
            restored_digest = $restoredDigest.digest
            rebuilt_digest = $rebuiltDigest.digest
            event_rebuild_source_digest = $rebuildJson.source_digest
            event_rebuild_target_digest = $rebuildJson.target_digest
            object_link_mismatch = $rebuildJson.object_link_mismatch
            integrity_ok = $rebuildJson.integrity_ok
            foreign_key_problems = $rebuildJson.foreign_key_problems
            v1_counts = $sourceRecoveryDigest.counts
        }
        checked_at_utc = (Get-Date).ToUniversalTime().ToString('o')
        cleanup_note = 'Staging restore of main backup; main DB is not modified. Supported cleanup is discarding the restored staging directory/DB (or restoring main backup); there is no scientific row-delete command that preserves event-chain integrity.'
    }
    if ($Cleanup) {
        if (-not $work.StartsWith('C:\MarfagenezData\cycle1-rehearsal-', [StringComparison]::OrdinalIgnoreCase)) { throw "Cleanup is restricted to C:\\MarfagenezData\\cycle1-rehearsal-* staging directories; refusing: $work" }
        Remove-Item -LiteralPath $work -Recurse -Force
        $summary.cleaned_up = -not (Test-Path -LiteralPath $work)
        if (-not $summary.cleaned_up) { throw 'Cleanup did not remove the staging workspace' }
    }
    $summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $reportFull -Encoding UTF8
    Write-Output "[PASS] Cycle-1 staging rehearsal: proof=$($verify.artifact_sha256) passage=$verificationId run=$runId cleaned_up=$($summary.cleaned_up)"
    exit 0
}
finally {
    # If a failure occurs, keep the staging directory for diagnosis; cleanup is never applied to main DB.
}
