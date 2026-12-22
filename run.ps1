#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('verify', 'doctor')]
    [string]$Command = 'verify'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repoRoot = $PSScriptRoot

function Assert-Condition {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
    Write-Host "[PASS] $Message"
}

function Invoke-GitText {
    param([string[]]$Arguments)
    $output = & git -C $repoRoot @Arguments 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw "git $($Arguments -join ' ') failed: $output" }
    return $output.Trim()
}

if (-not $IsWindows) { throw 'This project is Windows-only. Run from PowerShell 7 on Windows 11.' }

$manifestPath = Join-Path $repoRoot 'environment-manifest.json'
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw 'environment-manifest.json is missing.' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json

switch ($Command) {
    'verify' {
        Assert-Condition ($manifest.platform.mode -eq 'windows_only') 'Platform mode is Windows-only.'
        Assert-Condition ($manifest.archive.immutable -eq $true) 'Archive is declared immutable.'
        Assert-Condition (Test-Path -LiteralPath (Join-Path $repoRoot 'marfagenez1') -PathType Container) 'Historical archive directory exists.'
        $actualTree = Invoke-GitText -Arguments @('rev-parse', 'HEAD:marfagenez1')
        Assert-Condition ($actualTree -eq $manifest.archive.tree_sha) 'Historical archive commit tree SHA is unchanged.'
        $archiveStatus = Invoke-GitText -Arguments @('status', '--porcelain=v1', '--untracked-files=all', '--ignored=matching', '--', 'marfagenez1')
        Assert-Condition ([string]::IsNullOrWhiteSpace($archiveStatus)) 'Archive working tree has no tracked, untracked, or ignored changes.'
        Assert-Condition (@($manifest.platform.additional_os_targets).Count -eq 0) 'No additional operating-system target is declared.'
        foreach ($required in @('README.md', 'AGENTS.md', 'KERNEL.md', 'ARCHITECTURE-PLAN.md', 'ADR/0001-platform.md', 'ADR/0003-code-intelligence-providers.md', 'spec/CODE-INTELLIGENCE-CONTRACT.md', 'evals/code-intelligence/manifest.json', 'scripts/verify-code-intelligence-fixtures.ps1', 'providers/codebase-memory-mcp.v0.13.0.profile.json')) {
            Assert-Condition (Test-Path -LiteralPath (Join-Path $repoRoot $required) -PathType Leaf) "Required project file exists: $required"
        }
        & (Join-Path $repoRoot 'scripts/verify-code-intelligence-fixtures.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Open code-intelligence fixture corpus and SHA-256 pins are valid.'

        $providerProfilePath = Join-Path $repoRoot ([string]$manifest.code_intelligence.provider_profile)
        Assert-Condition (Test-Path -LiteralPath $providerProfilePath -PathType Leaf) 'Pinned code-intelligence provider profile exists.'
        $providerProfile = Get-Content -LiteralPath $providerProfilePath -Raw -Encoding utf8 | ConvertFrom-Json
        Assert-Condition ($providerProfile.provider_version -eq '0.13.0') 'Code-intelligence provider version is explicitly pinned.'
        Assert-Condition ($providerProfile.status -eq 'pinned_candidate_disabled') 'Code-intelligence provider profile remains disabled.'
        Assert-Condition ($providerProfile.adopted -eq $false -and $providerProfile.default_enabled -eq $false) 'Provider is not an adopted/default runtime dependency.'
        Assert-Condition ($providerProfile.mcp.broker_policy.raw_provider_endpoint_exposed_to_harness -eq $false) 'Harnesses do not receive the raw provider MCP endpoint.'
        Assert-Condition ($providerProfile.mcp.broker_policy.fixed_project_injected_by_broker -eq $true -and $providerProfile.mcp.broker_policy.caller_may_choose_project -eq $false) 'Provider broker pins one assigned project.'

        $expectedProviderTools = @('search_graph', 'trace_path', 'get_file_outline', 'get_code_snippet', 'get_architecture', 'index_status', 'check_index_coverage')
        $actualProviderTools = @($providerProfile.mcp.broker_policy.allowlist | ForEach-Object { [string]$_.provider_tool })
        $providerToolDiff = @(Compare-Object -ReferenceObject $expectedProviderTools -DifferenceObject $actualProviderTools)
        Assert-Condition (($providerToolDiff.Count -eq 0) -and ($actualProviderTools.Count -eq $expectedProviderTools.Count)) 'Provider broker allowlist matches the exact reviewed read-only tool set.'
        $expectedDeniedTools = @('list_projects', 'index_repository', 'delete_project', 'manage_adr', 'ingest_traces', 'query_graph', 'compare_graphs', 'get_graph_schema', 'search_code', 'detect_changes')
        $actualDeniedTools = @($providerProfile.mcp.broker_policy.denied_tools | ForEach-Object { [string]$_ })
        $deniedToolDiff = @(Compare-Object -ReferenceObject $expectedDeniedTools -DifferenceObject $actualDeniedTools)
        Assert-Condition (($deniedToolDiff.Count -eq 0) -and ($actualDeniedTools.Count -eq $expectedDeniedTools.Count)) 'Unscoped, mutating and unreviewed provider tools are explicitly denied.'
        foreach ($tool in @($providerProfile.mcp.broker_policy.allowlist)) {
            Assert-Condition (@($tool.required_provider_arguments) -contains 'project') "Provider tool is project-scoped: $($tool.provider_tool)"
            Assert-Condition (@($tool.broker_injects) -contains 'project') "Broker injects project identity: $($tool.provider_tool)"
        }
        Assert-Condition ($providerProfile.runtime.environment.CBM_ALLOWED_ROOT -like '*assigned disposable workspace*') 'Provider target-path policy is restricted to the assigned disposable workspace.'
        Assert-Condition ($providerProfile.runtime.isolated_cache_configuration.auto_index -eq $false -and $providerProfile.runtime.isolated_cache_configuration.auto_watch -eq $false -and $providerProfile.runtime.isolated_cache_configuration.watcher_enabled -eq $false) 'Provider automatic indexing and watchers are disabled by default.'
        Assert-Condition ($providerProfile.runtime.egress.default_policy -eq 'deny') 'Provider outbound network is denied by default.'
        $providerArtifactSha = [string]$providerProfile.artifact.sha256
        Assert-Condition ($providerArtifactSha.Length -eq 64) 'Pinned Windows artifact SHA-256 has 64 hexadecimal characters.'
        Assert-Condition ($providerArtifactSha -notmatch '[^0-9a-f]') 'Pinned Windows artifact SHA-256 contains only lowercase hexadecimal characters.'
        Assert-Condition ($providerArtifactSha -eq [string]$manifest.code_intelligence.candidate_artifact_sha256) 'Provider profile artifact digest matches the environment manifest.'
        Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $repoRoot 'run.sh'))) 'No legacy shell entrypoint exists at the active root.'
        $workflowRoot = Join-Path $repoRoot '.github/workflows'
        $workflowFiles = @(Get-ChildItem -LiteralPath $workflowRoot -File -Recurse | Where-Object { $_.Extension -in @('.yml', '.yaml') })
        Assert-Condition ($workflowFiles.Count -gt 0) 'At least one active GitHub Actions workflow exists.'
        $hasWindowsRunner = $false
        foreach ($workflowFile in $workflowFiles) {
            $workflow = Get-Content -LiteralPath $workflowFile.FullName -Raw
            $runnerLines = @($workflow -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_.StartsWith('runs-on:') })
            Assert-Condition ($runnerLines.Count -gt 0) "Workflow declares a runner: $($workflowFile.Name)"
            foreach ($runnerLine in $runnerLines) {
                $runnerName = $runnerLine.Substring('runs-on:'.Length).Trim()
                Assert-Condition ($runnerName -eq 'windows-latest') "Workflow runner is Windows-only: $($workflowFile.Name)"
                $hasWindowsRunner = $true
            }
        }
        Assert-Condition $hasWindowsRunner 'At least one Windows runner is configured.'
        Write-Host 'Windows-native repository contract verified.'
    }
    'doctor' {
        $os = Get-CimInstance -ClassName Win32_OperatingSystem
        Assert-Condition ($os.Caption -match 'Windows 11') 'Host operating system is Windows 11.'
        Assert-Condition ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString() -eq 'X64') 'Host architecture is x64.'
        $sdks = & dotnet --list-sdks 2>&1
        Assert-Condition (($LASTEXITCODE -eq 0) -and (($sdks -join "`n") -match '(?m)^10\.')) '.NET 10 SDK is installed.'
        $python = Get-Command python -ErrorAction SilentlyContinue
        Assert-Condition ($null -ne $python) 'Python command is available.'
        $pythonVersion = & python --version 2>&1 | Out-String
        Assert-Condition (($LASTEXITCODE -eq 0) -and ($pythonVersion -match 'Python 3\.14')) 'CPython 3.14 is available.'
        $lean = Get-Command lean -ErrorAction SilentlyContinue
        if ($null -ne $lean) { Write-Host '[INFO] Lean command found; exact toolchain pin is checked by the formal project.' }
        else { Write-Host '[INFO] Lean is not required by the P0 baseline; install before the formal-math milestone.' }
        Write-Host 'Windows 11 local environment preflight passed.'
    }
}
) 'Pinned Windows artifact has a SHA-256 digest.'
        Assert-Condition ($providerProfile.artifact.sha256 -eq $manifest.code_intelligence.candidate_artifact_sha256) 'Provider profile artifact digest matches the environment manifest.'
        Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $repoRoot 'run.sh'))) 'No legacy shell entrypoint exists at the active root.'
        $workflowRoot = Join-Path $repoRoot '.github/workflows'
        $workflowFiles = @(Get-ChildItem -LiteralPath $workflowRoot -File -Recurse | Where-Object { $_.Extension -in @('.yml', '.yaml') })
        Assert-Condition ($workflowFiles.Count -gt 0) 'At least one active GitHub Actions workflow exists.'
        $hasWindowsRunner = $false
        foreach ($workflowFile in $workflowFiles) {
            $workflow = Get-Content -LiteralPath $workflowFile.FullName -Raw
            $runnerLines = @($workflow -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_.StartsWith('runs-on:') })
            Assert-Condition ($runnerLines.Count -gt 0) "Workflow declares a runner: $($workflowFile.Name)"
            foreach ($runnerLine in $runnerLines) {
                $runnerName = $runnerLine.Substring('runs-on:'.Length).Trim()
                Assert-Condition ($runnerName -eq 'windows-latest') "Workflow runner is Windows-only: $($workflowFile.Name)"
                $hasWindowsRunner = $true
            }
        }
        Assert-Condition $hasWindowsRunner 'At least one Windows runner is configured.'
        Write-Host 'Windows-native repository contract verified.'
    }
    'doctor' {
        $os = Get-CimInstance -ClassName Win32_OperatingSystem
        Assert-Condition ($os.Caption -match 'Windows 11') 'Host operating system is Windows 11.'
        Assert-Condition ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString() -eq 'X64') 'Host architecture is x64.'
        $sdks = & dotnet --list-sdks 2>&1
        Assert-Condition (($LASTEXITCODE -eq 0) -and (($sdks -join "`n") -match '(?m)^10\.')) '.NET 10 SDK is installed.'
        $python = Get-Command python -ErrorAction SilentlyContinue
        Assert-Condition ($null -ne $python) 'Python command is available.'
        $pythonVersion = & python --version 2>&1 | Out-String
        Assert-Condition (($LASTEXITCODE -eq 0) -and ($pythonVersion -match 'Python 3\.14')) 'CPython 3.14 is available.'
        $lean = Get-Command lean -ErrorAction SilentlyContinue
        if ($null -ne $lean) { Write-Host '[INFO] Lean command found; exact toolchain pin is checked by the formal project.' }
        else { Write-Host '[INFO] Lean is not required by the P0 baseline; install before the formal-math milestone.' }
        Write-Host 'Windows 11 local environment preflight passed.'
    }
}
