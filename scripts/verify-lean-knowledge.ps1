param([Parameter(Mandatory)][string]$RepoRoot)
$ErrorActionPreference = 'Stop'
$project = Join-Path $RepoRoot 'pilots\def11-organization'
Push-Location $project
try {
    $buildOutput = & lake build 2>&1
    if ($LASTEXITCODE -ne 0) { Write-Host ($buildOutput -join "`n"); exit 1 }
    $probe = Join-Path $project ('axioms-check-' + [guid]::NewGuid().ToString('N') + '.lean')
    Set-Content -LiteralPath $probe -Encoding UTF8 -Value @('import OrganizationAssembly', '#print axioms Medium.COT.mass_maintaining_implies_selfmaintaining', '#print axioms Medium.COT.closed_and_mass_maintaining_organization', '#print axioms Medium.COT.mass_maintaining_not_closed')
    try {
        $axiomOutput = & lake env lean $probe 2>&1
        if ($LASTEXITCODE -ne 0) { Write-Host ($axiomOutput -join "`n"); exit 1 }
        $text = $axiomOutput -join "`n"
        if ($text -notmatch 'propext' -or $text -notmatch 'Classical\.choice' -or $text -notmatch 'Quot\.sound' -or $text -match 'sorryAx' -or $text -notmatch 'mass_maintaining_not_closed') {
            Write-Host "Unexpected axiom set: $text"
            exit 1
        }
    }
    finally {
        Remove-Item -LiteralPath $probe -Force -ErrorAction SilentlyContinue
    }
}
finally {
    Pop-Location
}
Write-Host 'Lean def11 knowledge libraries build and theorem axiom guard passed.'
