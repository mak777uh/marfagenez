#requires -Version 7.0
[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$exe = Join-Path $RepoRoot 'src\Marfagenez.Workbench\bin\Release\net10.0\win-x64\Marfagenez.Workbench.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Build Workbench first: $exe" }
$root = Join-Path ([IO.Path]::GetTempPath()) ('mzf-role-e2e-' + [guid]::NewGuid().ToString('N'))
$db = Join-Path $root 'workbench.db'
$checks = 0
$oldActor = $env:MZF_ACTOR
$env:MZF_ACTOR = $null

function Raw([string[]]$Arguments) {
    $out = & $exe @Arguments --db $db 2>&1
    return @{ code = $LASTEXITCODE; output = ($out -join ' ') }
}
function As([string]$Actor, [string[]]$Arguments) {
    return Raw (@($Arguments + @('--cabinet', $Actor)))
}
function Ok([string]$Name, [string]$Actor, [string[]]$Arguments) {
    $r = As $Actor $Arguments
    if ($r.code -ne 0) { throw "$Name failed: $($r.output)" }
    $script:checks++
}
function Denied([string]$Name, [string]$Actor, [string[]]$Arguments) {
    $r = As $Actor $Arguments
    if ($r.code -eq 0) { throw "$Name unexpectedly succeeded: $($r.output)" }
    $script:checks++
}
function Out([string]$Actor, [string[]]$Arguments) {
    $r = As $Actor $Arguments
    if ($r.code -ne 0) { throw "CLI failed [$Actor] $($Arguments -join ' '): $($r.output)" }
    return $r.output
}
function Contains([string]$Text, [string]$Needle) { return $Text.Contains($Needle, [StringComparison]::OrdinalIgnoreCase) }

try {
    New-Item -ItemType Directory -Path $root | Out-Null
    if ((Raw @('init')).code -ne 0) { throw 'init failed' }
    if ((Raw @('cabinet','create','Main','--role','main','--id','cab-main','--system')).code -ne 0) { throw 'main cabinet failed' }
    Ok 'create math' 'cab-main' @('cabinet','create','Math','--role','mathematician','--id','cab-math')
    Ok 'create literature' 'cab-main' @('cabinet','create','Literature','--role','literature','--id','cab-lit')
    Ok 'create lab' 'cab-main' @('cabinet','create','Lab','--role','lab','--id','cab-lab')
    Ok 'main goal' 'cab-main' @('goal','add','E2E scientific role scenario','--id','g-e2e','--priority','10')
    Ok 'main child goal' 'cab-main' @('goal','add','E2E dependent goal','--id','g-e2e-child','--priority','20','--deps','g-e2e')
    Ok 'main decision' 'cab-main' @('decision','add','Run all roles end-to-end','--context','e2e synthetic','--rationale','exercise all new scientific infrastructure','--links','g-e2e')
    Ok 'main math work' 'cab-main' @('work','add','Prove organization pilot theorem','--role','mathematician','--goal','g-e2e','--id','w-e2e-math')
    Ok 'main lit work' 'cab-main' @('work','add','Collect verified passage and stance','--role','literature','--goal','g-e2e','--id','w-e2e-lit')
    Ok 'main lab work' 'cab-main' @('work','add','Run governed synthetic experiment','--role','lab','--goal','g-e2e','--id','w-e2e-lab')
    $healthBefore = Out 'cab-main' @('health')
    if (-not (Contains $healthBefore 'g-e2e-child')) { throw 'health did not report child dependency state' }
    $checks++

    # Mathematician: real Lean proof, formalization, witness path and role isolation.
    Ok 'math claim' 'cab-math' @('work','claim','w-e2e-math','--lease-seconds','600')
    Ok 'math checkpoint' 'cab-math' @('checkpoint','add','--work-item','w-e2e-math','--summary','Math claimed E2E task','--cursor','step-math-1')
    Ok 'math concept' 'cab-math' @('math','concept','add','c-e2e','--label','E2E organization concept')
    Ok 'math assertion' 'cab-math' @('math','assertion','add','a-e2e','--kind','theorem','--statement','Synthetic E2E theorem linked to the organization pilot project','--context','{"scope":"organization pilot theorem"}')
    $pilot = Join-Path $RepoRoot 'pilots\def11-organization'
    . (Join-Path $RepoRoot 'scripts\canonical-file-hash.ps1')
    $sourceSha = Get-CanonicalTextSha256 -Path (Join-Path $pilot 'Organization.lean')
    $manifestSha = (Get-FileHash -LiteralPath (Join-Path $pilot 'lake-manifest.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    Ok 'math proof add' 'cab-math' @('math','proof','add','p-e2e','--target','a-e2e','--kind','lean','--status','unknown','--toolchain','4.35.0','--source-sha',$sourceSha,'--command','lake build','--axioms','propext,Quot.sound','--core-only','--manifest-sha',$manifestSha,'--non-vacuity','{"witness":"role-e2e"}','--checker-kind','leanchecker','--checker-version','4.35.0')
    $proofVerify = Out 'cab-math' @('math','proof','verify','p-e2e','--project',$pilot,'--source','Organization.lean','--module','Organization','--declaration','Medium.COT.organization_iff_organizationB')
    if ($proofVerify -notmatch '"artifact_sha256"\s*:\s*"[0-9a-f]{64}"') { throw "real Lean verify did not return artifact: $proofVerify" }
    $checks++
    Ok 'math formalization add' 'cab-math' @('math','formalization','add','f-e2e','--assertion','a-e2e','--formal-statement','Synthetic E2E theorem linked to the organization pilot project','--module','Organization','--declaration','Medium.COT.organization_iff_organizationB','--mapping-kind','proves')
    Denied 'math cannot self-review formalization' 'cab-math' @('math','formalization','review','f-e2e','--status','approved','--rationale','self review')
    Denied 'math cannot add rights record' 'cab-math' @('sci','rights','add','rights-denied','--source','x','--content-type','full_text','--ownership-basis','x','--scope','denied')
    Denied 'math cannot add literature work' 'cab-math' @('sci','work','add','w-denied','--title','Denied','--type','paper')
    Ok 'math submit typed proof ref' 'cab-math' @('work','done','w-e2e-math','--result-ref','proof:p-e2e')
    Ok 'math axiom add' 'cab-math' @('math','assertion','add','a-e2e-axiom','--kind','axiom','--statement','Explicit E2E synthetic assumption','--context','{"scope":"synthetic E2E test","justification":"explicit synthetic assumption","non_vacuity_witness":"explicit E2E witness"}')
    Ok 'math axiom revise witness' 'cab-math' @('math','assertion','revise','a-e2e-axiom','--statement','Explicit E2E synthetic assumption','--context','{"scope":"synthetic E2E test revised","justification":"explicit synthetic assumption","non_vacuity_witness":"explicit E2E witness"}')
    Denied 'math axiom acceptance needs main' 'cab-math' @('math','accept','assertion','a-e2e-axiom','--rationale','math cannot accept')

    # Main: review and accept math; owns rights/reviews.
    Ok 'main formalization review' 'cab-main' @('math','formalization','review','f-e2e','--status','approved','--rationale','Main reviewed E2E mapping')
    Ok 'main accept theorem' 'cab-main' @('math','accept','assertion','a-e2e','--rationale','real Lean checked and formalization approved','--evidence-refs','p-e2e')
    Ok 'main accept math work' 'cab-main' @('work','accept','w-e2e-math','--rationale','typed proof result accepted')
    Denied 'math cannot accept own work' 'cab-math' @('work','accept','w-e2e-math')
    Ok 'main accept axiom witness' 'cab-main' @('math','accept','assertion','a-e2e-axiom','--rationale','explicit witness accepted under assumption policy')

    # Literature: claim, provider fixture, passage, bound rights, record verification, review, stance, staleness.
    Ok 'lit claim' 'cab-lit' @('work','claim','w-e2e-lit','--lease-seconds','600')
    Ok 'lit checkpoint' 'cab-lit' @('checkpoint','add','--work-item','w-e2e-lit','--summary','Literature claimed E2E task','--cursor','step-lit-1')
    $fixture = Join-Path $root 'crossref-e2e.json'
    Set-Content -LiteralPath $fixture -Encoding UTF8 -Value '{"message":{"title":["Chemical Organisation Theory"],"DOI":"10.1007/s11538-006-9130-8","URL":"https://doi.org/10.1007/s11538-006-9130-8","container-title":["Bulletin of Mathematical Biology"],"issued":{"date-parts":[[2007,4,18]]}}}'
    $snapOut = Out 'cab-lit' @('sci','provider','fetch','snap-e2e','--provider','crossref','--id','10.1007/s11538-006-9130-8','--file',$fixture)
    if ($snapOut -notmatch '"source_mode"\s*:\s*"fixture"') { throw 'provider snapshot not fixture mode' }
    $checks++
    Ok 'lit work add' 'cab-lit' @('sci','work','add','w-e2e-paper','--title','Chemical Organisation Theory','--type','paper','--year','2007')
    Ok 'lit version add' 'cab-lit' @('sci','version','add','v-e2e','--work','w-e2e-paper','--doi','10.1007/s11538-006-9130-8','--openalex','W-e2e')
    Ok 'lit passage add' 'cab-lit' @('sci','passage','add','p-e2e-passage','--work','w-e2e-paper','--version','v-e2e','--snapshot','snap-e2e','--locator-json','{"line":1}','--quote-original','A short permitted quote','--access-level','fragment_read')
    $sourceText = Join-Path $root 'e2e-source.txt'
    Set-Content -LiteralPath $sourceText -Encoding UTF8 -Value 'A short permitted quote for E2E verification.' -NoNewline
    $sourceTextSha = (Get-FileHash -LiteralPath $sourceText -Algorithm SHA256).Hash.ToLowerInvariant()
    Ok 'main bound rights' 'cab-main' @('sci','rights','add','rights-e2e','--source','local-e2e','--content-type','full_text','--ownership-basis','local e2e fixture','--scope','e2e verification','--work-version','v-e2e','--document-sha',$sourceTextSha)
    Denied 'lit cannot review passage' 'cab-lit' @('sci','passage','review','p-e2e-passage','--status','verified','--rationale','self review','--verification','missing')
    $recordOut = Out 'cab-lit' @('sci','passage','verify','p-e2e-passage','--source-file',$sourceText,'--rights-record','rights-e2e','--record')
    $verificationId = [regex]::Match($recordOut, '"verification_id"\s*:\s*"([^"]+)"').Groups[1].Value
    if (-not $verificationId -or $recordOut -notmatch '"locator_verified"\s*:\s*true') { throw "record verification failed: $recordOut" }
    $checks++
    Ok 'lit stance add' 'cab-lit' @('sci','stance','add','st-e2e','--passage','p-e2e-passage','--target-kind','assertion','--target-id','a-e2e','--rel','mentions','--rationale','candidate E2E stance')
    Denied 'lit cannot resource add' 'cab-lit' @('resource','add','cpu-denied','--kind','cpu','--model','Denied')
    Denied 'lit stance review before passage verify by main' 'cab-lit' @('sci','stance','review','st-e2e','--status','verified','--rationale','self review')
    Ok 'lit submit typed passage ref' 'cab-lit' @('work','done','w-e2e-lit','--result-ref','passage:p-e2e-passage')
    Ok 'main review passage verified' 'cab-main' @('sci','passage','review','p-e2e-passage','--status','verified','--rationale','line and source verified','--verification',$verificationId)
    Ok 'main review stance verified' 'cab-main' @('sci','stance','review','st-e2e','--status','verified','--rationale','passage verified and current')
    Ok 'main accept literature work' 'cab-main' @('work','accept','w-e2e-lit','--rationale','typed passage result accepted')
    Ok 'main rights revoke' 'cab-main' @('sci','rights','revoke','rights-e2e','--rationale','E2E staleness trigger')
    if ((Out 'cab-main' @('sci','show','w-e2e-paper')) -notmatch '"status"\s*:\s*"stale"') { throw 'rights revoke did not immediately stale stance/passage' }
    $checks++
    $refresh = Out 'cab-main' @('sci','freshness','refresh','--now','2030-01-01T00:00:00Z')
    if ($refresh -notmatch '"passages_staled"\s*:\s*\[\]' -or $refresh -notmatch '"stances_staled"\s*:\s*\[\]') { throw "freshness refresh not idempotent after immediate revoke stale: $refresh" }
    $checks++
    if ((Out 'cab-main' @('sci','show','w-e2e-paper')) -notmatch '"status"\s*:\s*"stale"') { throw 'stale stance not visible in sci show' }
    $checks++

    # Lab: resource, plan, governed real process with env/seeds/input hash and typed run result.
    Ok 'lab claim' 'cab-lab' @('work','claim','w-e2e-lab','--lease-seconds','600')
    Ok 'lab checkpoint' 'cab-lab' @('checkpoint','add','--work-item','w-e2e-lab','--summary','Lab claimed E2E task','--cursor','step-lab-1')
    Ok 'lab resource' 'cab-lab' @('resource','add','cpu-e2e','--kind','cpu','--model','E2E CPU')
    Ok 'lab experiment' 'cab-lab' @('experiment','add','E2E governed run','--requester','cab-math','--size','small','--id','x-e2e')
    $planOut = Out 'cab-lab' @('experiment','plan','x-e2e','--resource','cpu-e2e','--engine','cmd','--rationale','E2E runner contract')
    $planId = [regex]::Match($planOut, '"id"\s*:\s*"([^"]+)"').Groups[1].Value
    if (-not $planId) { throw 'lab plan id missing' }
    $inputFile = Join-Path $root 'runner-input.txt'
    Set-Content -LiteralPath $inputFile -Encoding UTF8 -Value 'stable e2e input' -NoNewline
    $inputSha = (Get-FileHash -LiteralPath $inputFile -Algorithm SHA256).Hash.ToLowerInvariant()
    $runOut = Out 'cab-lab' @('experiment','run',$planId,'--command','cmd.exe','--args-json','["/c","echo %MZF_TEST_ENV% %MZF_SEEDS_JSON%"]','--env-json','{"MZF_TEST_ENV":"e2e-env"}','--seeds-json','{"seed":7}','--input-hashes-json',('{"runner-input.txt":"' + $inputSha + '"}'),'--working-dir',$root,'--max-output-bytes','10000')
    $runId = [regex]::Match($runOut, '"run_id"\s*:\s*"([^"]+)"').Groups[1].Value
    $stdoutSha = [regex]::Match($runOut, '"stdout_sha256"\s*:\s*"([0-9a-f]{64})"').Groups[1].Value
    if (-not $runId -or -not $stdoutSha) { throw "lab run missing ids: $runOut" }
    $stdoutContent = Get-Content -LiteralPath (Join-Path $root ('cas\' + $stdoutSha)) -Raw
    if ($stdoutContent -notmatch 'e2e-env' -or $stdoutContent -notmatch 'seed') { throw "runner env/seeds not applied: $stdoutContent" }
    $checks++
    Denied 'lab cannot add math concept' 'cab-lab' @('math','concept','add','c-denied','--label','Denied')
    Denied 'lab cannot accept work' 'cab-lab' @('work','accept','w-e2e-lab')
    Ok 'lab submit typed run ref' 'cab-lab' @('work','done','w-e2e-lab','--result-ref',('run:' + $runId))
    Ok 'main accept lab work' 'cab-main' @('work','accept','w-e2e-lab','--rationale','typed run result accepted')

    # Main closes goals and checks dependency readiness/remap.
    Ok 'main close e2e goal' 'cab-main' @('goal','done','g-e2e')
    Ok 'main child goal now unblocked' 'cab-main' @('goal','done','g-e2e-child')
    if ((Out 'cab-main' @('health')) -notmatch '"schema_version"\s*:\s*21') { throw 'schema version not 21 in E2E DB' }
    $checks++
    foreach ($cab in @('cab-main','cab-math','cab-lit','cab-lab')) {
        $bundleResult = Raw @('context-bundle','--cabinet',$cab,'--token-budget','100000')
        if ($bundleResult.code -ne 0) { throw "context bundle failed for ${cab}: $($bundleResult.output)" }
        $bundle = $bundleResult.output
        if ($bundle -notmatch 'Run all roles end-to-end' -or $bundle -notmatch 'w-e2e-math') { throw "context bundle missing shared memory for ${cab}: $bundle" }
        $checks++
    }
    if ((Raw @('event','verify')).code -ne 0) { throw 'event verify failed' }
    $checks++
    if ((Raw @('event','validate')).code -ne 0) { throw 'event validate failed' }
    $checks++
    $rebuild = Join-Path $root 'rebuild.db'
    $rb = Raw @('event','rebuild','--to',$rebuild,'--cabinet','cab-main')
    if ($rb.code -ne 0 -or $rb.output -notmatch '"object_link_mismatch"\s*:\s*false') { throw "event rebuild failed: $($rb.output)" }
    $checks++
    Write-Output "PASS: $checks role E2E checks"
    exit 0
}
finally {
    $env:MZF_ACTOR = $oldActor
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue }
}
