[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$WorkDir,
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [Parameter(Mandatory = $true)][string]$EvidenceDir,
    [Parameter(Mandatory = $true)][string]$ReportPath,
    [string]$MainDb = 'C:\MarfagenezData\workbench.db',
    [string]$Exe = '',
    [switch]$ApplyToMain,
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
if (Test-Path -LiteralPath $work) { throw "Core canary WorkDir must be fresh/absent: $work" }
if (Test-Path -LiteralPath $evidence) { throw "EvidenceDir must be fresh/absent: $evidence" }
if (-not (Test-Path -LiteralPath $BackupDir -PathType Container)) { throw "BackupDir not found: $BackupDir" }
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')
function Invoke-Mzf { param([string[]]$Arguments) $out = & $Exe @Arguments 2>&1; $c = $LASTEXITCODE; if ($c -ne 0) { throw "mzf $($Arguments -join ' ') failed ($c): $($out -join "`n")" }; return ($out -join "`n") }
function Invoke-Raw { param([string[]]$Arguments) $out = & $Exe @Arguments 2>&1; return [pscustomobject]@{ code = $LASTEXITCODE; output = ($out -join "`n") } }
function Actor { param([string]$Cabinet, [string[]]$Arguments) return Invoke-Mzf (@($Arguments) + @('--cabinet', $Cabinet, '--db', $Db)) }
function AsJson { param([string]$Cabinet, [string[]]$Arguments) return (Actor $Cabinet $Arguments) | ConvertFrom-Json }
function ShaFile([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
try {
    New-Item -ItemType Directory -Path $work, $evidence -Force | Out-Null
    $bm = (Get-Content -LiteralPath (Join-Path $BackupDir 'manifest.json') -Raw) | ConvertFrom-Json
    $backupDb = Join-Path $BackupDir 'workbench.db'
    if ((ShaFile $backupDb) -ne [string]$bm.database_sha256) { throw 'backup manifest SHA mismatch' }
    $sourceRepo = Join-Path $RepoRoot 'sources/L-042-arxiv-0501016-abstract.txt'
    if (-not (Test-Path -LiteralPath $sourceRepo -PathType Leaf)) { throw "L-042 abstract source missing: $sourceRepo" }
    $srcDir = Join-Path $evidence 'sources'
    New-Item -ItemType Directory -Path $srcDir -Force | Out-Null
    $sourceFile = Join-Path $srcDir 'L-042-arxiv-0501016-abstract.txt'
    Copy-Item -LiteralPath $sourceRepo -Destination $sourceFile -Force
    $sourceSha = Get-CanonicalTextSha256 -Path $sourceFile
    $def11Project = Join-Path $RepoRoot 'pilots/def11-organization'
    $def11SourceSha = Get-CanonicalTextSha256 -Path (Join-Path $def11Project 'Organization.lean')
    $def11ManifestSha = ShaFile (Join-Path $def11Project 'lake-manifest.json')
    $head = (& git -C $RepoRoot rev-parse HEAD 2>$null | Select-Object -First 1).Trim()
    $exeSha = ShaFile $Exe
    $quote = 'The theory consists of two parts. The first part introduces the concept of a chemical organization as a closed and mass-maintaining set of components.'
    $ids = [ordered]@{ concept = 'organization_cot'; definition = 'def11_organization'; theorem = 'def11_organization_theorem'; proof = 'def11_proof'; formalization = 'def11_formalization'; work = 'work-L-042'; version = 'L-042-arxiv-2005-v1'; passage = 'L-042-abstract-passage'; stance = 'L-042-stance-def11' }
    $inputManifest = [ordered]@{ schema_version = 20; toolchain = '4.35.0'; head_commit = $head; exe_sha256 = $exeSha; core_object = 'DEF-11 closed and self-maintaining organization predicate'; source = 'L-042 arXiv q-bio/0501016v1 metadata/abstract; abstract-level quote only; no full text/PDF stored'; source_file = 'sources/L-042-arxiv-0501016-abstract.txt'; source_sha256 = $sourceSha; source_independence = 'independent-abstract-metadata'; source_locator = 'line 9'; quote = $quote; def11_source_sha256 = $def11SourceSha; def11_manifest_sha256 = $def11ManifestSha; ids = $ids }
    $inputPath = Join-Path $evidence 'input-manifest.json'
    $inputManifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $inputPath -Encoding UTF8
    $hInput = ShaFile $inputPath
    $mainBefore = if (Test-Path -LiteralPath $MainDb) { (Invoke-Mzf @('graph', 'digest', '--db', $MainDb)) | ConvertFrom-Json } else { $null }
    if ($ApplyToMain) {
        if (-not (Test-Path -LiteralPath $MainDb -PathType Leaf)) { throw "main DB not found: $MainDb" }
        $Db = [IO.Path]::GetFullPath($MainDb)
        $initial = (Invoke-Mzf @('graph', 'digest', '--db', $Db)) | ConvertFrom-Json
        if ([int]$initial.counts.math_assertion_v1 -ne 0) { throw 'main base already has scientific assertions; narrow Cycle-1 main canary requires empty V1 base' }
    } else {
        Invoke-Mzf @('restore', $BackupDir, '--to', $work, '--db', $backupDb) | Out-Null
        $Db = Join-Path $work 'workbench.db'
        $initial = (Invoke-Mzf @('graph', 'digest', '--db', $Db)) | ConvertFrom-Json
        if ([int]$initial.counts.math_assertion_v1 -ne 0) { throw 'staging base has pre-existing scientific assertions; choose clean main backup' }
    }
    $main = 'cab-main'; $math = 'cab-math'; $lit = 'cab-lit'
    $decisionOut = (Actor $main @('decision', 'add', 'Main source/core selection: DEF-11 organization predicate anchored in L-042 arXiv abstract', '--context', 'Main autonomous canary decision bound to H_input', '--rationale', 'L1 heart is minimal self-maintaining organization; L-042 is primary COT source; only public abstract/metadata short quote stored, no full text', '--links', ("H_input=$hInput,g-sci-canary-cycle-1,decision:main-source-selection"))) | ConvertFrom-Json
    $sourceDecisionId = $decisionOut.id
    $goalId = 'g-cycle1-core-staging'; $mathWork = 'w-core-math'; $litWork = 'w-core-lit'
    Actor $main @('goal', 'add', 'Cycle-1 core staging: DEF-11 organization predicate and L-042 primary metadata', '--id', $goalId, '--priority', '10') | Out-Null
    Actor $main @('work', 'add', 'Formalize and verify DEF-11 organization predicate', '--role', 'mathematician', '--goal', $goalId, '--id', $mathWork) | Out-Null
    Actor $main @('work', 'add', 'Verify L-042 abstract provenance and stance', '--role', 'literature', '--goal', $goalId, '--id', $litWork) | Out-Null
    Actor $math @('work', 'claim', $mathWork, '--lease-seconds', '900') | Out-Null
    Actor $math @('math', 'concept', 'add', $ids.concept, '--label', 'Chemical organization (CO7: closed and self-maintaining)', '--summary', 'L1 heart: minimal organization predicate from Chemical Organization Theory') | Out-Null
    Actor $math @('math', 'assertion', 'add', $ids.definition, '--kind', 'definition', '--concept', $ids.concept, '--statement', 'A set of molecules is a chemical organization when it is closed and self-maintaining.', '--context', '{"scope":"finite reaction networks; Chemical Organization Theory","source":"DEF-11 / L-042 COT"}') | Out-Null
    Actor $math @('math', 'assertion', 'add', $ids.theorem, '--kind', 'theorem', '--statement', 'In the DEF-11 finite catalytic reaction network, a molecule set is an organization (closed and self-maintaining) if and only if its organizationB predicate holds.', '--context', '{"scope":"DEF-11 finite catalytic reaction network; closure and self-maintenance predicate","source":"L-042 definitions; DEF-11 formalization"}') | Out-Null
    Actor $math @('math', 'proof', 'add', $ids.proof, '--target', $ids.theorem, '--kind', 'lean', '--status', 'unknown', '--toolchain', '4.35.0', '--source-sha', $def11SourceSha, '--command', 'lake build', '--axioms', 'propext,Quot.sound', '--core-only', '--manifest-sha', $def11ManifestSha, '--non-vacuity', '{"witness":"DEF-11 RAF finite network positive and catalyst/food negative controls in pilots/def11-organization"}') | Out-Null
    $verify = AsJson $math @('math', 'proof', 'verify', $ids.proof, '--project', $def11Project, '--source', 'Organization.lean', '--module', 'Organization', '--declaration', 'Medium.COT.organization_iff_organizationB')
    if (-not $verify.ok -or $verify.exit_code -ne 0 -or $verify.recheck_exit_code -ne 0 -or (@($verify.axioms) -notcontains 'propext')) { throw 'DEF-11 real Lean verification failed' }
    Actor $math @('math', 'formalization', 'add', $ids.formalization, '--assertion', $ids.theorem, '--formal-statement', 'Medium.COT.organization_iff_organizationB: organization predicate equals organizationB on the DEF-11 finite network', '--module', 'Organization', '--declaration', 'Medium.COT.organization_iff_organizationB', '--mapping-kind', 'proves') | Out-Null
    Actor $main @('math', 'formalization', 'review', $ids.formalization, '--status', 'approved', '--rationale', 'Main reviewed DEF-11 informal-to-Lean mapping; L-042 abstract provides COT concept provenance only, not proof of equivalence') | Out-Null
    Actor $main @('math', 'accept', 'assertion', $ids.theorem, '--rationale', 'DEF-11 real Lean proof checked; formalization approved; source scope recorded', '--evidence-refs', $ids.proof) | Out-Null
    Actor $main @('math', 'accept', 'assertion', $ids.definition, '--rationale', 'COT organization definition linked to concept and L-042 provenance; source not claimed as Lean proof') | Out-Null
    Actor $math @('work', 'done', $mathWork, '--result-ref', ('proof:' + $ids.proof)) | Out-Null
    Actor $main @('work', 'accept', $mathWork, '--rationale', 'DEF-11 proof and mapping accepted in staging') | Out-Null
    Actor $lit @('work', 'claim', $litWork, '--lease-seconds', '900') | Out-Null
    Actor $lit @('sci', 'work', 'add', $ids.work, '--title', 'Chemical organization theory: towards a theory of constructive dynamical systems', '--type', 'paper', '--year', '2005', '--locator', 'arXiv:q-bio/0501016v1; journal DOI:10.1007/s11538-006-9130-8') | Out-Null
    Actor $lit @('sci', 'version', 'add', $ids.version, '--work', $ids.work, '--arxiv', 'q-bio/0501016v1', '--doi', '10.1007/s11538-006-9130-8', '--license', 'arXiv assumed-1991-2003 terms; metadata/abstract only; no PDF/full text stored', '--url', 'https://arxiv.org/abs/q-bio/0501016', '--source-independence', 'independent', '--payload', '{"source_type":"public_arxiv_abstract_metadata","full_text_stored":false}') | Out-Null
    Actor $main @('sci', 'rights', 'add', 'rights-L-042-abstract', '--source', 'arXiv:q-bio/0501016v1 public abstract/metadata page (Dittrich & Speroni di Fenizio)', '--content-type', 'abstract', '--licence-uri', 'https://arxiv.org/licenses/assumed-1991-2003/', '--ownership-basis', 'public arXiv metadata/abstract page; short abstract quote only; no full PDF/full text stored', '--scope', 'Cycle-1 core definition provenance; abstract-level quotation only', '--work-version', $ids.version, '--document-sha', $sourceSha, '--expires-at', '2027-03-01T00:00:00Z') | Out-Null
    Actor $lit @('sci', 'passage', 'add', $ids.passage, '--work', $ids.work, '--version', $ids.version, '--locator-json', '{"line":9}', '--quote-original', $quote, '--access-level', 'abstract_read', '--source-sha', $sourceSha) | Out-Null
    $record = (Actor $lit @('sci', 'passage', 'verify', $ids.passage, '--source-file', $sourceFile, '--rights-record', 'rights-L-042-abstract', '--record')) | ConvertFrom-Json
    if (-not $record.recorded -or -not $record.source_verified -or $record.status -ne 'recorded_semantic_verified') { throw 'L-042 abstract source verification did not record semantic verification' }
    $verificationId = $record.verification_id
    Actor $main @('sci', 'passage', 'review', $ids.passage, '--status', 'verified', '--rationale', 'exact abstract line/quote verified against local captured arXiv metadata; no full text stored', '--verification', $verificationId) | Out-Null
    Actor $lit @('sci', 'stance', 'add', $ids.stance, '--passage', $ids.passage, '--target-kind', 'assertion', '--target-id', $ids.theorem, '--rel', 'mentions', '--rationale', 'L-042 abstract describes chemical organization as closed/mass-maintaining component set; it is source provenance for the concept, not a mathematical proof of the Lean equivalence theorem') | Out-Null
    Actor $main @('sci', 'stance', 'review', $ids.stance, '--status', 'verified', '--rationale', 'verified abstract passage; relation limited to mentions/context, no independent theorem support claimed') | Out-Null
    Actor $lit @('work', 'done', $litWork, '--result-ref', ('passage:' + $ids.passage)) | Out-Null
    Actor $main @('work', 'accept', $litWork, '--rationale', 'L-042 abstract provenance accepted; literature axis remains honest') | Out-Null
    $axes = (Actor $main @('math', 'v1', 'show', $ids.theorem)) | ConvertFrom-Json
    if ($axes.assertion_axes.admission_status -ne 'admitted' -or $axes.assertion_axes.formal_axis -ne 'lean_checked' -or $axes.assertion_axes.assumption_axis -ne 'unconditional' -or $axes.assertion_axes.formalization_axis -ne 'approved' -or $axes.assertion_axes.literature_axis -ne 'unknown' -or $axes.assertion_axes.empirical_axis -ne 'not_tested' -or @($axes.assertion_axes.stale_flags).Count -ne 0) { throw 'core DEF-11 axes did not match expected honest state' }
    $health = (Actor $main @('health')) | ConvertFrom-Json
    if ([int]$health.v1_scientific_status.assertions_total -ne 2 -or [int]$health.v1_scientific_status.assertions_accepted_current -ne 2 -or [int]$health.v1_scientific_status.proofs_checked_current -ne 1 -or [int]$health.v1_scientific_status.stances_verified_current -ne 1 -or [int]$health.v1_scientific_status.objects_requiring_review_total -ne 0) { throw 'core staging V1 health counts mismatch' }
    $eventCheck = (Actor $main @('event', 'replay', '--check')) | ConvertFrom-Json
    if (-not $eventCheck.ok) { throw 'event replay check failed' }
    $neg = [ordered]@{}
    $missing = Invoke-Raw @('sci', 'passage', 'verify', $ids.passage, '--source-file', (Join-Path $work 'missing-abstract.txt'), '--rights-record', 'rights-L-042-abstract', '--db', $Db, '--cabinet', $lit)
    if ($missing.code -eq 0) { throw 'missing abstract negative unexpectedly passed' }; $neg['missing_source_fails'] = $true
    $wrong = Invoke-Raw @('math', 'concept', 'add', 'negative-core-wrong-role', '--label', 'Denied', '--db', $Db, '--cabinet', $lit)
    $sys = Invoke-Raw @('math', 'concept', 'add', 'negative-core-system', '--label', 'Denied', '--system', '--db', $Db)
    if ($wrong.code -eq 0 -or $sys.code -eq 0) { throw 'wrong role/system unexpectedly succeeded' }; $neg['wrong_role_system_fail'] = $true
    $selfReview = Invoke-Raw @('math', 'formalization', 'review', $ids.formalization, '--status', 'approved', '--rationale', 'self review negative', '--cabinet', $math, '--db', $Db)
    if ($selfReview.code -eq 0) { throw 'self review negative unexpectedly succeeded' }; $neg['self_review_fails'] = $true
    $casSrc = if ($ApplyToMain) { Join-Path (Split-Path -Parent $Db) 'cas' } else { Join-Path $work 'cas' }
    if ($ApplyToMain) {
        $staleAxes = $axes
        $neg['rights_revoke_skipped_in_main'] = $true
    } else {
        Invoke-Mzf @('sci', 'rights', 'revoke', 'rights-L-042-abstract', '--rationale', 'core canary negative rights branch', '--cabinet', $main, '--db', $Db) | Out-Null
        $staleAxes = (Actor $main @('math', 'v1', 'show', $ids.theorem)) | ConvertFrom-Json
        if ($staleAxes.assertion_axes.literature_axis -ne 'stale' -or @($staleAxes.assertion_axes.stale_flags) -notcontains 'literature_or_rights_stale') { throw 'rights revoke did not stale literature axis' }
        $neg['rights_revoke_stale'] = $true
    }
    Copy-Item -LiteralPath $casSrc -Destination (Join-Path $evidence 'cas') -Recurse -Force
    $dbCopyName = if ($ApplyToMain) { 'main-canary.db' } else { 'staging.db' }
    Copy-Item -LiteralPath $Db -Destination (Join-Path $evidence $dbCopyName) -Force
    (Actor $main @('math', 'v1', 'show', $ids.theorem)) | Set-Content -LiteralPath (Join-Path $evidence 'theorem-axes.json') -Encoding UTF8
    (Actor $main @('health')) | Set-Content -LiteralPath (Join-Path $evidence 'health.json') -Encoding UTF8
    (Invoke-Mzf @('graph', 'digest', '--db', $Db)) | Set-Content -LiteralPath (Join-Path $evidence 'staging-digest.json') -Encoding UTF8
    $corruptRoot = Join-Path $work 'corrupt-replay'; Copy-Item -LiteralPath $casSrc -Destination (Join-Path $corruptRoot 'cas') -Recurse -Force; $corruptDb = Join-Path $corruptRoot 'workbench.db'; Copy-Item -LiteralPath $Db -Destination $corruptDb -Force; Remove-Item -LiteralPath (Join-Path $corruptRoot ('cas\' + $verify.artifact_sha256)) -Force
    $cr = Invoke-Raw @('math', 'proof', 'replay-artifact', $verify.artifact_sha256, '--project', $def11Project, '--db', $corruptDb)
    if ($cr.code -eq 0) { throw 'corrupted DEF-11 artifact replay unexpectedly succeeded' }; $neg['corrupted_artifact_replay_fails'] = $true
    $backupDir = Join-Path $work 'rebuild-backup'; $restoreDir = Join-Path $work 'rebuild-restored'; $rebuilt = Join-Path $work 'rebuild.db'
    Invoke-Mzf @('backup', $backupDir, '--db', $Db) | Out-Null
    Invoke-Mzf @('restore', $backupDir, '--to', $restoreDir, '--db', $Db) | Out-Null
    $restoredDb = Join-Path $restoreDir 'workbench.db'
    $rebuildOut = Invoke-Mzf @('event', 'rebuild', '--to', $rebuilt, '--db', $restoredDb, '--cabinet', $main) | ConvertFrom-Json
    $dSrc = (Actor $main @('graph', 'digest')) | ConvertFrom-Json
    $dRest = (Invoke-Mzf @('graph', 'digest', '--db', $restoredDb)) | ConvertFrom-Json
    $dReb = (Invoke-Mzf @('graph', 'digest', '--db', $rebuilt)) | ConvertFrom-Json
    if (-not $rebuildOut.ok -or -not $rebuildOut.integrity_ok -or $rebuildOut.object_link_mismatch -or $dSrc.digest -ne $dRest.digest -or $dSrc.digest -ne $dReb.digest -or $rebuildOut.source_digest -ne $rebuildOut.target_digest) { throw 'core staging recovery digest parity failed' }
    $files = Get-ChildItem -LiteralPath $evidence -Recurse -File | Where-Object { $_.Name -ne 'evidence-manifest.json' }
    $hashes = @{}; foreach ($f in $files) { $rel = $f.FullName.Substring($evidence.Length + 1).Replace('\', '/'); $hashes[$rel] = ShaFile $f.FullName }
    $evManifest = [ordered]@{ schema_version = 20; h_input = $hInput; toolchain = '4.35.0'; head_commit = $head; exe_sha256 = $exeSha; files = $hashes; created_at_utc = (Get-Date).ToUniversalTime().ToString('o') }
    $evPath = Join-Path $evidence 'evidence-manifest.json'; $evManifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $evPath -Encoding UTF8; $hEvidence = ShaFile $evPath
    $launchDecisionId = ''
    if ($ApplyToMain) {
        $launchOut = (Actor $main @('decision', 'add', 'Main launch approval: narrow Cycle-1 DEF-11/L-042 core canary', '--context', 'Main autonomous launch decision bound to frozen H_input/H_evidence; periodic external audits remain non-blocking feedback', '--rationale', 'Official staging and recovery passed; production-core evidence retained; literature honest unknown; explicit Main authority; backup and quarantine plan in place', '--links', ("H_input=$hInput,H_evidence=$hEvidence,g-sci-canary-cycle-1,decision:main-launch-approval,evidence:reports/evidence/cycle1-core-main-launch-20261226"))) | ConvertFrom-Json
        $launchDecisionId = $launchOut.id
        $decisions = (Invoke-Mzf @('decision', 'list', '--db', $Db)) | ConvertFrom-Json
        $launchRow = @($decisions | Where-Object { $_.id -eq $launchDecisionId }) | Select-Object -First 1
        if ($null -eq $launchRow -or [string]$launchRow.links -notmatch [regex]::Escape("H_evidence=$hEvidence") -or [string]$launchRow.links -notmatch [regex]::Escape("H_input=$hInput")) { throw 'main launch approval decision is not bound to H_input/H_evidence' }
    }
    $mainAfter = if ($null -ne $mainBefore) { (Invoke-Mzf @('graph', 'digest', '--db', $MainDb)) | ConvertFrom-Json } else { $null }
    if (-not $ApplyToMain -and $null -ne $mainBefore -and $mainBefore.digest -ne $mainAfter.digest) { throw 'main V1 scientific digest changed during core staging' }
    $summary = [ordered]@{ ok = $true; mode = $(if ($ApplyToMain) { 'official-core-main-launch' } else { 'official-core-staging' }); h_input = $hInput; h_evidence = $hEvidence; source_decision_id = $sourceDecisionId; launch_approval_decision_id = $launchDecisionId; source_selection = 'DEF-11 organization predicate + L-042 arXiv abstract metadata'; evidence_dir = $evidence; main_digest_before = if ($null -ne $mainBefore) { $mainBefore.digest } else { $null }; main_digest_after = if ($null -ne $mainAfter) { $mainAfter.digest } else { $null }; main_v1_scientific_digest_unchanged = ($null -eq $mainBefore -or $mainBefore.digest -eq $mainAfter.digest); main_apply = [bool]$ApplyToMain; cleaned_up = $false; head_commit = $head; exe_sha256 = $exeSha; schema_version = 20; toolchain = '4.35.0'; backup_dir = $BackupDir; backup_created_at = $bm.created_at; ids = $ids; proof_artifact_sha256 = $verify.artifact_sha256; def11_source_sha256 = $def11SourceSha; def11_manifest_sha256 = $def11ManifestSha; axioms = @($verify.axioms); passage_verification_id = $verificationId; source_file = $sourceFile; source_sha256 = $sourceSha; source_quote = $quote; source_locator = 'line 9'; source_independence = 'independent (public arXiv abstract metadata)'; axes_before_revoke = $axes.assertion_axes; axes_after_revoke = $staleAxes.assertion_axes; recovery_drill = [ordered]@{ ok = $true; events = $rebuildOut.events; source_digest = $dSrc.digest; restored_digest = $dRest.digest; rebuilt_digest = $dReb.digest; event_rebuild_source_digest = $rebuildOut.source_digest; event_rebuild_target_digest = $rebuildOut.target_digest; integrity_ok = $rebuildOut.integrity_ok; object_link_mismatch = $rebuildOut.object_link_mismatch }; negative_checks = $neg; checked_at_utc = (Get-Date).ToUniversalTime().ToString('o') }
    if ($Cleanup) { if (-not $work.StartsWith('C:\MarfagenezData\cycle1-rehearsal-', [StringComparison]::OrdinalIgnoreCase)) { throw "Cleanup restricted to C:\MarfagenezData\cycle1-rehearsal-* staging dirs: $work" }; Remove-Item -LiteralPath $work -Recurse -Force; $summary.cleaned_up = -not (Test-Path -LiteralPath $work); if (-not $summary.cleaned_up) { throw 'cleanup failed' } }
    $summary | ConvertTo-Json -Depth 14 | Set-Content -LiteralPath $reportFull -Encoding UTF8
    Write-Output "[PASS] Core-1 canary ($($summary.mode)): H_input=$hInput H_evidence=$hEvidence launchDecision=$launchDecisionId proof=$($verify.artifact_sha256) verification=$verificationId cleaned_up=$($summary.cleaned_up)"
    exit 0
}
finally { }
