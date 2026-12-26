#requires -Version 7.0
<#
Main periodic audit gate.

Modes:
  status        show cycle/time audit status (and initialize state if missing)
  after-cycle   called by Main after each role cycle journal is written; prepares a packet automatically when due
  prepare       build a Main audit packet (evidence pack) without changing state
  complete      record a completed audit report and reset cycle/time baselines

State lives in reports/audits/state.json; completed audits append to reports/audits/audit-ledger.jsonl.
The cycle count is derived from reports/role-cycles/*/cycle-*.md, so no manual counter increment is required.
#>
[CmdletBinding()]
param(
    [ValidateSet('status', 'after-cycle', 'prepare', 'complete')]
    [string]$Mode = 'status',
    [string]$RepoRoot = '',
    [string]$DbPath = 'C:\MarfagenezData\workbench.db',
    [string]$StatePath = '',
    [string]$OutDir = '',
    [string]$Trigger = 'auto',
    [string]$ReportPath = '',
    [string]$Summary = '',
    [int]$IntervalHours = 0,
    [int]$CycleBlock = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($RepoRoot)) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
$RepoRoot = [IO.Path]::GetFullPath($RepoRoot)
$auditDir = Join-Path $RepoRoot 'reports/audits'
New-Item -ItemType Directory -Path $auditDir -Force | Out-Null
if ([string]::IsNullOrWhiteSpace($StatePath)) { $StatePath = Join-Path $auditDir 'state.json' }
if ([string]::IsNullOrWhiteSpace($OutDir)) { $OutDir = $auditDir }
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$ledgerPath = Join-Path (Split-Path -Parent $StatePath) 'audit-ledger.jsonl'
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'

function Get-CycleJournals {
    $root = Join-Path $RepoRoot 'reports/role-cycles'
    if (-not (Test-Path -LiteralPath $root)) { return @() }
    @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object {
        Get-ChildItem -LiteralPath $_.FullName -File -Filter 'cycle-*.md' -ErrorAction SilentlyContinue
    } | Sort-Object LastWriteTime -Descending)
}

function New-StateObject {
    $cycles = @(Get-CycleJournals).Count
    $interval = if ($IntervalHours -gt 0) { $IntervalHours } else { 12 }
    $block = if ($CycleBlock -gt 0) { $CycleBlock } else { 30 }
    return [ordered]@{
        schema = 'main-audit-state-v1'
        audit_interval_hours = $interval
        cycle_block_size = $block
        audit_count = 0
        last_time_audit_at = [DateTimeOffset]::UtcNow.ToString('o')
        last_cycle_audit_at = $null
        last_cycle_audit_journal_count = $cycles
        last_report = $null
        last_summary = $null
    }
}

function Convert-ToDto {
    param($Value)
    if ($null -eq $Value) { return $null }
    if ($Value -is [DateTimeOffset]) { return $Value.ToUniversalTime() }
    if ($Value -is [DateTime]) { return [DateTimeOffset]::new($Value.ToUniversalTime()) }
    return [DateTimeOffset]::Parse([string]$Value, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal)
}

function Read-State {
    if (-not (Test-Path -LiteralPath $StatePath)) {
        $fresh = New-StateObject
        Write-State $fresh
        return $fresh
    }
    $state = Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json -AsHashtable
    if (-not $state) { $state = New-StateObject }
    if (-not $state.ContainsKey('schema')) { $state['schema'] = 'main-audit-state-v1' }
    if (-not $state.ContainsKey('audit_interval_hours')) { $state['audit_interval_hours'] = if ($IntervalHours -gt 0) { $IntervalHours } else { 12 } }
    if (-not $state.ContainsKey('cycle_block_size')) { $state['cycle_block_size'] = if ($CycleBlock -gt 0) { $CycleBlock } else { 30 } }
    if (-not $state.ContainsKey('audit_count')) { $state['audit_count'] = 0 }
    if (-not $state.ContainsKey('last_time_audit_at')) { $state['last_time_audit_at'] = [DateTimeOffset]::UtcNow.ToString('o') }
    if (-not $state.ContainsKey('last_cycle_audit_at')) { $state['last_cycle_audit_at'] = $null }
    if (-not $state.ContainsKey('last_cycle_audit_journal_count')) { $state['last_cycle_audit_journal_count'] = @(Get-CycleJournals).Count }
    if (-not $state.ContainsKey('last_report')) { $state['last_report'] = $null }
    if (-not $state.ContainsKey('last_summary')) { $state['last_summary'] = $null }
    $lastTimeDto = Convert-ToDto $state['last_time_audit_at']
    if ($null -eq $lastTimeDto) { $lastTimeDto = [DateTimeOffset]::UtcNow }
    $state['last_time_audit_at'] = $lastTimeDto.ToString('o')
    if ($null -ne $state['last_cycle_audit_at']) {
        $lastCycleDto = Convert-ToDto $state['last_cycle_audit_at']
        if ($null -ne $lastCycleDto) { $state['last_cycle_audit_at'] = $lastCycleDto.ToString('o') }
    }
    return $state
}

function Write-State {
    param($State)
    $State | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $StatePath -Encoding UTF8
}

function Get-Status {
    $state = Read-State
    $now = [DateTimeOffset]::UtcNow
    $journals = @(Get-CycleJournals)
    $cycleCount = $journals.Count
    $baseline = [int]$state['last_cycle_audit_journal_count']
    $cyclesSince = [Math]::Max(0, $cycleCount - $baseline)
    $block = [int]$state['cycle_block_size']
    $interval = [int]$state['audit_interval_hours']
    $lastTime = Convert-ToDto $state['last_time_audit_at']
    $elapsed = [Math]::Round(($now - $lastTime).TotalHours, 2)
    $cycleDue = $cyclesSince -ge $block
    $timeDue = ($now - $lastTime).TotalHours -ge $interval
    return [ordered]@{
        ok = $true
        now = $now.ToString('o')
        cycle_count = $cycleCount
        last_cycle_audit_journal_count = $baseline
        cycles_since_cycle_audit = $cyclesSince
        cycle_block_size = $block
        cycle_due = $cycleDue
        last_time_audit_at = [string]$state['last_time_audit_at']
        elapsed_since_time_audit_hours = $elapsed
        audit_interval_hours = $interval
        time_due = $timeDue
        audit_due = ($cycleDue -or $timeDue)
        audit_count = [int]$state['audit_count']
        last_cycle_audit_at = $state['last_cycle_audit_at']
        last_report = $state['last_report']
        last_summary = $state['last_summary']
        state_path = $StatePath
    }
}

function Invoke-Capture {
    param([string[]]$Command, [string]$WorkDir = $RepoRoot)
    $out = & $Command[0] @($Command | Select-Object -Skip 1) 2>&1
    $code = $LASTEXITCODE
    return [ordered]@{ exit_code = $code; text = ($out -join "`n") }
}

function Build-Packet {
    param([string]$Why = 'manual')
    $status = Get-Status
    $now = [DateTimeOffset]::UtcNow
    $stamp = $now.ToString('yyyy-MM-dd-HHmmss')
    $packetPath = Join-Path $OutDir ($stamp + '-main-audit-packet.md')
    $sb = [System.Text.StringBuilder]::new()
    function Add-Line { param([string]$Line = '') [void]$sb.AppendLine($Line) }
    Add-Line '# Main periodic audit packet'
    Add-Line ''
    Add-Line ('Generated (UTC): ' + $now.ToString('o'))
    Add-Line ('Trigger: ' + $Why)
    Add-Line ('Repository: ' + $RepoRoot)
    Add-Line ('Database: ' + $DbPath)
    Add-Line ''
    Add-Line '## 0. Gate status'
    Add-Line '```json'
    Add-Line ($status | ConvertTo-Json -Depth 6)
    Add-Line '```'
    Add-Line ''
    Add-Line '## 1. Mandate for Main (read fully before acting)'
    Add-Line '- Review the whole project: all roles (Main/Mathematician/Literature; lab is external), recent role-cycle journals, summaries, decisions, queue/tasks, evidence/sources, proofs, code/spec changes and git history since the previous audit.'
    Add-Line '- Diagnose bottlenecks and risks; decide the highest-impact changes for the next block; do not merely summarize.'
    Add-Line '- Apply concrete changes where justified: instructions/messages to roles through mzf msg, queue/task changes through mzf knowledge, code/spec fixes with tests, plan/goal adjustments. Preserve truthful limits; never fabricate lab results or sources; never accept formulas without proof.'
    Add-Line '- Run appropriate verification (tests / run.ps1 verify), create a durable backup and projections when data changes, write the audit report under reports/audits/, and commit/push if changes are made.'
    Add-Line '- Finish by calling: pwsh -NoProfile -File scripts/main-periodic-audit.ps1 -Mode complete -ReportPath <report> -Summary "<one-line outcome>".'
    Add-Line ''
    Add-Line '## 2. Git state and recent history'
    Add-Line '```text'
    Add-Line ((Invoke-Capture @('git', '-C', $RepoRoot, 'status', '--short')).text)
    Add-Line '--- branch ---'
    Add-Line ((Invoke-Capture @('git', '-C', $RepoRoot, 'branch', '--show-current')).text)
    Add-Line '--- recent log ---'
    Add-Line ((Invoke-Capture @('git', '-C', $RepoRoot, 'log', '--oneline', '-60')).text)
    Add-Line '--- recent diff stat ---'
    Add-Line ((Invoke-Capture @('git', '-C', $RepoRoot, 'log', '-10', '--stat', '--oneline')).text)
    Add-Line '```'
    Add-Line ''
    Add-Line '## 3. Current health'
    if (Test-Path -LiteralPath $exe) {
        Add-Line '```json'
        Add-Line ((Invoke-Capture @($exe, 'health', '--db', $DbPath)).text)
        Add-Line '```'
        Add-Line ''
        Add-Line '## 4. Current knowledge board (tasks, evidence, coverage, blocked, external handoffs)'
        Add-Line '```json'
        Add-Line ((Invoke-Capture @($exe, 'knowledge', 'board', '--limit', '10', '--db', $DbPath)).text)
        Add-Line '```'
    } else {
        Add-Line ('Workbench executable not found: ' + $exe)
    }
    Add-Line ''
    Add-Line '## 5. Goal projections'
    foreach ($name in @('GOAL-QUEUE.md', 'SYSTEM-BRIEF.md')) {
        $p = Join-Path $RepoRoot $name
        Add-Line ('### ' + $name)
        if (Test-Path -LiteralPath $p) { Add-Line ((Get-Content -LiteralPath $p -Raw)) } else { Add-Line '(missing)' }
        Add-Line ''
    }
    Add-Line '## 6. Role-cycle work'
    $journals = @(Get-CycleJournals)
    Add-Line ('Total cycle journal files: ' + $journals.Count)
    $dirs = Join-Path $RepoRoot 'reports/role-cycles'
    if (Test-Path -LiteralPath $dirs) {
        Add-Line '### Cycle groups'
        foreach ($d in Get-ChildItem -LiteralPath $dirs -Directory | Sort-Object Name) {
            $count = @(Get-ChildItem -LiteralPath $d.FullName -File -Filter 'cycle-*.md' -ErrorAction SilentlyContinue).Count
            Add-Line ('- ' + $d.Name + ': ' + $count + ' cycle journals')
        }
    }
    Add-Line ''
    Add-Line '### Latest 60 cycle journals (full text)'
    foreach ($j in ($journals | Select-Object -First 60)) {
        $rel = [IO.Path]::GetRelativePath($RepoRoot, $j.FullName)
        Add-Line ('#### ' + $rel)
        Add-Line ((Get-Content -LiteralPath $j.FullName -Raw))
        Add-Line ''
    }
    Add-Line '## 7. Reports inventory and recent summaries'
    $reportRoot = Join-Path $RepoRoot 'reports'
    if (Test-Path -LiteralPath $reportRoot) {
        $top = @(Get-ChildItem -LiteralPath $reportRoot -File | Sort-Object LastWriteTime -Descending)
        Add-Line '### Root reports'
        foreach ($f in $top) { Add-Line ('- ' + $f.Name + ' (' + $f.Length + ' bytes, ' + $f.LastWriteTimeUtc.ToString('u') + ')') }
        Add-Line ''
        Add-Line '### Recent summary contents (latest 8 markdown summaries at root)'
        foreach ($f in ($top | Where-Object { $_.Extension -eq '.md' -and $_.Name -match 'summary|audit|pilot' } | Select-Object -First 8)) {
            Add-Line ('#### ' + $f.Name)
            Add-Line ((Get-Content -LiteralPath $f.FullName -Raw))
            Add-Line ''
        }
    }
    Add-Line '## 8. Audit ledger (previous completions)'
    if (Test-Path -LiteralPath $ledgerPath) { Add-Line ((Get-Content -LiteralPath $ledgerPath -Raw)) } else { Add-Line '(empty; no completed audit yet)' }
    Add-Line ''
    Add-Line '## 9. Required audit output (write under reports/audits/YYYY-MM-DD-HHmm-main-audit.md)'
    Add-Line '- Verdict: is the contour moving toward L1-L4 goals? Metrics vs previous audit/block.'
    Add-Line '- Role-by-role review (Main / Mathematician / Literature / external lab): what worked, what was noise, what to change.'
    Add-Line '- Evidence/queue/code/history findings with exact IDs, paths, SHAs.'
    Add-Line '- Concrete actions taken in this audit: messages sent, tasks changed, queue/spec/code edits, tests.'
    Add-Line '- Next 30-cycle plan/goal gate and explicit limits/blockers.'
    Add-Line '- Verification evidence (tests/verify/health/backup) and commit SHA if any.'
    Add-Line ''
    $sb.ToString() | Set-Content -LiteralPath $packetPath -Encoding UTF8
    return [ordered]@{ ok = $true; packet_path = $packetPath; trigger = $Why; due = [bool]$status['audit_due']; status = $status }
}

$modeNorm = $Mode.ToLowerInvariant()
if ($modeNorm -eq 'status') {
    Get-Status | ConvertTo-Json -Depth 6
    exit 0
}
if ($modeNorm -eq 'after-cycle') {
    $status = Get-Status
    $after = [ordered]@{ ok = $true; audit_due = [bool]$status['audit_due']; status = $status; packet_path = $null; action_required = 'continue cycles' }
    if ($status['audit_due']) {
        $why = if ($status['cycle_due'] -and $status['time_due']) { 'cycle+time' } elseif ($status['cycle_due']) { 'cycle' } else { 'time' }
        $packet = Build-Packet -Why $why
        $after['packet_path'] = $packet['packet_path']
        $after['trigger'] = $why
        $after['action_required'] = 'pause new cycles; perform Main audit from packet; then complete audit'
    }
    $after | ConvertTo-Json -Depth 8
    exit 0
}
if ($modeNorm -eq 'prepare') {
    $packet = Build-Packet -Why $Trigger
    $packet | ConvertTo-Json -Depth 8
    exit 0
}
if ($modeNorm -eq 'complete') {
    if ([string]::IsNullOrWhiteSpace($ReportPath)) { throw 'complete requires -ReportPath' }
    if ([string]::IsNullOrWhiteSpace($Summary)) { throw 'complete requires -Summary' }
    $resolvedReport = if ([IO.Path]::IsPathRooted($ReportPath)) { $ReportPath } else { Join-Path $RepoRoot $ReportPath }
    $resolvedReport = [IO.Path]::GetFullPath($resolvedReport)
    if (-not (Test-Path -LiteralPath $resolvedReport)) { throw ('report not found: ' + $resolvedReport) }
    if ((Get-Item -LiteralPath $resolvedReport).Length -le 0) { throw ('report is empty: ' + $resolvedReport) }
    $state = Read-State
    $status = Get-Status
    $now = [DateTimeOffset]::UtcNow
    $nextNumber = [int]$state['audit_count'] + 1
    $entry = [ordered]@{
        audit_number = $nextNumber
        completed_at = $now.ToString('o')
        trigger = $Trigger
        report = [IO.Path]::GetRelativePath($RepoRoot, $resolvedReport)
        summary = $Summary
        cycle_count = $status['cycle_count']
        cycles_since_previous = $status['cycles_since_cycle_audit']
        elapsed_since_time_audit_hours = $status['elapsed_since_time_audit_hours']
        audit_interval_hours = $state['audit_interval_hours']
        cycle_block_size = $state['cycle_block_size']
    }
    $line = $entry | ConvertTo-Json -Compress -Depth 6
    Add-Content -LiteralPath $ledgerPath -Value $line -Encoding UTF8
    $state['audit_count'] = $nextNumber
    $state['last_time_audit_at'] = $now.ToString('o')
    $state['last_cycle_audit_at'] = $now.ToString('o')
    $state['last_cycle_audit_journal_count'] = $status['cycle_count']
    $state['last_report'] = $entry['report']
    $state['last_summary'] = $Summary
    Write-State $state
    [ordered]@{ ok = $true; recorded = $entry; state = $state } | ConvertTo-Json -Depth 6
    exit 0
}
throw ('unsupported mode: ' + $Mode)
