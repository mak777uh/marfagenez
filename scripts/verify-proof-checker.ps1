#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$Exe = '',
    [string]$ExportDir = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = $null

if ([string]::IsNullOrWhiteSpace($Exe)) {
    $Exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
}
if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Workbench executable not found: $Exe" }
$lakePath = Join-Path $HOME '.elan/bin/lake.exe'
if (-not (Test-Path -LiteralPath $lakePath -PathType Leaf)) { throw "Pinned Lean lake executable not found at $lakePath; install the pinned Lean 4.35.0 toolchain before running the real checker gate." }

$project = Join-Path $RepoRoot 'pilots/def11-organization'
. (Join-Path $RepoRoot 'scripts/canonical-file-hash.ps1')
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-proof-checker-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -Force | Out-Null
$db = Join-Path $root 'checker.db'
try {
    $sourceSha = Get-CanonicalTextSha256 -Path (Join-Path $project 'Organization.lean')
    $manifestSha = (Get-FileHash -LiteralPath (Join-Path $project 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()

    function Invoke-Mzf {
        param([string[]]$Arguments, [switch]$AllowFailure)
        $effective = @($Arguments)
        if ($effective.Count -ge 2 -and $effective[0] -eq 'math' -and -not ($effective -contains '--cabinet')) {
            if ($effective[1] -in @('concept', 'assertion', 'definition', 'proof', 'edge') -or
                ($effective[1] -eq 'formalization' -and $effective.Count -ge 3 -and $effective[2] -eq 'add')) {
                $effective += @('--cabinet', 'cab-math')
            }
        }
        $output = & $Exe @effective --db $db 2>&1
        $code = $LASTEXITCODE
        if (-not $AllowFailure -and $code -ne 0) { throw "mzf $($Arguments -join ' ') failed ($code): $($output -join "`n")" }
        return [pscustomobject]@{ Code = $code; Output = ($output -join "`n") }
    }

    Invoke-Mzf @('init') | Out-Null
    Invoke-Mzf @('cabinet', 'create', 'Main', '--role', 'main', '--id', 'cab-main', '--system') | Out-Null
    Invoke-Mzf @('cabinet', 'create', 'Mathematician', '--role', 'mathematician', '--id', 'cab-math', '--system') | Out-Null
    Invoke-Mzf @('math', 'assertion', 'add', 'a-def11', '--kind', 'theorem', '--statement', 'Organization theorem (DEF-11 core pilot)', '--context', '{"scope":"def11 core pilot"}') | Out-Null
    Invoke-Mzf @('math', 'proof', 'add', 'p-def11', '--target', 'a-def11', '--kind', 'lean', '--status', 'unknown',
        '--toolchain', '4.35.0', '--source-sha', $sourceSha, '--command', 'lake build',
        '--axioms', 'propext,Quot.sound', '--core-only', '--manifest-sha', $manifestSha,
        '--non-vacuity', '{"witness":"def11"}') | Out-Null

    $unverified = Invoke-Mzf @('math', 'accept', 'assertion', 'a-def11', '--rationale', 'must fail without artifact', '--cabinet', 'cab-main') -AllowFailure
    if ($unverified.Code -eq 0) { throw 'acceptance before verification unexpectedly succeeded' }

    $verify = Invoke-Mzf @('math', 'proof', 'verify', 'p-def11', '--project', $project, '--source', 'Organization.lean',
        '--module', 'Organization', '--declaration', 'Medium.COT.organization_iff_organizationB')
    if ($verify.Output -notmatch '"exit_code"\s*:\s*0' -or $verify.Output -notmatch '"recheck_exit_code"\s*:\s*0') {
        throw "real Lean checker did not report success: $($verify.Output)"
    }
    $artifactMatch = [regex]::Match($verify.Output, '"artifact_sha256"\s*:\s*"([0-9a-f]{64})"')
    if (-not $artifactMatch.Success) { throw "real Lean checker did not report an artifact_sha256: $($verify.Output)" }
    $artifactSha = $artifactMatch.Groups[1].Value
    Invoke-Mzf @('math', 'formalization', 'add', 'f-def11', '--assertion', 'a-def11',
        '--formal-statement', 'Organization theorem (DEF-11 core pilot)', '--module', 'Organization',
        '--declaration', 'Medium.COT.organization_iff_organizationB', '--mapping-kind', 'proves') | Out-Null
    Invoke-Mzf @('math', 'formalization', 'review', 'f-def11', '--status', 'approved',
        '--rationale', 'checked formalization binding for def11', '--cabinet', 'cab-main') | Out-Null
    $accept = Invoke-Mzf @('math', 'accept', 'assertion', 'a-def11', '--rationale', 'kernel verified def11', '--cabinet', 'cab-main')
    if ($accept.Output -notmatch '"verification_sha256"') {
        # The accept output is intentionally compact; the show query is the authoritative check.
        $show = Invoke-Mzf @('math', 'v1', 'show', 'a-def11')
        if ($show.Output -notmatch '"verification_sha256":\s*"[0-9a-f]{64}"') { throw 'acceptance did not record a verification artifact SHA' }
    }
    $replay = Invoke-Mzf @('event', 'replay', '--check', '--cabinet', 'cab-main')
    if ($replay.Output -notmatch '"ok":\s*true') { throw "event replay failed: $($replay.Output)" }
    Write-Host "[PASS] Real Lean proof checker: $($verify.Output)"

    $zeroProject = Join-Path $RepoRoot 'pilots/zero-axiom-lean'
    $zeroSourceSha = Get-CanonicalTextSha256 -Path (Join-Path $zeroProject 'ZeroAxiom.lean')
    $zeroManifestSha = (Get-FileHash -LiteralPath (Join-Path $zeroProject 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    Invoke-Mzf @('math', 'assertion', 'add', 'a-zero', '--kind', 'theorem', '--statement', 'Constructive identity: n + 0 = n', '--context', '{"scope":"zero-axiom constructive fixture"}') | Out-Null
    Invoke-Mzf @('math', 'proof', 'add', 'p-zero', '--target', 'a-zero', '--kind', 'lean', '--status', 'unknown',
        '--toolchain', '4.35.0', '--source-sha', $zeroSourceSha, '--command', 'lake build',
        '--core-only', '--manifest-sha', $zeroManifestSha, '--non-vacuity', '{"witness":"zero-axiom-identity"}') | Out-Null
    $zeroVerify = Invoke-Mzf @('math', 'proof', 'verify', 'p-zero', '--project', $zeroProject, '--source', 'ZeroAxiom.lean',
        '--module', 'ZeroAxiom', '--declaration', 'zero_axiom_nat_add_zero')
    if ($zeroVerify.Output -notmatch '"exit_code"\s*:\s*0' -or $zeroVerify.Output -notmatch '"recheck_exit_code"\s*:\s*0' -or $zeroVerify.Output -notmatch '"axioms"\s*:\s*\[\s*\]') {
        throw "zero-axiom Lean checker did not confirm an empty axiom set: $($zeroVerify.Output)"
    }
    $zeroArtifactMatch = [regex]::Match($zeroVerify.Output, '"artifact_sha256"\s*:\s*"([0-9a-f]{64})"')
    if (-not $zeroArtifactMatch.Success) { throw "zero-axiom Lean checker did not report artifact_sha256: $($zeroVerify.Output)" }
    Invoke-Mzf @('math', 'formalization', 'add', 'f-zero', '--assertion', 'a-zero',
        '--formal-statement', 'Zero-axiom constructive identity n + 0 = n', '--module', 'ZeroAxiom',
        '--declaration', 'zero_axiom_nat_add_zero', '--mapping-kind', 'proves') | Out-Null
    Invoke-Mzf @('math', 'formalization', 'review', 'f-zero', '--status', 'approved',
        '--rationale', 'checked zero-axiom constructive binding', '--cabinet', 'cab-main') | Out-Null
    $zeroAccept = Invoke-Mzf @('math', 'accept', 'assertion', 'a-zero', '--rationale', 'zero-axiom kernel verification accepted', '--cabinet', 'cab-main')
    if ($zeroAccept.Output -notmatch '"verification_sha256"') {
        $zeroShow = Invoke-Mzf @('math', 'v1', 'show', 'a-zero')
        if ($zeroShow.Output -notmatch '"formal_axis":\s*"lean_checked"' -or $zeroShow.Output -notmatch '"assumption_axis":\s*"unconditional"') {
            throw 'zero-axiom acceptance did not produce unconditional Lean-checked axes'
        }
    }
    Write-Host "[PASS] Zero-axiom constructive Lean fixture: $($zeroVerify.Output)"
    if (-not [string]::IsNullOrWhiteSpace($ExportDir)) {
        $exportRoot = [IO.Path]::GetFullPath($ExportDir)
        New-Item -ItemType Directory -Path $exportRoot -Force | Out-Null
        Copy-Item -LiteralPath $db -Destination (Join-Path $exportRoot 'checker.db') -Force
        Copy-Item -LiteralPath (Join-Path $root 'cas') -Destination (Join-Path $exportRoot 'cas') -Recurse -Force
        Set-Content -LiteralPath (Join-Path $exportRoot 'artifact-sha.txt') -Value $artifactSha -NoNewline -Encoding ascii
        Write-Host "[PASS] Exported verification artifact bundle to $exportRoot (artifact_sha256=$artifactSha)"
    }
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
exit 0
