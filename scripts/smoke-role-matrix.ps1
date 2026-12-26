$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $repo 'src\Marfagenez.Workbench\bin\Release\net10.0\win-x64\Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "build Workbench first: $exe" }
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-role-matrix-' + [guid]::NewGuid().ToString('N'))
$db = Join-Path $root 'workbench.db'
$checks = 0
$oldActor = $env:MZF_ACTOR
$env:MZF_ACTOR = $null

function Raw([string[]]$arguments) {
    $output = & $exe @arguments --db $db 2>&1
    return @{ code = $LASTEXITCODE; output = ($output -join ' ') }
}
function As([string]$actor, [string[]]$arguments) {
    return Raw (@($arguments + @('--cabinet', $actor)))
}
function Ok([string]$name, [string]$actor, [string[]]$arguments) {
    $r = As $actor $arguments
    if ($r.code -ne 0) { throw "$name failed: $($r.output)" }
    $script:checks++
}
function Denied([string]$name, [string]$actor, [string[]]$arguments) {
    $r = As $actor $arguments
    if ($r.code -eq 0) { throw "$name unexpectedly succeeded: $($r.output)" }
    $script:checks++
}
try {
    New-Item -ItemType Directory -Path $root | Out-Null
    if ((Raw @('init')).code -ne 0) { throw 'init failed' }
    if ((Raw @('cabinet','create','Main','--role','main','--id','cab-main','--system')).code -ne 0) { throw 'main cabinet failed' }
    Ok 'create math cabinet' 'cab-main' @('cabinet','create','Math','--role','mathematician','--id','cab-math')
    Ok 'create literature cabinet' 'cab-main' @('cabinet','create','Literature','--role','literature','--id','cab-lit')
    Ok 'create lab cabinet' 'cab-main' @('cabinet','create','Lab','--role','lab','--id','cab-lab')
    Ok 'main goal' 'cab-main' @('goal','add','Role matrix goal','--id','g-matrix','--priority','10')
    Ok 'main math work' 'cab-main' @('work','add','Math role task','--role','mathematician','--goal','g-matrix','--id','w-matrix-math')
    Ok 'main lit work' 'cab-main' @('work','add','Literature role task','--role','literature','--goal','g-matrix','--id','w-matrix-lit')
    Ok 'main lab work' 'cab-main' @('work','add','Lab role task','--role','lab','--goal','g-matrix','--id','w-matrix-lab')

    Denied 'lab cannot create math concept' 'cab-lab' @('math','concept','add','c-wrong','--label','wrong role')
    Denied 'math cannot create literature work' 'cab-math' @('lit','work','add','wrong role','--id','w-wrong')
    Denied 'literature cannot add resource' 'cab-lit' @('resource','add','cpu-wrong','--kind','cpu','--model','wrong role')
    Denied 'lab cannot claim math work' 'cab-lab' @('work','claim','w-matrix-math','--lease-seconds','60')
    Denied 'main-only accept rejects math actor' 'cab-math' @('work','accept','w-matrix-math')

    Ok 'math claim' 'cab-math' @('work','claim','w-matrix-math','--lease-seconds','300')
    Ok 'math concept' 'cab-math' @('math','concept','add','c-matrix','--label','Matrix concept')
    Ok 'math v0 claim' 'cab-math' @('math','add','claim','Role matrix synthetic claim','--id','m-matrix')
    Ok 'math assertion' 'cab-math' @('math','assertion','add','a-matrix','--kind','theorem','--statement','A synthetic theorem for role matrix testing','--context','{"scope":"role-matrix injection test"}')
    Ok 'math revision' 'cab-math' @('math','assertion','revise','a-matrix','--statement','A synthetic theorem for role matrix testing, revised')
    Ok 'math submit' 'cab-math' @('work','done','w-matrix-math','--result-ref','assertion:a-matrix')

    Ok 'literature claim' 'cab-lit' @('work','claim','w-matrix-lit','--lease-seconds','300')
    Ok 'literature work' 'cab-lit' @('lit','work','add','Matrix literature work','--id','w-matrix-paper','--year','2026','--doi','10.1000/role-matrix')
    Ok 'literature stance' 'cab-lit' @('lit','stance','add','w-matrix-paper','claim','m-matrix','supports','role-matrix test','--quote','A synthetic quote','--locator','p.1')
    Ok 'literature submit' 'cab-lit' @('work','done','w-matrix-lit','--result-ref','lit_work:w-matrix-paper')

    Ok 'lab claim' 'cab-lab' @('work','claim','w-matrix-lab','--lease-seconds','300')
    Ok 'lab resource' 'cab-lab' @('resource','add','cpu-matrix','--kind','cpu','--model','Matrix CPU')
    Ok 'lab experiment' 'cab-lab' @('experiment','add','Matrix experiment','--requester','cab-math','--size','small','--id','x-matrix')
    $plan = As 'cab-lab' @('experiment','plan','x-matrix','--resource','cpu-matrix','--engine','python','--rationale','role matrix')
    if ($plan.code -ne 0) { throw "plan failed: $($plan.output)" }
    $checks++
    $planId = [regex]::Match($plan.output, '"id"\s*:\s*"([^"]+)"').Groups[1].Value
    if (-not $planId) { throw 'plan id missing' }
    Ok 'lab optimize' 'cab-lab' @('experiment','optimize','x-matrix','--kind','batch','--description','synthetic optimization')
    $start = As 'cab-lab' @('experiment','start',$planId)
    if ($start.code -ne 0) { throw "start failed: $($start.output)" }
    $checks++
    $runId = [regex]::Match($start.output, '"run_id"\s*:\s*"([^"]+)"').Groups[1].Value
    if (-not $runId) { throw 'run id missing' }
    Ok 'lab finish' 'cab-lab' @('experiment','finish',$runId,'--status','success','--outputs','{"synthetic":true}')
    Denied 'lab finish twice rejected' 'cab-lab' @('experiment','finish',$runId,'--status','success')
    Ok 'lab submit' 'cab-lab' @('work','done','w-matrix-lab','--result-ref',('run:' + $runId))

    Ok 'main accepts math work' 'cab-main' @('work','accept','w-matrix-math','--rationale','role matrix')
    Ok 'main accepts lit work' 'cab-main' @('work','accept','w-matrix-lit','--rationale','role matrix')
    Ok 'main accepts lab work' 'cab-main' @('work','accept','w-matrix-lab','--rationale','role matrix')
    Denied 'accepted work cannot be accepted again' 'cab-main' @('work','accept','w-matrix-math')
    if ((Raw @('event','verify')).code -ne 0) { throw 'event verify failed' }
    $checks++
    if ((Raw @('math','validate')).code -ne 0 -or (Raw @('lit','validate')).code -ne 0 -or (Raw @('experiment','validate')).code -ne 0) { throw 'validator failed' }
    $checks++
    Write-Output "PASS: $checks role matrix checks"
    exit 0
}
finally {
    $env:MZF_ACTOR = $oldActor
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
}
