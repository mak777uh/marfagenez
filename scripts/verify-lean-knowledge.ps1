param([Parameter(Mandatory)][string]$RepoRoot)
$ErrorActionPreference = 'Stop'
$project = Join-Path $RepoRoot 'pilots\def11-organization'
Push-Location $project
try {
    $buildOutput = & lake build 2>&1
    if ($LASTEXITCODE -ne 0) { Write-Host ($buildOutput -join "`n"); exit 1 }
    $manifestPath = Join-Path $project 'knowledge-theorems.txt'
    if (-not (Test-Path -LiteralPath $manifestPath)) { Write-Host 'Missing Lean knowledge theorem manifest.'; exit 1 }
    $theorems = @(Get-Content -LiteralPath $manifestPath | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
    if ($theorems.Count -eq 0) { Write-Host 'Empty Lean knowledge theorem manifest.'; exit 1 }
    $probe = Join-Path $project ('axioms-check-' + [guid]::NewGuid().ToString('N') + '.lean')
    $probeLines = @('import KnowledgeAll') + @($theorems | ForEach-Object { "#print axioms $_" })
    Set-Content -LiteralPath $probe -Encoding UTF8 -Value $probeLines
    try {
        $axiomOutput = & lake env lean $probe 2>&1
        if ($LASTEXITCODE -ne 0) { Write-Host ($axiomOutput -join "`n"); exit 1 }
        $text = $axiomOutput -join "`n"
        $badLines = @($axiomOutput | Where-Object { $_ -match '(^|\s)error[:(]|unknown identifier|declaration.*not found' })
        $hasUnknown = ($text -notmatch 'propext' -or $text -match 'sorryAx') -or ($badLines.Count -gt 0)
        $allowedAxioms = @('propext', 'Classical.choice', 'Quot.sound')
        foreach ($line in @($axiomOutput | Where-Object { $_ -match 'depends on axioms:' })) {
            $m = [regex]::Match($line, '\[(.*)\]')
            if ($m.Success) {
                foreach ($axiom in ($m.Groups[1].Value -split ',')) {
                    $a = $axiom.Trim()
                    if ($a -and ($allowedAxioms -notcontains $a)) { $hasUnknown = $true }
                }
            }
        }
        foreach ($name in $theorems) { if ($text -notmatch [regex]::Escape($name)) { $hasUnknown = $true } }
        if ($hasUnknown) {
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
