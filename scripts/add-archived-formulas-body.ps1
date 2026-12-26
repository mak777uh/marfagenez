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
if ([string]::IsNullOrWhiteSpace($ReportPath)) { $ReportPath = Join-Path $RepoRoot 'reports/2026-12-26-archived-formulas-body.json' }
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')
$Db = [IO.Path]::GetFullPath($DatabasePath)
if (-not (Test-Path -LiteralPath $Db -PathType Leaf)) { throw "DB not found: $Db" }
$project = Join-Path $RepoRoot 'pilots/f018-f013-lean'
$manifestSha = (Get-FileHash -LiteralPath (Join-Path $project 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
$channelSha = Get-CanonicalTextSha256 -Path (Join-Path $project 'ChannelExponents.lean')
$birthDeathSha = Get-CanonicalTextSha256 -Path (Join-Path $project 'BirthDeath.lean')
function Invoke-Mzf { param([string[]]$Arguments) $out = & $Exe @Arguments 2>&1; $c = $LASTEXITCODE; if ($c -ne 0) { throw "mzf $($Arguments -join ' ') failed ($c): $($out -join "`n")" }; return ($out -join "`n") }
function Actor { param([string]$Cabinet, [string[]]$Arguments) return Invoke-Mzf (@($Arguments) + @('--cabinet', $Cabinet, '--db', $Db)) }
function AsJson { param([string]$Cabinet, [string[]]$Arguments) return (Actor $Cabinet $Arguments) | ConvertFrom-Json }
$main = 'cab-main'; $math = 'cab-math'
$goalId = 'g-sci-body-assembly'; $workId = 'w-body-formulas-1'
$items = @(
    [ordered]@{
        id='f018_linear_channel_ratio'; proof='p-f018-linear-ratio'; formalization='f-f018-linear-ratio';
        source='ChannelExponents.lean'; sourceSha=$channelSha; moduleName='ChannelExponents'; decl='Medium.twoLinearChannels_ratio';
        statement='∀ (a b ε x x8 : ℝ), 0 < ε → 0 < a + b → (a + b) * x = ε → (a + b) * x8 = 8 * ε → x8 = 8 * x';
        legacy='F-018'; witness='two linear removal channels: response at 8*epsilon is exactly 8 times response at epsilon, so exponent is 1, not 1/(2+1)'
    },
    [ordered]@{
        id='f013_birth_death_median'; proof='p-f013-geom-median'; formalization='f-f013-geom-median';
        source='BirthDeath.lean'; sourceSha=$birthDeathSha; moduleName='BirthDeath'; decl='Medium.geom_median_rho';
        statement='∀ (ρ : ℝ) (m : ℕ), 0 < ρ → ρ < 1 → (ρ ^ (m + 1) = (1 / 2 : ℝ) ↔ ρ = (1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1)))';
        legacy='F-013'; witness='birth-death chain with geometric stationary law rho = p/q: median CDF boundary rho^(m+1)=1/2 solves as rho=2^(-1/(m+1))'
    }
)
Actor $main @('goal', 'add', 'Assemble compact body of important laws from accumulated experiments, graph and human science', '--id', $goalId, '--priority', '17', '--type', 'science', '--source', 'Owner strategy 2026-12-26: mine experiments/scientific graph/human science for the most important laws; validate with short experiments; grow compact body before L2/big runs. First body entries after DEF-11 core: archived F-018/F-013 formula laws with existing real Mathlib Lean proofs; source-rights/stance remain separate.') | Out-Null
Actor $main @('work', 'add', 'Migrate two archived important formula laws into native V21 formula kind', '--role', 'mathematician', '--goal', $goalId, '--id', $workId) | Out-Null
Actor $math @('work', 'claim', $workId, '--lease-seconds', '1800') | Out-Null
$results = @()
foreach ($it in $items) {
    $formulaContext = @{ scope = 'archived Medium Lean formula law from the pre-V1 graph; mathematical content only, provenance/rights not yet promoted'; formula_lean = $it.statement; extensions = @{ legacy_formula_id = $it.legacy; archive_snapshot = '6cacb8f7d13f7c2675c3c529e033e4782a521ccb'; mapping = 'native formula law; source metadata/promotion deferred' } } | ConvertTo-Json -Compress -Depth 5
    Actor $math @('math', 'assertion', 'add', $it.id, '--kind', 'formula', '--statement', $it.statement, '--context', $formulaContext) | Out-Null
    Actor $math @('math', 'proof', 'add', $it.proof, '--target', $it.id, '--kind', 'lean', '--status', 'unknown', '--proof-link', 'proves', '--toolchain', '4.35.0', '--source-sha', $it.sourceSha, '--command', 'lake build', '--mathlib-rev', '56a005855ea17e0b0958f73ec801ae140b0a1679', '--manifest-sha', $manifestSha, '--axioms', 'propext,Classical.choice,Quot.sound', '--checker-kind', 'leanchecker', '--checker-version', '4.35.0', '--non-vacuity', (@{ witness = $it.witness } | ConvertTo-Json -Compress)) | Out-Null
    $verify = AsJson $math @('math', 'proof', 'verify', $it.proof, '--project', $project, '--source', $it.source, '--module', $it.moduleName, '--declaration', $it.decl)
    if (-not $verify.ok -or $verify.exit_code -ne 0 -or $verify.recheck_exit_code -ne 0) { throw "Mathlib verification failed for $($it.proof)" }
    Actor $math @('math', 'formalization', 'add', $it.formalization, '--assertion', $it.id, '--formal-statement', $it.statement, '--module', $it.moduleName, '--declaration', $it.decl, '--mapping-kind', 'proves') | Out-Null
    Actor $main @('math', 'formalization', 'review', $it.formalization, '--status', 'approved', '--rationale', ('Main reviewed native formula mapping to ' + $it.decl)) | Out-Null
    Actor $main @('math', 'accept', 'assertion', $it.id, '--rationale', 'Archived important formula law with real Mathlib Lean proof, formalization approved; literature/source stance not promoted', '--evidence-refs', $it.proof) | Out-Null
    $axes = (Actor $main @('math', 'v1', 'show', $it.id)) | ConvertFrom-Json
    if ($axes.assertion_axes.admission_status -ne 'admitted' -or $axes.assertion_axes.formal_axis -ne 'lean_checked' -or $axes.assertion_axes.assumption_axis -ne 'unconditional' -or $axes.assertion_axes.formalization_axis -ne 'approved' -or @($axes.assertion_axes.stale_flags).Count -ne 0) { throw "Unexpected axes for $($it.id)" }
    $results += [ordered]@{ assertion_id = $it.id; kind = 'formula'; legacy_formula_id = $it.legacy; proof_id = $it.proof; declaration = $it.decl; proof_artifact_sha256 = $verify.artifact_sha256; formalization = $it.formalization; axes = $axes.assertion_axes }
}
Actor $math @('work', 'done', $workId, '--result-ref', 'proof:p-f018-linear-ratio') | Out-Null
Actor $main @('work', 'accept', $workId, '--rationale', 'Two archived important formula laws verified as native formula kind in main graph') | Out-Null
$report = [ordered]@{ ok = $true; generated_at_utc = (Get-Date).ToUniversalTime().ToString('o'); db = $Db; goal_id = $goalId; work_id = $workId; manifest_sha256 = $manifestSha; formula_count = $results.Count; formulas = $results }
$report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
Write-Output "[PASS] Added $($results.Count) native archived formula laws; report=$ReportPath"
