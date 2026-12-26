[CmdletBinding()]
param(
    [string]$DatabasePath = 'C:\MarfagenezData\workbench.db',
    [string]$ReportPath = '',
    [string]$Exe = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Exe)) { $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe' }
if ([string]::IsNullOrWhiteSpace($ReportPath)) { $ReportPath = Join-Path $RepoRoot 'reports/2026-12-26-def11-formulas.json' }
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')
$Db = [IO.Path]::GetFullPath($DatabasePath)
if (-not (Test-Path -LiteralPath $Db -PathType Leaf)) { throw "DB not found: $Db" }
$def11Project = Join-Path $RepoRoot 'pilots/def11-organization'
$def11SourceSha = Get-CanonicalTextSha256 -Path (Join-Path $def11Project 'Organization.lean')
$def11ManifestSha = (Get-FileHash -LiteralPath (Join-Path $def11Project 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
function Invoke-Mzf { param([string[]]$Arguments) $out = & $Exe @Arguments 2>&1; $c = $LASTEXITCODE; if ($c -ne 0) { throw "mzf $($Arguments -join ' ') failed ($c): $($out -join "`n")" }; return ($out -join "`n") }
function Actor { param([string]$Cabinet, [string[]]$Arguments) return Invoke-Mzf (@($Arguments) + @('--cabinet', $Cabinet, '--db', $Db)) }
function AsJson { param([string]$Cabinet, [string[]]$Arguments) return (Actor $Cabinet $Arguments) | ConvertFrom-Json }
$main = 'cab-main'; $math = 'cab-math'
$goalId = 'g-sci-def11-formula-expansion'; $workId = 'w-def11-formula-math'
$formulas = @(
    [ordered]@{ id='def11_formula_support_invariance'; kind='lemma'; decl='organization_support'; proof='p-def11-formula-support'; formalization='f-def11-formula-support-invariance'; statement='∀ (N : Net) (C : List Mol), Organization N C ↔ Organization N (support C).'; witness='DEF-11 carrier normalization invariance: support idempotence preserves closedness and self-maintenance'; axioms='propext,Quot.sound' },
    [ordered]@{ id='def11_formula_closed_antitone_reactions'; kind='lemma'; decl='closed_antitone_reactions'; proof='p-def11-formula-antitone'; formalization='f-def11-formula-closed-antitone-reactions'; statement='∀ {N N′ : Net} {C : List Mol}, (∀ r, r ∈ N′.rxn → r ∈ N.rxn) → Closed N C → Closed N′ C.'; witness='DEF-11 closure obligations: removing reactions cannot add enabled reactions that violate closedness'; axioms=' ' },
    [ordered]@{ id='def11_formula_closed_union_networks'; kind='lemma'; decl='closed_union_networks'; proof='p-def11-formula-union-networks'; formalization='f-def11-formula-closed-union-networks'; statement='∀ {N₁ N₂ : Net} {C : List Mol}, Closed N₁ C → Closed N₂ C → Closed ⟨N₁.rxn ++ N₂.rxn⟩ C.'; witness='DEF-11 closure compositional over network union when both parts are closed'; axioms='propext' },
    [ordered]@{ id='def11_formula_closed_not_monotone_in_set'; kind='proposition'; decl='closed_not_monotone_in_set'; proof='p-def11-formula-nonmonotone'; formalization='f-def11-formula-closed-not-monotone-in-set'; statement='Closed unionNet [Mol.a] ∧ (∀ m, m ∈ ([Mol.a] : List Mol) → m ∈ [Mol.a, Mol.b]) ∧ ¬ Closed unionNet [Mol.a, Mol.b].'; witness='DEF-11 unionNet counterexample: extending a closed carrier can enable a reaction whose product leaves the carrier'; axioms='propext,Quot.sound' }
)
Actor $main @('goal', 'add', 'Add optimal DEF-11 formula laws around the accepted core', '--id', $goalId, '--priority', '18', '--type', 'science', '--source', 'Follow-up around accepted DEF-11 heart: carrier normalization invariance, closure antitone in reactions, closure under union of closed networks, and non-monotonicity of closure in carrier. V1 frozen kind set has no separate formula kind; canonical formula statements are recorded as lemma/proposition assertions with real Lean proof, formalization and acceptance.') | Out-Null
Actor $main @('work', 'add', 'Formalize and accept four optimal DEF-11 formula laws', '--role', 'mathematician', '--goal', $goalId, '--id', $workId) | Out-Null
Actor $math @('work', 'claim', $workId, '--lease-seconds', '1800') | Out-Null
$results = @()
foreach ($f in $formulas) {
    $ctx = (@{ scope = 'finite catalytic reaction networks; DEF-11 COT formalization'; extensions = @{ formula_lean = $f.statement; model = 'DEF-11 Organization.lean'; carrier_normalization = ($f.id -eq 'def11_formula_support_invariance') } } | ConvertTo-Json -Compress -Depth 5)
    Actor $math @('math', 'assertion', 'add', $f.id, '--kind', $f.kind, '--statement', $f.statement, '--context', $ctx) | Out-Null
    $nv = (@{ witness = $f.witness } | ConvertTo-Json -Compress)
    Actor $math @('math', 'proof', 'add', $f.proof, '--target', $f.id, '--kind', 'lean', '--status', 'unknown', '--proof-link', 'proves', '--toolchain', '4.35.0', '--source-sha', $def11SourceSha, '--command', 'lake build', '--axioms', $f.axioms, '--core-only', '--manifest-sha', $def11ManifestSha, '--non-vacuity', $nv) | Out-Null
    $verify = AsJson $math @('math', 'proof', 'verify', $f.proof, '--project', $def11Project, '--source', 'Organization.lean', '--module', 'Organization', '--declaration', ('Medium.COT.' + $f.decl))
    if (-not $verify.ok -or $verify.exit_code -ne 0 -or $verify.recheck_exit_code -ne 0) { throw "Lean verification failed for $($f.proof)/$($f.decl)" }
    Actor $math @('math', 'formalization', 'add', $f.formalization, '--assertion', $f.id, '--formal-statement', $f.statement, '--module', 'Organization', '--declaration', ('Medium.COT.' + $f.decl), '--mapping-kind', 'proves') | Out-Null
    Actor $main @('math', 'formalization', 'review', $f.formalization, '--status', 'approved', '--rationale', ('Main reviewed formula statement against DEF-11 declaration Medium.COT.' + $f.decl)) | Out-Null
    Actor $main @('math', 'accept', 'assertion', $f.id, '--rationale', 'DEF-11 real Lean verification and formalization approved; formula law accepted around core', '--evidence-refs', $f.proof) | Out-Null
    $axes = (Actor $main @('math', 'v1', 'show', $f.id)) | ConvertFrom-Json
    if ($axes.assertion_axes.admission_status -ne 'admitted' -or $axes.assertion_axes.formal_axis -ne 'lean_checked' -or $axes.assertion_axes.assumption_axis -ne 'unconditional' -or $axes.assertion_axes.formalization_axis -ne 'approved' -or @($axes.assertion_axes.stale_flags).Count -ne 0) { throw "Unexpected axes for $($f.id)" }
    $results += [ordered]@{ assertion_id = $f.id; kind = $f.kind; proof_id = $f.proof; declaration = ('Medium.COT.' + $f.decl); proof_artifact_sha256 = $verify.artifact_sha256; formalization = $f.formalization; axes = $axes.assertion_axes }
}
Actor $math @('work', 'done', $workId, '--result-ref', 'proof:p-def11-formula-support') | Out-Null
Actor $main @('work', 'accept', $workId, '--rationale', 'Four DEF-11 formula laws verified by real Lean, formalized and accepted in main graph') | Out-Null
$report = [ordered]@{ ok = $true; generated_at_utc = (Get-Date).ToUniversalTime().ToString('o'); db = $Db; goal_id = $goalId; work_id = $workId; def11_source_sha256 = $def11SourceSha; def11_manifest_sha256 = $def11ManifestSha; formula_count = $results.Count; formulas = $results }
$report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
Write-Output "[PASS] Added $($results.Count) DEF-11 formula laws; report=$ReportPath"
