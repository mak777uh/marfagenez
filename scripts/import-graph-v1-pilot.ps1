param(
    [string]$Db = '',
    [string]$Exe = (Join-Path $PSScriptRoot '..\src\Marfagenez.Workbench\bin\Release\net10.0\win-x64\Marfagenez.Workbench.exe'),
    [switch]$AllowMainDb
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($Db)) { throw 'Pass -Db explicitly. The main Workbench DB is intentionally protected from pilot/test imports.' }
$defaultRoot = if (-not [string]::IsNullOrWhiteSpace($env:MARFAGENEZ_HOME)) { $env:MARFAGENEZ_HOME } elseif (-not [string]::IsNullOrWhiteSpace($env:MZF_HOME)) { $env:MZF_HOME } else { 'C:\MarfagenezData' }
$defaultDb = [IO.Path]::GetFullPath((Join-Path $defaultRoot 'workbench.db'))
if (-not $AllowMainDb -and [string]::Equals([IO.Path]::GetFullPath($Db), $defaultDb, [StringComparison]::OrdinalIgnoreCase)) { throw 'Refusing bulk pilot import into the main Workbench DB without explicit owner approval (-AllowMainDb).' }
$env:MZF_ACTOR = $null
$repo = Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'canonical-file-hash.ps1')
$sources = @{
    'Organization.lean' = '1ee4b31f56d87148ba4fc5032ff7d8c6e49b180c4cb2d42e910d1dae88302b3f'
    'ChannelExponents.lean' = '1a21488758377be9e0d2ffde1c782d837e5f883faebcba14d8b6a29bc228baed'
    'BirthDeath.lean' = 'b47f0db3aa91222e3afea26acd87966da107144be1fdc814d3c174339f4e8784'
}
foreach ($item in $sources.GetEnumerator()) {
    $path = switch ($item.Key) {
        'Organization.lean' { Join-Path $repo 'pilots\def11-organization\Organization.lean' }
        default { Join-Path $repo "pilots\f018-f013-lean\$($item.Key)" }
    }
    $actual = Get-CanonicalTextSha256 -Path $path
    if ($actual -ne $item.Value) { throw "source hash mismatch for $($item.Key): $actual" }
}
$manifestSha = (Get-FileHash -LiteralPath (Join-Path $repo 'pilots\f018-f013-lean\lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()

function Invoke-Mzf {
    param([string[]]$Arguments)
    $effective = @($Arguments)
    if ($effective.Count -gt 0 -and $effective[0] -eq 'math') { $effective += @('--cabinet', 'cab-math') }
    elseif ($effective.Count -gt 0 -and $effective[0] -eq 'sci') { $effective += @('--cabinet', 'cab-lit') }
    $output = & $Exe @effective --db $Db 2>&1
    if ($LASTEXITCODE -ne 0) { throw "mzf $($Arguments -join ' ') failed: $output" }
    return ($output -join "`n")
}

Invoke-Mzf @('init') | Out-Null
Invoke-Mzf @('cabinet', 'create', 'Main', '--role', 'main', '--id', 'cab-main', '--system') | Out-Null
Invoke-Mzf @('cabinet', 'create', 'Mathematician', '--role', 'mathematician', '--id', 'cab-math', '--system') | Out-Null
Invoke-Mzf @('cabinet', 'create', 'Literature', '--role', 'literature', '--id', 'cab-lit', '--system') | Out-Null
Invoke-Mzf @('math', 'concept', 'add', 'pilot-def11', '--label', 'Organization (COT)', '--summary', 'Selected DEF-11 core pilot') | Out-Null
Invoke-Mzf @('math', 'assertion', 'add', 'pilot-def11-definition', '--kind', 'definition', '--statement', 'A set is an organization when it is closed and self-maintaining.', '--concept', 'pilot-def11', '--context', '{"scope":"finite reaction networks","source":"DEF-11","source_sha256":"d48b149d"}') | Out-Null
Invoke-Mzf @('math', 'assertion', 'add', 'pilot-f018', '--kind', 'theorem', '--statement', 'Two linear channels have response exponent 1; the m=2 value of 1/(m+1) is 1/3.', '--context', '{"scope":"two linear channels","source":"F-018 + corrected C-007","extensions":{"legacy_epistemic":"not_inherited"}}') | Out-Null
Invoke-Mzf @('math', 'proof', 'add', 'pilot-f018-proof', '--target', 'pilot-f018', '--kind', 'lean', '--status', 'unknown', '--toolchain', '4.35.0', '--mathlib-rev', '56a005855ea17e0b0958f73ec801ae140b0a1679', '--manifest-sha', $manifestSha, '--source-sha', '1a21488758377be9e0d2ffde1c782d837e5f883faebcba14d8b6a29bc228baed', '--command', 'lake build', '--axioms', 'propext,Classical.choice,Quot.sound', '--non-vacuity', '{"witness":"pilot-fixture"}', '--checker-kind', 'leanchecker') | Out-Null
Invoke-Mzf @('math', 'assertion', 'add', 'pilot-f013', '--kind', 'proposition', '--statement', 'Birth-death geometric stationary/median lemmas under rho<1, +-1 steps and a reflecting lower wall.', '--context', '{"scope":"rho<1, steps +/-1, reflecting lower wall","source":"F-013","extensions":{"legacy_assumptions":"explicit; no legacy status inherited"}}') | Out-Null
Invoke-Mzf @('math', 'proof', 'add', 'pilot-f013-proof', '--target', 'pilot-f013', '--kind', 'lean', '--status', 'unknown', '--toolchain', '4.35.0', '--mathlib-rev', '56a005855ea17e0b0958f73ec801ae140b0a1679', '--manifest-sha', $manifestSha, '--source-sha', 'b47f0db3aa91222e3afea26acd87966da107144be1fdc814d3c174339f4e8784', '--command', 'lake build', '--axioms', 'propext,Classical.choice,Quot.sound', '--non-vacuity', '{"witness":"pilot-fixture"}', '--checker-kind', 'leanchecker') | Out-Null
Invoke-Mzf @('sci', 'work', 'add', 'pilot-l042', '--title', 'Chemical Organisation Theory', '--type', 'paper', '--year', '2007', '--locator', 'doi:10.1007/s11538-006-9130-8') | Out-Null
Invoke-Mzf @('sci', 'version', 'add', 'pilot-l042-v1', '--work', 'pilot-l042', '--doi', '10.1007/s11538-006-9130-8', '--license', 'metadata-only; PDF not stored') | Out-Null
Invoke-Mzf @('sci', 'snapshot', 'add', 'pilot-l042-snapshot', '--provider', 'crossref', '--retrieved-at', '2026-12-25T00:00:00Z', '--http-status', '200', '--payload', '{"scope":"metadata only; no full text stored"}') | Out-Null
Write-Output "imported selected Graph V1 pilot fixtures (DEF-11, F-018, F-013, L-042 metadata); no legacy statuses and no full-text PDF"
