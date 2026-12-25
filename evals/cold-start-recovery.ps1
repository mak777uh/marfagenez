param(
    [string]$Exe = (Join-Path $PSScriptRoot '..\src\Marfagenez.Workbench\bin\Release\net10.0\win-x64\Marfagenez.Workbench.exe')
)

$ErrorActionPreference = 'Stop'
$env:MZF_ACTOR = 'system'
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-cold-start-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $root | Out-Null
$db = Join-Path $root 'workbench.db'

function Invoke-Mzf {
    param([string[]]$Arguments)
    $output = & $Exe @Arguments --db $db 2>&1
    if ($LASTEXITCODE -ne 0) { throw "mzf $($Arguments -join ' ') failed: $output" }
    return ($output -join "`n")
}

try {
    Invoke-Mzf @('cabinet', 'create', 'Main', '--role', 'main', '--id', 'cab-main') | Out-Null
    Invoke-Mzf @('cabinet', 'create', 'Math', '--role', 'mathematician', '--id', 'cab-math') | Out-Null
    Invoke-Mzf @('goal', 'add', 'Recover the canonical cycle', '--id', 'g-recover', '--priority', '1') | Out-Null
    Invoke-Mzf @('work', 'add', 'Recover acceptance state', '--role', 'mathematician', '--goal', 'g-recover', '--id', 'w-recover') | Out-Null
    Invoke-Mzf @('work', 'claim', 'w-recover', '--cabinet', 'cab-math') | Out-Null
    Invoke-Mzf @('work', 'done', 'w-recover', '--result-ref', 'evidence-1') | Out-Null

    $bundle = Invoke-Mzf @('context-bundle', '--cabinet', 'cab-main', '--tier', 't1', '--token-budget', '4000') | ConvertFrom-Json
    $health = Invoke-Mzf @('health') | ConvertFrom-Json
    $goals = Invoke-Mzf @('goal', 'list') | ConvertFrom-Json
    $recover = $goals | Where-Object { $_.id -eq 'g-recover' } | Select-Object -First 1

    $checks = [ordered]@{
        project_goal_visible = [bool]($bundle.project_goal -and $bundle.project_goal.title)
        target_goal_visible = [bool]($bundle.open_goals.id -contains 'g-recover')
        cursor_matches_event_head = ($bundle.event_cursor -eq $health.event_seq)
        truncation_is_explicit = [bool]($bundle.PSObject.Properties.Name -contains 'omitted_sections' -and $bundle.PSObject.Properties.Name -contains 'has_more')
        work_submission_visible = [bool]((Invoke-Mzf @('work', 'show', 'w-recover') | ConvertFrom-Json).result_ref -eq 'evidence-1')
        goal_answers = [bool]($recover -and $recover.title -eq 'Recover the canonical cycle')
    }
    $passed = @($checks.Values | Where-Object { $_ }).Count
    $result = [ordered]@{
        ok = ($passed -eq $checks.Count)
        checks = $checks
        passed = $passed
        total = $checks.Count
        bundle_event_cursor = $bundle.event_cursor
        health_event_seq = $health.event_seq
        omitted_sections = $bundle.omitted_sections
        note = 'cold-start contract benchmark; it restarts the CLI process with a fresh temp DB, then expects the agent to recover state only from context-bundle plus read-only CLI queries'
    }
    $json = $result | ConvertTo-Json -Depth 8
    Write-Output $json
    $out = Join-Path $root 'result.json'
    Set-Content -LiteralPath $out -Value $json -Encoding utf8NoBOM
    if (-not $result.ok) { exit 1 }
} finally {
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue }
}
