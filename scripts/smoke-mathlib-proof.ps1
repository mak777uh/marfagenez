[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot),
    [int]$TimeoutSeconds = 900
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = 'system'
$env:MZF_PROOF_TIMEOUT_SECONDS = $TimeoutSeconds.ToString()

$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Workbench executable not found: $exe" }
$project = Join-Path $RepoRoot 'pilots/f018-f013-lean'
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-mathlib-proof-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -Force | Out-Null
$db = Join-Path $root 'mathlib.db'
try {
    $sourceSha = (Get-FileHash -LiteralPath (Join-Path $project 'ChannelExponents.lean') -Algorithm SHA256).Hash.ToLowerInvariant()
    $manifestSha = (Get-FileHash -LiteralPath (Join-Path $project 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    function Invoke-Mzf {
        param([string[]]$Arguments)
        $out = & $exe @Arguments --db $db 2>&1
        if ($LASTEXITCODE -ne 0) { throw "mzf $($Arguments -join ' ') failed: $($out -join "`n")" }
        return ($out -join "`n")
    }
    $null = Invoke-Mzf @('init')
    $null = Invoke-Mzf @('cabinet', 'create', 'Main', '--role', 'main', '--id', 'cab-main')
    $null = Invoke-Mzf @('math', 'assertion', 'add', 'a-f018', '--kind', 'theorem', '--statement', 'F-018 two linear channels ratio')
    $null = Invoke-Mzf @('math', 'proof', 'add', 'p-f018', '--target', 'a-f018', '--kind', 'lean', '--status', 'unknown',
        '--toolchain', '4.35.0', '--source-sha', $sourceSha, '--command', 'lake build',
        '--axioms', 'propext,Classical.choice,Quot.sound',
        '--mathlib-rev', '56a005855ea17e0b0958f73ec801ae140b0a1679', '--manifest-sha', $manifestSha,
        '--non-vacuity', '{"witness":"F-018"}', '--checker-kind', 'leanchecker', '--checker-version', '4.35.0')
    $verify = Invoke-Mzf @('math', 'proof', 'verify', 'p-f018', '--project', $project,
        '--source', 'ChannelExponents.lean', '--module', 'ChannelExponents', '--declaration', 'Medium.twoLinearChannels_ratio')
    if ($verify -notmatch '"recheck_exit_code"\s*:\s*0') { throw "Mathlib checker did not report recheck success: $verify" }
    Write-Host "[PASS] Mathlib F-018 verification: $verify"
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
