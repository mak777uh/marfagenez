[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$project = Join-Path $RepoRoot 'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj'
$build = & dotnet build $project -c Release --nologo 2>&1
if ($LASTEXITCODE -ne 0) { throw "Workbench build failed: $($build -join [Environment]::NewLine)" }
$exe = Join-Path $RepoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
$root = Join-Path ([IO.Path]::GetTempPath()) ('marfagenez-provider-live-' + [guid]::NewGuid().ToString('N'))
$oldActor = $env:MZF_ACTOR
$env:MZF_ACTOR = $null
try {
    New-Item -ItemType Directory -Path $root | Out-Null
    $db = Join-Path $root 'live.db'
    $null = & $exe init --db $db
    if ($LASTEXITCODE -ne 0) { throw 'live smoke init failed' }
    $none = & $exe cabinet create Literature --role literature --id cab-lit --system --db $db
    if ($LASTEXITCODE -ne 0) { throw 'live smoke cabinet create failed' }
    $targets = @(
        @{ Provider = 'openalex'; Id = 'W2741809807' },
        @{ Provider = 'crossref'; Id = '10.1007/s11538-006-9130-8' },
        @{ Provider = 'arxiv'; Id = '0704.0001' },
        @{ Provider = 'datacite'; Id = '10.5281/zenodo.3727209' }
    )
    foreach ($target in $targets) {
        $provider = $target.Provider
        $id = $target.Id
        $out = & $exe sci provider fetch ("live-" + $provider) --provider $provider --id $id --timeout-seconds 20 --cabinet cab-lit --db $db
        if ($LASTEXITCODE -ne 0) { throw "live provider smoke failed: $provider exit $LASTEXITCODE" }
        $json = ($out -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop
        if ($json.source_mode -ne 'live' -or $json.http_status -ne 200) { throw "unexpected live smoke response for $provider" }
        Write-Host ("PASS live provider smoke: {0} id={1} http={2} raw_sha256={3}" -f $provider, $id, $json.http_status, $json.raw_sha256)
    }
}
finally {
    if ($null -eq $oldActor) { Remove-Item Env:MZF_ACTOR -ErrorAction SilentlyContinue } else { $env:MZF_ACTOR = $oldActor }
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue }
}
