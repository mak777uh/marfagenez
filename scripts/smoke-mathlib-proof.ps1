[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [int]$TimeoutSeconds = 900,
    [ValidateSet('f018', 'f013', 'birthdeath', 'linear-refute', 'quadratic-refute', 'geom-median', 'p-star', 'all')]
    [string]$Target = 'all'
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = $null
$env:MZF_PROOF_TIMEOUT_SECONDS = $TimeoutSeconds.ToString()

$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Workbench executable not found: $exe" }
$project = Join-Path $RepoRoot 'pilots/f018-f013-lean'
. (Join-Path $RepoRoot 'scripts/canonical-file-hash.ps1')
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-mathlib-proof-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -Force | Out-Null
$db = Join-Path $root 'mathlib.db'
try {
    $sourceShaChannel = Get-CanonicalTextSha256 -Path (Join-Path $project 'ChannelExponents.lean')
    $sourceShaBirthDeath = Get-CanonicalTextSha256 -Path (Join-Path $project 'BirthDeath.lean')
    $manifestSha = (Get-FileHash -LiteralPath (Join-Path $project 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    function Invoke-Mzf {
        param([string[]]$Arguments)
        $effective = @($Arguments)
        if ($effective.Count -gt 0 -and $effective[0] -eq 'math') { $effective += @('--cabinet', 'cab-math') }
        $out = & $exe @effective --db $db 2>&1
        if ($LASTEXITCODE -ne 0) { throw "mzf $($Arguments -join ' ') failed: $($out -join "`n")" }
        return ($out -join "`n")
    }
    $targets = @(
        @{ Id = 'f018'; Assertion = 'a-f018'; Proof = 'p-f018'; Statement = 'F-018 two linear channels ratio'; Source = 'ChannelExponents.lean'; SourceSha = $sourceShaChannel; Module = 'ChannelExponents'; Declaration = 'Medium.twoLinearChannels_ratio'; Witness = 'F-018' },
        @{ Id = 'f013'; Assertion = 'a-f013'; Proof = 'p-f013'; Statement = 'F-013 quadratic channels ratio'; Source = 'ChannelExponents.lean'; SourceSha = $sourceShaChannel; Module = 'ChannelExponents'; Declaration = 'Medium.twoQuadraticChannels_ratio'; Witness = 'F-013' },
        @{ Id = 'birthdeath'; Assertion = 'a-bd'; Proof = 'p-bd'; Statement = 'BirthDeath geometric distribution sums to one'; Source = 'BirthDeath.lean'; SourceSha = $sourceShaBirthDeath; Module = 'BirthDeath'; Declaration = 'Medium.geom_dist_sums_to_one'; Witness = 'BirthDeath' },
        @{ Id = 'linear-refute'; Assertion = 'a-f018-refute'; Proof = 'p-f018-refute'; Statement = 'F-018 linear channels refute count law'; Source = 'ChannelExponents.lean'; SourceSha = $sourceShaChannel; Module = 'ChannelExponents'; Declaration = 'Medium.twoLinearChannels_refute_count_law'; Witness = 'F-018-refute' },
        @{ Id = 'quadratic-refute'; Assertion = 'a-f013-refute'; Proof = 'p-f013-refute'; Statement = 'F-013 quadratic channels refute count law'; Source = 'ChannelExponents.lean'; SourceSha = $sourceShaChannel; Module = 'ChannelExponents'; Declaration = 'Medium.twoQuadraticChannels_refute_count_law'; Witness = 'F-013-refute' },
        @{ Id = 'geom-median'; Assertion = 'a-bd-median'; Proof = 'p-bd-median'; Statement = 'BirthDeath geometric median rho'; Source = 'BirthDeath.lean'; SourceSha = $sourceShaBirthDeath; Module = 'BirthDeath'; Declaration = 'Medium.geom_median_rho'; Witness = 'BirthDeath-median' },
        @{ Id = 'p-star'; Assertion = 'a-bd-pstar'; Proof = 'p-bd-pstar'; Statement = 'BirthDeath p star equals rho div'; Source = 'BirthDeath.lean'; SourceSha = $sourceShaBirthDeath; Module = 'BirthDeath'; Declaration = 'Medium.p_star_eq_rho_div'; Witness = 'BirthDeath-pstar' }
    )
    $null = Invoke-Mzf @('init')
    $null = Invoke-Mzf @('cabinet', 'create', 'Main', '--role', 'main', '--id', 'cab-main', '--system')
    $null = Invoke-Mzf @('cabinet', 'create', 'Mathematician', '--role', 'mathematician', '--id', 'cab-math', '--system')
    foreach ($item in $targets) {
        if ($Target -ne 'all' -and $Target -ne $item.Id) { continue }
        $null = Invoke-Mzf @('math', 'assertion', 'add', $item.Assertion, '--kind', 'theorem', '--statement', $item.Statement, '--context', '{"scope":"mathlib pilot theorem"}')
        $null = Invoke-Mzf @('math', 'proof', 'add', $item.Proof, '--target', $item.Assertion, '--kind', 'lean', '--status', 'unknown',
            '--toolchain', '4.35.0', '--source-sha', $item.SourceSha, '--command', 'lake build',
            '--axioms', 'propext,Classical.choice,Quot.sound',
            '--mathlib-rev', '56a005855ea17e0b0958f73ec801ae140b0a1679', '--manifest-sha', $manifestSha,
            '--non-vacuity', ('{"witness":"' + $item.Witness + '"}'), '--checker-kind', 'leanchecker', '--checker-version', '4.35.0')
        $verify = Invoke-Mzf @('math', 'proof', 'verify', $item.Proof, '--project', $project,
            '--source', $item.Source, '--module', $item.Module, '--declaration', $item.Declaration)
        if ($verify -notmatch '"recheck_exit_code"\s*:\s*0') { throw "Mathlib checker did not report recheck success: $verify" }
        Write-Host "[PASS] Mathlib $($item.Witness) verification: $verify"
    }
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
exit 0
