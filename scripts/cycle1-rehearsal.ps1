[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$WorkDir,
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [Parameter(Mandatory = $true)][string]$EvidenceDir,
    [Parameter(Mandatory = $true)][string]$ReportPath,
    [string]$MainDb = 'C:\MarfagenezData\workbench.db',
    [ValidateSet('rehearsal', 'staging', 'launch')][string]$Mode = 'rehearsal',
    [string]$SourceDecisionId = '',
    [string]$LaunchApprovalDecisionId = '',
    [double]$MaxBackupAgeHours = 24,
    [string]$Exe = '',
    [switch]$Cleanup
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Exe)) { $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe' }
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Workbench executable not found: $Exe" }
$work = [IO.Path]::GetFullPath($WorkDir)
$evidence = [IO.Path]::GetFullPath($EvidenceDir)
$reportFull = [IO.Path]::GetFullPath($ReportPath)
if (Test-Path -LiteralPath $work) { throw "Rehearsal WorkDir must be fresh/absent: $work" }
if (Test-Path -LiteralPath $evidence) { throw "EvidenceDir must be fresh/absent: $evidence" }
if (-not (Test-Path -LiteralPath $BackupDir -PathType Container)) { throw "BackupDir not found: $BackupDir" }
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')

function Invoke-Mzf {
    param([string[]]$Arguments)
    $out = & $Exe @Arguments 2>&1
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "mzf $($Arguments -join ' ') failed ($code): $($out -join "`n")" }
    return ($out -join "`n")
}
function Invoke-MzfRaw {
    param([string[]]$Arguments)
    $out = & $Exe @Arguments 2>&1
    return [pscustomobject]@{ code = $LASTEXITCODE; output = ($out -join "`n") }
}
function Actor {
    param([string]$Cabinet, [string[]]$Arguments)
    return Invoke-Mzf (@($Arguments) + @('--cabinet', $Cabinet, '--db', $Db))
}
function As-Json {
    param([string]$Cabinet, [string[]]$Arguments)
    return (Actor $Cabinet $Arguments) | ConvertFrom-Json
}
function Get-Sha256File([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Test-DecisionBinding([string]$DecisionId, [string]$ExpectedHashName, [string]$ExpectedHash) {
    if ([string]::IsNullOrWhiteSpace($DecisionId)) { throw "Mode $Mode requires $ExpectedHashName decision id" }
    $rows = (Invoke-Mzf @('decision', 'list', '--db', $Db)) | ConvertFrom-Json
    $match = @($rows | Where-Object { $_.id -eq $DecisionId -or $_.decision -eq $DecisionId }) | Select-Object -First 1
    if ($null -eq $match) { throw "decision not found in staging DB: $DecisionId" }
    if ([string]$match.links -notmatch [regex]::Escape("$ExpectedHashName=$ExpectedHash")) { throw "decision $DecisionId is not bound to $ExpectedHashName=$ExpectedHash" }
}
try {
    New-Item -ItemType Directory -Path $work -Force | Out-Null
    New-Item -ItemType Directory -Path $evidence -Force | Out-Null
    $backupManifest = (Get-Content -LiteralPath (Join-Path $BackupDir 'manifest.json') -Raw) | ConvertFrom-Json
    $backupDb = Join-Path $BackupDir 'workbench.db'
    $backupActualSha = Get-Sha256File $backupDb
    if ($backupActualSha -ne [string]$backupManifest.database_sha256) { throw 'backup manifest database_sha256 mismatch' }
    if ($backupManifest.created_at) {
        $ageHours = ((Get-Date).ToUniversalTime() - ([datetimeoffset]$backupManifest.created_at).UtcDateTime).TotalHours
        if ($ageHours -gt $MaxBackupAgeHours) { throw "backup is $([math]::Round($ageHours,2))h old; fresh backup required (limit $MaxBackupAgeHours h)" }
    }
    $mainBefore = $null
    if (Test-Path -LiteralPath $MainDb -PathType Leaf) {
        $mainBefore = (Invoke-Mzf @('graph', 'digest', '--db', $MainDb)) | ConvertFrom-Json
    }

    Invoke-Mzf @('restore', $BackupDir, '--to', $work, '--db', $backupDb) | Out-Null
    $Db = Join-Path $work 'workbench.db'
    if (-not (Test-Path -LiteralPath $Db -PathType Leaf)) { throw "Restored rehearsal DB missing: $Db" }
    $initialGraph = (Invoke-Mzf @('graph', 'digest', '--db', $Db)) | ConvertFrom-Json
    $initialAssertions = [int]$initialGraph.counts.math_assertion_v1
    $initialConcepts = [int]$initialGraph.counts.math_concept_v1
    $initialProofs = [int]$initialGraph.counts.math_proof_v1
    $initialStances = [int]$initialGraph.counts.sci_stance_edge_v1

    $math = 'cab-math'; $lit = 'cab-lit'; $lab = 'cab-lab'; $main = 'cab-main'
    $goalId = 'g-cycle1-rehearsal'; $mathWork = 'w-rehearsal-math'; $litWork = 'w-rehearsal-lit'; $labWork = 'w-rehearsal-lab'

    # Source is durable in EvidenceDir and must not be deleted with staging.
    $sourceDir = Join-Path $evidence 'sources'
    New-Item -ItemType Directory -Path $sourceDir -Force | Out-Null
    $sourceFile = Join-Path $sourceDir 'rehearsal-note.txt'
    $quote = 'The identity n + 0 = n holds constructively for every natural number n by definitional reduction.'
    $noteText = "Cycle-1 rehearsal note (owner-authored; CC0-1.0; disposable staging text)`n$quote`nThis note is not an external publication and is used only for the staging canary rehearsal.`n"
    [IO.File]::WriteAllText($sourceFile, $noteText, [Text.UTF8Encoding]::new($false))
    $sourceSha = Get-Sha256File $sourceFile
    $zeroProject = Join-Path $RepoRoot 'pilots/zero-axiom-lean'
    $zeroSourceSha = Get-CanonicalTextSha256 -Path (Join-Path $zeroProject 'ZeroAxiom.lean')
    $zeroManifestSha = Get-Sha256File (Join-Path $zeroProject 'lake-manifest.json')
    $headSha = ''
    try { $headSha = (& git -C $RepoRoot rev-parse HEAD 2>$null | Select-Object -First 1).Trim() } catch { $headSha = 'unknown' }
    $exeSha = Get-Sha256File $Exe
    $inputManifest = [ordered]@{
        schema_version = 20
        toolchain = '4.35.0'
        head_commit = $headSha
        exe_sha256 = $exeSha
        source_file = 'sources/rehearsal-note.txt'
        source_sha256 = $sourceSha
        zero_source_sha256 = $zeroSourceSha
        zero_manifest_sha256 = $zeroManifestSha
        object_ids = [ordered]@{ concept = 'rehearsal-natural-identity'; definition = 'rehearsal-definition'; theorem = 'rehearsal-theorem-zero'; proof = 'rehearsal-proof-zero'; formalization = 'rehearsal-formal-zero'; work = 'rehearsal-work-1'; version = 'rehearsal-version-1'; passage = 'rehearsal-passage-1'; stance = 'rehearsal-stance-1' }
    }
    $inputManifestPath = Join-Path $evidence 'input-manifest.json'
    $inputManifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $inputManifestPath -Encoding UTF8
    $hInput = Get-Sha256File $inputManifestPath
    if ($Mode -ne 'rehearsal') { Test-DecisionBinding $SourceDecisionId 'H_input' $hInput }

    # Main creates rehearsal goal/work items; actors own their operations.
    Actor $main @('goal', 'add', 'Cycle-1 rehearsal: constructive identity and source-supported theorem', '--id', $goalId, '--priority', '10') | Out-Null
    Actor $main @('work', 'add', 'Formalize and verify n + 0 = n', '--role', 'mathematician', '--goal', $goalId, '--id', $mathWork) | Out-Null
    Actor $main @('work', 'add', 'Verify a source passage and record a supporting stance', '--role', 'literature', '--goal', $goalId, '--id', $litWork) | Out-Null
    Actor $main @('work', 'add', 'Run a governed reproducible arithmetic check', '--role', 'lab', '--goal', $goalId, '--id', $labWork) | Out-Null

    # Mathematician: Concept, Definition, theorem, real Lean proof, formalization.
    Actor $math @('work', 'claim', $mathWork, '--lease-seconds', '900') | Out-Null
    Actor $math @('math', 'concept', 'add', 'rehearsal-natural-identity', '--label', 'Constructive additive identity on natural numbers', '--summary', 'Owner-authored rehearsal concept: n + 0 = n for Nat') | Out-Null
    Actor $math @('math', 'assertion', 'add', 'rehearsal-definition', '--kind', 'definition', '--concept', 'rehearsal-natural-identity', '--statement', 'Natural-number addition has 0 as a right identity.', '--context', '{"scope":"natural numbers with constructive addition","source":"owner-authored rehearsal definition"}') | Out-Null
    Actor $math @('math', 'assertion', 'add', 'rehearsal-theorem-zero', '--kind', 'theorem', '--statement', 'For every natural number n, n + 0 = n.', '--context', '{"scope":"natural numbers; constructive identity","source":"owner-authored rehearsal theorem"}') | Out-Null
    Actor $math @('math', 'proof', 'add', 'rehearsal-proof-zero', '--target', 'rehearsal-theorem-zero', '--kind', 'lean', '--status', 'unknown', '--toolchain', '4.35.0', '--source-sha', $zeroSourceSha, '--command', 'lake build', '--core-only', '--manifest-sha', $zeroManifestSha, '--non-vacuity', '{"witness":"n = 0 and arbitrary symbolic n; reduction by rfl"}') | Out-Null
    $verify = As-Json $math @('math', 'proof', 'verify', 'rehearsal-proof-zero', '--project', $zeroProject, '--source', 'ZeroAxiom.lean', '--module', 'ZeroAxiom', '--declaration', 'zero_axiom_nat_add_zero')
    if (-not $verify.ok -or @($verify.axioms).Count -ne 0 -or $verify.exit_code -ne 0 -or $verify.recheck_exit_code -ne 0) { throw 'real Lean verification did not produce a zero-axiom checked artifact' }
    Actor $math @('math', 'formalization', 'add', 'rehearsal-formal-zero', '--assertion', 'rehearsal-theorem-zero', '--formal-statement', 'For every natural number n, n + 0 = n', '--module', 'ZeroAxiom', '--declaration', 'zero_axiom_nat_add_zero', '--mapping-kind', 'proves') | Out-Null
    Actor $main @('math', 'formalization', 'review', 'rehearsal-formal-zero', '--status', 'approved', '--rationale', 'Main reviewed the constructive formalization against the owner-authored statement') | Out-Null
    Actor $main @('math', 'accept', 'assertion', 'rehearsal-theorem-zero', '--rationale', 'zero-axiom Lean proof checked and formalization approved', '--evidence-refs', 'rehearsal-proof-zero') | Out-Null
    Actor $main @('math', 'accept', 'assertion', 'rehearsal-definition', '--rationale', 'owner-authored definition bounded to natural numbers and linked to concept') | Out-Null
    Actor $math @('work', 'done', $mathWork, '--result-ref', 'proof:rehearsal-proof-zero') | Out-Null
    Actor $main @('work', 'accept', $mathWork, '--rationale', 'typed zero-axiom proof and formalization result accepted for rehearsal') | Out-Null

    # Literature: own CC0 local note; local-source path without fake provider snapshot.
    Actor $lit @('work', 'claim', $litWork, '--lease-seconds', '900') | Out-Null
    Actor $lit @('sci', 'work', 'add', 'rehearsal-work-1', '--title', 'Cycle-1 rehearsal note on constructive additive identity', '--type', 'note', '--year', '2026', '--locator', 'local:cycle1-rehearsal-note') | Out-Null
    Actor $lit @('sci', 'version', 'add', 'rehearsal-version-1', '--work', 'rehearsal-work-1', '--license', 'CC0-1.0; owner-authored staging rehearsal text', '--url', 'local:cycle1-rehearsal-note', '--source-independence', 'self_authored', '--payload', '{"scope":"staging rehearsal only"}') | Out-Null
    Actor $main @('sci', 'rights', 'add', 'rehearsal-rights-1', '--source', 'owner-authored cycle1 rehearsal note', '--content-type', 'full_text', '--licence-uri', 'https://creativecommons.org/publicdomain/zero/1.0/', '--ownership-basis', 'owner-authored original text created for this reusable staging rehearsal', '--scope', 'Cycle-1 staging rehearsal; no third-party copyrighted text', '--work-version', 'rehearsal-version-1', '--document-sha', $sourceSha, '--expires-at', '2027-12-31T00:00:00Z') | Out-Null
    Actor $lit @('sci', 'passage', 'add', 'rehearsal-passage-1', '--work', 'rehearsal-work-1', '--version', 'rehearsal-version-1', '--locator-json', '{"line_start":2,"line_end":2}', '--quote-original', $quote, '--access-level', 'full_text_examined', '--source-sha', $sourceSha) | Out-Null
    $record = (Actor $lit @('sci', 'passage', 'verify', 'rehearsal-passage-1', '--source-file', $sourceFile, '--rights-record', 'rehearsal-rights-1', '--record')) | ConvertFrom-Json
    if (-not $record.recorded -or -not $record.source_verified -or $record.status -ne 'recorded_semantic_verified') { throw 'source verification did not record a semantic verification' }
    $verificationId = $record.verification_id
    Actor $main @('sci', 'passage', 'review', 'rehearsal-passage-1', '--status', 'verified', '--rationale', 'exact line locator and local source verified against CC0 owner-authored note', '--verification', $verificationId) | Out-Null
    Actor $lit @('sci', 'stance', 'add', 'rehearsal-stance-1', '--passage', 'rehearsal-passage-1', '--target-kind', 'assertion', '--target-id', 'rehearsal-theorem-zero', '--rel', 'supports', '--decision-delta', '{"kind":"prediction","explanation":"The note explicitly states the natural-number additive identity that is formalized by the theorem."}', '--rationale', 'owner-authored source supports the theorem statement; no independent support claim') | Out-Null
    Actor $main @('sci', 'stance', 'review', 'rehearsal-stance-1', '--status', 'verified', '--rationale', 'direct support relation reviewed against verified passage and current theorem revision') | Out-Null
    Actor $lit @('work', 'done', $litWork, '--result-ref', 'passage:rehearsal-passage-1') | Out-Null
    Actor $main @('work', 'accept', $litWork, '--rationale', 'typed passage result accepted for rehearsal') | Out-Null

    # Laboratory: governed deterministic command; lab is optional for formal/literature canary but exercised in this rehearsal.
    Actor $lab @('work', 'claim', $labWork, '--lease-seconds', '900') | Out-Null
    $inputFile = Join-Path $work 'lab-input.txt'
    [IO.File]::WriteAllText($inputFile, "identity: n + 0 = n`ncheck: 2 + 2 = 4`n", [Text.UTF8Encoding]::new($false))
    $inputSha = Get-Sha256File $inputFile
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
    if ($runStdout -notmatch 'MZF_REHEARSAL=n\+0=n' -or $runStdout -notmatch 'MZF_SEED=7') { throw "experiment stdout did not contain governed rehearsal output: $runStdout" }
    Actor $lab @('work', 'done', $labWork, '--result-ref', ('run:' + $runId)) | Out-Null
    Actor $main @('work', 'accept', $labWork, '--rationale', 'typed governed run result accepted for rehearsal') | Out-Null

    # Exact semantic state readback.
    $axes = (Actor $main @('math', 'v1', 'show', 'rehearsal-theorem-zero')) | ConvertFrom-Json
    if ($axes.assertion_axes.admission_status -ne 'admitted' -or $axes.assertion_axes.formal_axis -ne 'lean_checked' -or $axes.assertion_axes.assumption_axis -ne 'unconditional' -or $axes.assertion_axes.formalization_axis -ne 'approved' -or $axes.assertion_axes.literature_axis -ne 'unknown' -or $axes.assertion_axes.empirical_axis -ne 'not_tested' -or $axes.assertion_axes.truth_claimed -ne $false) { throw 'rehearsal axes did not show the expected independent states (self-authored source must remain UNKNOWN, not supported)' }
    if (@($axes.assertion_axes.stale_flags).Count -ne 0) { throw 'fresh rehearsal unexpectedly has stale flags' }
    $health = (Actor $main @('health')) | ConvertFrom-Json
    if ([int]$health.v1_scientific_status.assertions_total -ne ($initialAssertions + 2) -or [int]$health.v1_scientific_status.assertions_accepted_current -ne ($initialAssertions + 2) -or [int]$health.v1_scientific_status.assertions_candidate_or_unadmitted -ne 0 -or [int]$health.v1_scientific_status.proofs_checked_current -ne ($initialProofs + 1) -or [int]$health.v1_scientific_status.stances_verified_current -ne ($initialStances + 1) -or [int]$health.v1_scientific_status.objects_requiring_review_total -ne 0) { throw 'V1 health counts did not match exact expected deltas' }
    $eventCheck = (Actor $main @('event', 'replay', '--check')) | ConvertFrom-Json
    if (-not $eventCheck.ok) { throw 'event replay check failed after rehearsal' }

    # Negative matrix on disposable DB (no unauthorized rows/events from denied role/system attempts).
    $negative = [ordered]@{}
    $missingSource = Join-Path $work 'missing-source.txt'
    $missingResult = Invoke-MzfRaw @('sci', 'passage', 'verify', 'rehearsal-passage-1', '--source-file', $missingSource, '--rights-record', 'rehearsal-rights-1', '--db', $Db, '--cabinet', $lit)
    if ($missingResult.code -eq 0) { throw 'negative missing-source verification unexpectedly succeeded' }
    $negative['missing_source_fails'] = $true
    $wrongRole = Invoke-MzfRaw @('math', 'concept', 'add', 'negative-wrong-role', '--label', 'Denied', '--db', $Db, '--cabinet', $lit)
    $systemDenied = Invoke-MzfRaw @('math', 'concept', 'add', 'negative-system', '--label', 'Denied', '--system', '--db', $Db)
    if ($wrongRole.code -eq 0 -or $systemDenied.code -eq 0) { throw 'negative actor/system denial unexpectedly succeeded' }
    $negative['wrong_role_and_system_fail'] = $true
    $selfReview = Invoke-MzfRaw @('math', 'formalization', 'review', 'rehearsal-formal-zero', '--status', 'approved', '--rationale', 'negative self-review attempt', '--cabinet', $math, '--db', $Db)
    if ($selfReview.code -eq 0) { throw 'negative self-review unexpectedly succeeded' }
    $negative['self_review_fails'] = $true
    if ((Actor $main @('math', 'v1', 'list')) -match 'negative-(wrong-role|system)') { throw 'denied mutation created a scientific row' }
    $negative['denied_actor_created_no_rows'] = $true
    $revoke = Invoke-MzfRaw @('sci', 'rights', 'revoke', 'rehearsal-rights-1', '--rationale', 'rehearsal negative stale branch', '--cabinet', $main, '--db', $Db)
    if ($revoke.code -ne 0) { throw 'rights revoke for negative branch failed' }
    $staleAxes = (Actor $main @('math', 'v1', 'show', 'rehearsal-theorem-zero')) | ConvertFrom-Json
    if ($staleAxes.assertion_axes.literature_axis -ne 'stale' -or @($staleAxes.assertion_axes.stale_flags) -notcontains 'literature_or_rights_stale') { throw 'revoked rights did not stale the literature axis' }
    $negative['revoked_rights_stale'] = $true

    # Preserve evidence before optional cleanup; copy CAS blobs + DB + digests/logs.
    $casSource = Join-Path $work 'cas'
    $casDest = Join-Path $evidence 'cas'
    if (Test-Path -LiteralPath $casSource) { Copy-Item -LiteralPath $casSource -Destination $casDest -Recurse -Force }
    Copy-Item -LiteralPath $Db -Destination (Join-Path $evidence 'rehearsal.db') -Force
    $axJson = Actor $main @('math', 'v1', 'show', 'rehearsal-theorem-zero')
    $axJson | Set-Content -LiteralPath (Join-Path $evidence 'theorem-axes.json') -Encoding UTF8
    $healthJson = Actor $main @('health')
    $healthJson | Set-Content -LiteralPath (Join-Path $evidence 'health.json') -Encoding UTF8
    $graphJson = Invoke-Mzf @('graph', 'digest', '--db', $Db)
    $graphJson | Set-Content -LiteralPath (Join-Path $evidence 'staging-graph-digest.json') -Encoding UTF8
    $stagingGraphDigest = ($graphJson | ConvertFrom-Json).digest
    $eventValidate = Invoke-Mzf @('event', 'validate', '--db', $Db)
    $eventValidate | Set-Content -LiteralPath (Join-Path $evidence 'event-validate.json') -Encoding UTF8

    # Failed recovery/replay negative: remove a copied staging CAS artifact in a disposable copy and prove missing artifact does not silently heal.
    $corruptRoot = Join-Path $work 'corrupt-replay'
    $corruptCas = Join-Path $corruptRoot 'cas'
    Copy-Item -LiteralPath $casSource -Destination $corruptCas -Recurse -Force
    $corruptDb = Join-Path $corruptRoot 'workbench.db'
    Copy-Item -LiteralPath $Db -Destination $corruptDb -Force
    Remove-Item -LiteralPath (Join-Path $corruptCas $verify.artifact_sha256) -Force
    $corruptReplay = Invoke-MzfRaw @('math', 'proof', 'replay-artifact', $verify.artifact_sha256, '--project', $zeroProject, '--db', $corruptDb)
    if ($corruptReplay.code -eq 0) { throw 'negative corrupted artifact replay unexpectedly succeeded' }
    $negative['corrupted_artifact_replay_fails'] = $true

    # Post-rehearsal recovery drill with non-empty V1 rows.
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
    if (-not $rebuildJson.ok -or -not $rebuildJson.event_chain_ok -or -not $rebuildJson.integrity_ok -or $rebuildJson.object_link_mismatch -or $sourceRecoveryDigest.digest -ne $restoredDigest.digest -or $sourceRecoveryDigest.digest -ne $rebuiltDigest.digest -or $rebuildJson.source_digest -ne $rebuildJson.target_digest) { throw 'post-rehearsal recovery drill failed digest parity with non-empty V1 rows' }

    $files = Get-ChildItem -LiteralPath $evidence -Recurse -File | Where-Object { $_.Name -ne 'evidence-manifest.json' } | Sort-Object FullName
    $fileHashes = @{}
    foreach ($file in $files) { $rel = $file.FullName.Substring($evidence.Length + 1).Replace('\', '/'); $fileHashes[$rel] = Get-Sha256File $file.FullName }
    $evidenceManifest = [ordered]@{ input_hash = $hInput; input_manifest = 'input-manifest.json'; files = $fileHashes; schema_version = 20; toolchain = '4.35.0'; head_commit = $headSha; exe_sha256 = $exeSha; created_at_utc = (Get-Date).ToUniversalTime().ToString('o') }
    $evidenceManifestPath = Join-Path $evidence 'evidence-manifest.json'
    $evidenceManifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $evidenceManifestPath -Encoding UTF8
    $hEvidence = Get-Sha256File $evidenceManifestPath
    if ($Mode -eq 'launch') {
        Test-DecisionBinding $SourceDecisionId 'H_input' $hInput
        Test-DecisionBinding $LaunchApprovalDecisionId 'H_evidence' $hEvidence
    }
    if ($Mode -eq 'staging') { if ([string]::IsNullOrWhiteSpace($SourceDecisionId)) { throw 'staging mode requires SourceDecisionId bound to H_input' } }

    $mainAfter = $null
    if ($null -ne $mainBefore) { $mainAfter = (Invoke-Mzf @('graph', 'digest', '--db', $MainDb)) | ConvertFrom-Json }
    if ($null -ne $mainBefore -and $mainBefore.digest -ne $mainAfter.digest) { throw 'main DB V1 scientific digest changed during staging rehearsal' }

    $summary = [ordered]@{
        ok = $true
        mode = $Mode
        rehearsal = 'cycle1-staging'
        h_input = $hInput
        h_evidence = $hEvidence
        main_source_decision = $SourceDecisionId
        main_launch_decision = $LaunchApprovalDecisionId
        staging_db = $Db
        evidence_dir = $evidence
        main_db = $MainDb
        main_digest_before = if ($null -ne $mainBefore) { $mainBefore.digest } else { $null }
        main_digest_after = if ($null -ne $mainAfter) { $mainAfter.digest } else { $null }
        main_v1_scientific_digest_unchanged = ($null -eq $mainBefore -or $mainBefore.digest -eq $mainAfter.digest)
        initial_counts = $initialGraph.counts
        cleaned_up = $false
        head_commit = $headSha
        exe_sha256 = $exeSha
        schema_version = 20
        toolchain = '4.35.0'
        backup_dir = $BackupDir
        backup_database_sha256 = $backupActualSha
        backup_created_at = $backupManifest.created_at
        goal_id = $goalId
        math_work = $mathWork; lit_work = $litWork; lab_work = $labWork
        proof_id = 'rehearsal-proof-zero'
        artifact_sha256 = $verify.artifact_sha256
        source_sha256 = $verify.source_sha256
        zero_manifest_sha256 = $zeroManifestSha
        axioms = @($verify.axioms)
        formalization_id = 'rehearsal-formal-zero'
        verification_id = $verificationId
        work_id = 'rehearsal-work-1'; version_id = 'rehearsal-version-1'; passage_id = 'rehearsal-passage-1'; stance_id = 'rehearsal-stance-1'
        source_file = $sourceFile; source_sha256_recorded = $sourceSha; source_independence = 'self_authored'
        stance = 'supports'
        roots = @('math:rehearsal-theorem-zero', 'math:rehearsal-definition', 'sci:rehearsal-work-1', ('run:' + $runId))
        axes = $axes.assertion_axes
        stale_axes_after_revoke = $staleAxes.assertion_axes
        v1_health = $health.v1_scientific_status
        negative_checks = $negative
        lab_plan_id = $planId; lab_run_id = $runId; lab_stdout_sha256 = $run.stdout_sha256; lab_stdout = $runStdout.Trim()
        graph_digest = $stagingGraphDigest
        recovery_drill = [ordered]@{
            ok = $true; events = $rebuildJson.events
            source_digest = $sourceRecoveryDigest.digest; restored_digest = $restoredDigest.digest; rebuilt_digest = $rebuiltDigest.digest
            event_rebuild_source_digest = $rebuildJson.source_digest; event_rebuild_target_digest = $rebuildJson.target_digest
            object_link_mismatch = $rebuildJson.object_link_mismatch; integrity_ok = $rebuildJson.integrity_ok; foreign_key_problems = $rebuildJson.foreign_key_problems
            v1_counts = $sourceRecoveryDigest.counts
        }
        checked_at_utc = (Get-Date).ToUniversalTime().ToString('o')
        cleanup_note = 'Staging restore of main backup; main DB is not modified. EvidenceDir is retained; cleanup removes only disposable WorkDir. Supported cleanup is discarding staging/restoring backup; no SQL DELETE.'
    }
    if ($Cleanup) {
        if (-not $work.StartsWith('C:\MarfagenezData\cycle1-rehearsal-', [StringComparison]::OrdinalIgnoreCase)) { throw "Cleanup is restricted to C:\MarfagenezData\cycle1-rehearsal-* staging directories; refusing: $work" }
        Remove-Item -LiteralPath $work -Recurse -Force
        $summary.cleaned_up = -not (Test-Path -LiteralPath $work)
        if (-not $summary.cleaned_up) { throw 'Cleanup did not remove the staging workspace' }
    }
    $summary | ConvertTo-Json -Depth 14 | Set-Content -LiteralPath $reportFull -Encoding UTF8
    Write-Output "[PASS] Cycle-1 rehearsal ($Mode): proof=$($verify.artifact_sha256) passage=$verificationId run=$runId H_input=$hInput H_evidence=$hEvidence cleaned_up=$($summary.cleaned_up)"
    exit 0
}
finally {
    # Keep WorkDir and EvidenceDir for diagnosis; cleanup only removes work when -Cleanup succeeds.
}
