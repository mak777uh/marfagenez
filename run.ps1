#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('verify', 'verify-full', 'doctor', 'code', 'mzf')]
    [string]$Command = 'verify',

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CommandArgs = @()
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
        foreach ($required in @('README.md', 'AGENTS.md', 'KERNEL.md', 'ARCHITECTURE-PLAN.md', 'ADR/0001-platform.md', 'ADR/0003-code-intelligence-providers.md', 'ADR/0004-owned-code-intelligence.md', 'spec/CODE-INTELLIGENCE-CONTRACT.md', 'spec/OWNED-CODE-INTELLIGENCE.md', 'evals/code-intelligence/manifest.json', 'scripts/verify-code-intelligence-fixtures.ps1', 'audits/2026-12-23-code-intelligence-donor-audit.md', 'third_party/README.md', 'third_party/COMPONENT-LEDGER.json', 'scripts/verify-code-donor-ledger.ps1', 'scripts/verify-code-intelligence-engine.ps1', 'science/README.md', 'science/experiments/EXP-001-regenerative-closure.md', 'science/experiments/EXP-002-engineering-loop-recovery-pilot.md', 'science/experiments/EXP-003-recovery-boundary-map.md', 'science/experiments/exp-003-recovery-boundary-map-v1.json', 'science/experiments/exp-001-regenerative-closure-v1.json', 'science/results/EXP-001-baseline-run-51276485034.json', 'src/Marfagenez.Science.Core/Marfagenez.Science.Core.csproj', 'src/Marfagenez.Science.Core/RegenerativeCycleModel.cs', 'src/Marfagenez.Science.Core/CycleRecoveryBound.cs', 'src/Marfagenez.Science.Core/MaterialBalanceModel.cs', 'science/experiments/EXP-004-material-conservation-ledger.md', 'science/experiments/exp-004-material-conservation-ledger-v1.json', 'tests/Marfagenez.Science.Core.Tests/Marfagenez.Science.Core.Tests.csproj', 'tests/Marfagenez.Science.Core.Tests/Program.cs', 'scripts/verify-science-core.ps1', 'spec/TASK-JOURNAL-CONTRACT.md', 'spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalRules.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalSchema.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalMigration.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalWriter.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskHostAuthority.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskDescription.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalVerifier.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskRecovery.cs', 'src/Marfagenez.Harness.Broker/BrokerTaskJournalSchema.cs',
            'spec/BROKER-MCP-GATEWAY-CONTRACT.md', 'spec/WINDOWS-APPCONTAINER-BROKER-IPC-PROBE.md', 'spec/ACP-ADAPTER-CONTRACT.md', 'spec/HARNESS-SUPERVISOR-CONTRACT.md', 'spec/NATIVE-HARNESS-CONFORMANCE.md', 'src/Marfagenez.Harness.Acp/Marfagenez.Harness.Acp.csproj', 'src/Marfagenez.Harness.Acp/Properties/AssemblyInfo.cs', 'src/Marfagenez.Harness.Host/Marfagenez.Harness.Host.csproj', 'src/Marfagenez.Harness.Host/HarnessGroupSupervisor.cs', 'src/Marfagenez.Harness.Host/BrokerBackedHarnessGroup.cs', 'src/Marfagenez.Harness.Host/BrokerNamedPipeEndpoint.cs', 'src/Marfagenez.Harness.Host/BrokerMcpJsonRpcServer.cs', 'src/Marfagenez.Harness.Host/BrokerNamedPipeRpcServer.cs', 'src/Marfagenez.Harness.Host/BrokerGatewayPipeProtocol.cs', 'src/Marfagenez.Harness.Host/BrokerMcpGatewayStager.cs', 'src/Marfagenez.Harness.Host/BrokerGatewayRpcDispatcher.cs', 'src/Marfagenez.Harness.Host/Properties/AssemblyInfo.cs', 'src/Marfagenez.Harness.McpGateway/Marfagenez.Harness.McpGateway.csproj', 'src/Marfagenez.Harness.McpGateway/BrokerGatewayPipeClient.cs', 'src/Marfagenez.Harness.McpGateway/Program.cs', 'tests/Marfagenez.Harness.McpGateway.Tests/Marfagenez.Harness.McpGateway.Tests.csproj', 'tests/Marfagenez.Harness.McpGateway.Tests/Program.cs', 'scripts/verify-harness-mcp-gateway.ps1', 'src/Marfagenez.Harness.Acp/AcpModels.cs', 'src/Marfagenez.Harness.Acp/AcpProcessSession.cs', 'src/Marfagenez.Harness.Acp/WindowsJob.cs', 'src/Marfagenez.Harness.Acp/WindowsNativeProcessLauncher.cs', 'src/Marfagenez.Harness.Acp/WindowsAppContainerRunContext.cs', 'tests/Marfagenez.Harness.Acp.Tests/Marfagenez.Harness.Acp.Tests.csproj', 'tests/Marfagenez.Harness.Acp.Tests/Program.cs', 'scripts/verify-harness-acp.ps1', 'scripts/verify-native-goose-acp.ps1',
            'harness/README.md', 'harness/registry.json', 'harness/registry.schema.json', 'scripts/verify-harness-registry.ps1',
            'scripts/inventory-native-harnesses.ps1', 'global.json', 'src/Marfagenez.CodeIntelligence/Marfagenez.CodeIntelligence.csproj', 'src/Marfagenez.CodeIntelligence/Program.cs', 'src/Marfagenez.CodeIntelligence/Models.cs', 'src/Marfagenez.CodeIntelligence/WindowsFileGuard.cs', 'src/Marfagenez.CodeIntelligence/WorkspaceScanner.cs', 'src/Marfagenez.CodeIntelligence/CodeIndexStore.cs', 'src/Marfagenez.CodeIntelligence/CSharpIndexer.cs', 'src/Marfagenez.CodeIntelligence/CodeIndexMcpServer.cs', 'tests/Marfagenez.CodeIntelligence.Tests/Marfagenez.CodeIntelligence.Tests.csproj', 'tests/Marfagenez.CodeIntelligence.Tests/Program.cs', 'src/Marfagenez.CodeIntelligence/packages.lock.json', 'tests/Marfagenez.CodeIntelligence.Tests/packages.lock.json', 'src/Marfagenez.Harness.Broker/Marfagenez.Harness.Broker.csproj', 'src/Marfagenez.Harness.Broker/BrokerAuthorization.cs', 'src/Marfagenez.Harness.Broker/BrokerWireCodec.cs', 'src/Marfagenez.Harness.Broker/BrokerIdempotencyLedger.cs', 'src/Marfagenez.Harness.Broker/BrokerRunAuthorityStore.cs', 'src/Marfagenez.Harness.Broker/BrokerRunLifecycleAudit.cs', 'src/Marfagenez.Harness.Broker/BrokerOutbox.cs', 'src/Marfagenez.Harness.Broker/BrokerOutboxAudit.cs', 'src/Marfagenez.Harness.Broker/BrokerOutboxDispatchJournal.cs', 'src/Marfagenez.Harness.Broker/BrokerEvidenceSnapshotCatalog.cs', 'src/Marfagenez.Harness.Broker/BrokerEvidenceSnapshotStore.cs', 'src/Marfagenez.Harness.Broker/BrokerArtifactQuarantine.cs', 'src/Marfagenez.Harness.Broker/BrokerArtifactQuarantineStore.cs', 'src/Marfagenez.Harness.Broker/WindowsRelativeOpenProbe.cs', 'spec/ARTIFACT-QUARANTINE-CONTRACT.md', 'spec/WINDOWS-HANDLE-ARTIFACT-STORE-DESIGN.md', 'spec/WINDOWS-HARNESS-ISOLATION-DESIGN.md', 'spec/WINDOWS-APPCONTAINER-PROBE.md', 'spec/WINDOWS-APPCONTAINER-NETWORK-PROBE-DESIGN.md', 'spec/WINDOWS-JOB-TREE-LIFECYCLE-PROBE.md', 'src/Marfagenez.WindowsIsolation.Probe/Marfagenez.WindowsIsolation.Probe.csproj', 'src/Marfagenez.WindowsIsolation.Probe/Program.cs', 'src/Marfagenez.WindowsIsolation.Probe/WorkspaceAclProbe.cs', 'src/Marfagenez.WindowsIsolation.Probe/AppContainerPipeProbe.cs', 'src/Marfagenez.WindowsIsolation.Probe/JobTreeProbe.cs', 'scripts/verify-windows-isolation-probe.ps1', 'src/Marfagenez.Harness.Broker/BrokerResponseCodec.cs', 'src/Marfagenez.Harness.Broker/Properties/AssemblyInfo.cs', 'src/Marfagenez.Harness.Broker/packages.lock.json', 'tests/Marfagenez.Harness.Broker.Tests/Marfagenez.Harness.Broker.Tests.csproj', 'tests/Marfagenez.Harness.Broker.Tests/Program.cs', 'tests/Marfagenez.Harness.Broker.Tests/packages.lock.json', 'scripts/verify-harness-broker.ps1')) {
            Assert-Condition (Test-Path -LiteralPath (Join-Path $repoRoot $required) -PathType Leaf) "Required project file exists: $required"
        }
        foreach ($requiredWorkbench in @(
            'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj',
            'src/Marfagenez.Workbench/Program.cs',
            'tests/Marfagenez.Workbench.Tests/Marfagenez.Workbench.Tests.csproj',
            'tests/Marfagenez.Workbench.Tests/Program.cs',
            'tests/Marfagenez.RoleScenarios/Marfagenez.RoleScenarios.csproj',
            'tests/Marfagenez.RoleScenarios/Program.cs',
            'tests/Marfagenez.Stress/Marfagenez.Stress.csproj',
            'tests/Marfagenez.Stress/Program.cs',
            'scripts/verify-workbench.ps1',
            'scripts/verify-hardened.ps1',
            'spec/WORKBENCH-V0-CONTRACT.md',
            'spec/MATHGRAPH-V0.md',
            'spec/PUBLICATION-EVIDENCE-GRAPH-V0.md',
            'spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md',
            'spec/UNIVERSAL-HARNESS-ADAPTER.md',
            'spec/GATE-P1-SCIENCE-STATUS.md')) {
            Assert-Condition (Test-Path -LiteralPath (Join-Path $repoRoot $requiredWorkbench) -PathType Leaf) "Required Workbench file exists: $requiredWorkbench"
        }
        & (Join-Path $repoRoot 'scripts/verify-environment-manifest.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Environment manifest freshness and pinned toolchain contract passed.'
    & (Join-Path $repoRoot 'scripts/verify-workbench.ps1') -RepoRoot $repoRoot
    Assert-Condition ($?) 'Workbench and role-scenario tests passed.'
    & (Join-Path $repoRoot 'scripts/verify-lean-knowledge.ps1') -RepoRoot $repoRoot
    Assert-Condition ($?) 'Lean knowledge proof libraries and axiom guard passed.'
        & (Join-Path $repoRoot 'scripts/verify-harness-broker.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Task-scoped broker authorization/journal tests passed.'
        & (Join-Path $repoRoot 'scripts/verify-harness-mcp-gateway.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Broker MCP gateway tests passed.'
        & (Join-Path $repoRoot 'scripts/verify-harness-acp.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'First-party ACP v1 process transport tests passed.'
        & (Join-Path $repoRoot 'scripts/verify-code-intelligence-fixtures.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Open code-intelligence fixture corpus and SHA-256 pins are valid.'
        & (Join-Path $repoRoot 'scripts/verify-code-donor-ledger.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'Pinned code-intelligence donor sources and source-intake policy are valid.'

        $harnessInventoryScript = Join-Path $repoRoot 'scripts/inventory-native-harnesses.ps1'
        $harnessInventoryLines = & $harnessInventoryScript
        $harnessInventoryText = $harnessInventoryLines -join [Environment]::NewLine
        try {
            $harnessInventory = $harnessInventoryText | ConvertFrom-Json -ErrorAction Stop
        }
        catch {
            throw "Native harness inventory did not return valid JSON: $($_.Exception.Message)"
        }
        Assert-Condition ($harnessInventory.SchemaVersion -eq 1) 'Native harness H0 inventory emits schema version 1.'
        $expectedHarnessIds = @('codex', 'deepseek-harness', 'antigravity-cli', 'goose', 'opencode', 'gemini-cli', 'claude-code')
        $actualHarnessIds = @($harnessInventory.Candidates | ForEach-Object { $_.Id })
        foreach ($expectedHarnessId in $expectedHarnessIds) {
            Assert-Condition ($actualHarnessIds -contains $expectedHarnessId) "Native harness inventory includes candidate: $expectedHarnessId"
        }
        Assert-Condition (@($actualHarnessIds | Select-Object -Unique).Count -eq $expectedHarnessIds.Count) 'Native harness candidate IDs are unique.'
        Assert-Condition (-not $harnessInventory.Collection.VersionCommandsExecuted -and
                         -not $harnessInventory.Collection.HarnessExecutablesLaunched -and
                         -not $harnessInventory.Collection.ConfigurationFilesRead -and
                         -not $harnessInventory.Collection.CredentialStoresRead -and
                         -not $harnessInventory.Collection.NativeSessionStoresRead -and
                         -not $harnessInventory.Collection.NetworkAccessPerformed -and
                         -not $harnessInventory.Collection.SoftwareInstalledOrUpdated -and
                         -not $harnessInventory.Collection.MachineStateChanged) 'Native harness H0 discovery is read-only and performs no execution, credential/config access or network activity.'
        Assert-Condition ($harnessInventoryText -notmatch '(?i)"(password|access_token|refresh_token|client_secret|private_key|api_key)"\s*:') 'Native harness H0 report schema contains no credential-value fields.'

        $harnessRegistryVerifier = Join-Path $repoRoot 'scripts/verify-harness-registry.ps1'
        & $harnessRegistryVerifier -RepoRoot $repoRoot -Inventory $harnessInventory
        Assert-Condition ($?) 'Native harness registry and fail-closed approval invariants passed.'

        $harnessInventoryOutputPath = Join-Path $repoRoot (".harness-inventory-output-test-$PID.json")
        try {
            if (Test-Path -LiteralPath $harnessInventoryOutputPath) {
                throw 'H0 inventory output-test path unexpectedly exists.'
            }
            $outputInvocation = & $harnessInventoryScript -OutputPath $harnessInventoryOutputPath
            $outputJson = ($outputInvocation -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop
            $writtenJson = Get-Content -LiteralPath $harnessInventoryOutputPath -Raw | ConvertFrom-Json -ErrorAction Stop
            Assert-Condition ($outputJson.SchemaVersion -eq 1 -and $writtenJson.SchemaVersion -eq 1) 'H0 discovery emits valid JSON to stdout and a new local report file.'

            $outputHashBeforeOverwrite = (Get-FileHash -LiteralPath $harnessInventoryOutputPath -Algorithm SHA256).Hash
            $overwriteRejected = $false
            try {
                $null = & $harnessInventoryScript -OutputPath $harnessInventoryOutputPath
            }
            catch {
                $overwriteRejected = $true
            }
            $outputHashAfterOverwrite = (Get-FileHash -LiteralPath $harnessInventoryOutputPath -Algorithm SHA256).Hash
            Assert-Condition ($overwriteRejected -and $outputHashBeforeOverwrite -eq $outputHashAfterOverwrite) 'H0 report output refuses overwrite and preserves existing file bytes.'

            $uncOutputRejected = $false
            try {
                $null = & $harnessInventoryScript -OutputPath '\\127.0.0.1\share\harness-inventory.json'
            }
            catch {
                $uncOutputRejected = $true
            }
            Assert-Condition $uncOutputRejected 'H0 report output rejects UNC paths before any network access.'
        }
        finally {
            if (Test-Path -LiteralPath $harnessInventoryOutputPath) {
                Remove-Item -LiteralPath $harnessInventoryOutputPath -Force -ErrorAction SilentlyContinue
            }
        }
        Write-Host '[SKIP] Hardened security/ACP/AppContainer checks are optional per DEC-0006; run scripts/verify-hardened.ps1.'
        & (Join-Path $repoRoot 'scripts/verify-code-intelligence-engine.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'First-party code-intelligence snapshot tests passed.'
        & (Join-Path $repoRoot 'scripts/verify-science-core.ps1') -RepoRoot $repoRoot
        Assert-Condition ($?) 'EXP-001 deterministic regenerative-closure model and analytic recovery tests passed.'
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
    'verify-full' {
        $verifyRunner = Join-Path $repoRoot 'run.ps1'
        & $verifyRunner verify
        if (-not $?) { throw 'Fast verify failed.' }
        $bundle = Join-Path ([IO.Path]::GetTempPath()) ('mzf-proof-full-' + [guid]::NewGuid().ToString('N'))
        try {
            & (Join-Path $repoRoot 'scripts/verify-proof-checker.ps1') -RepoRoot $repoRoot -ExportDir $bundle
            if (-not $?) { throw 'Real Lean proof export failed.' }
            & (Join-Path $repoRoot 'scripts/verify-proof-artifact-replay.ps1') -RepoRoot $repoRoot -BundleDir $bundle
            if (-not $?) { throw 'Real Lean proof replay failed.' }
            & (Join-Path $repoRoot 'scripts/smoke-mathlib-proof.ps1') -RepoRoot $repoRoot -Target all
            if (-not $?) { throw 'Mathlib pilot verification failed.' }
            Write-Host '[PASS] verify-full: fast verify + real Lean export/replay + Mathlib pilot smoke.'
        }
        finally {
            if (Test-Path -LiteralPath $bundle) { Remove-Item -LiteralPath $bundle -Recurse -Force -ErrorAction SilentlyContinue }
        }
    }
    'code' {
        if (@($CommandArgs).Count -eq 0) { throw 'Use: pwsh ./run.ps1 code inventory --workspace <absolute-local-workspace>' }
        $codeProject = Join-Path $repoRoot 'src/Marfagenez.CodeIntelligence/Marfagenez.CodeIntelligence.csproj'
        $codeExe = Join-Path $repoRoot 'src/Marfagenez.CodeIntelligence/bin/Release/net10.0/win-x64/Marfagenez.CodeIntelligence.exe'
        $buildOutput = & dotnet build $codeProject --configuration Release --nologo 2>&1
        if ($LASTEXITCODE -ne 0) {
            $buildOutput | Out-Host
            throw "Code-intelligence build failed with exit code $LASTEXITCODE"
        }
        # Direct executable passthrough keeps JSON-RPC stdio unbuffered and clean.
        & $codeExe @CommandArgs
        exit $LASTEXITCODE
    }
    'mzf' {
        $mzfProject = Join-Path $repoRoot 'src/Marfagenez.Workbench/Marfagenez.Workbench.csproj'
        $mzfExe = Join-Path $repoRoot 'src/Marfagenez.Workbench/bin/Release/net10.0/win-x64/Marfagenez.Workbench.exe'
        # Always run the incremental build so a source edit or pull cannot leave
        # the operator on a stale Workbench binary.
        $buildOutput = & dotnet build $mzfProject --configuration Release --nologo 2>&1
        if ($LASTEXITCODE -ne 0) {
            $buildOutput | Out-Host
            throw "Workbench build failed with exit code $LASTEXITCODE"
        }
        & $mzfExe @CommandArgs
        exit $LASTEXITCODE
    }
    'doctor' {
        $os = Get-CimInstance -ClassName Win32_OperatingSystem
        Assert-Condition ($os.Caption -match 'Windows 11') 'Host operating system is Windows 11.'
        Assert-Condition ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString() -eq 'X64') 'Host architecture is x64.'
        $sdks = & dotnet --list-sdks 2>&1
        Assert-Condition (($LASTEXITCODE -eq 0) -and (($sdks -join "`n") -match '(?m)^10\.')) '.NET 10 SDK is installed.'
        $python = Get-Command python -ErrorAction SilentlyContinue
        $pythonVersion = if ($null -ne $python) { (& python --version 2>&1 | Out-String).Trim() } else { '' }
        if ($pythonVersion -match 'Python 3\.14') {
            Write-Host '[PASS] CPython 3.14 is available.'
        }
        else {
            Write-Warning "CPython 3.14 is not active (found: '$pythonVersion'). No active Python worker requires it yet; install before the first Python-worker task."
        }
        $dataRoot = if (-not [string]::IsNullOrWhiteSpace($env:MARFAGENEZ_HOME)) { $env:MARFAGENEZ_HOME } else { 'C:\MarfagenezData' }
        Assert-Condition (Test-Path -LiteralPath $dataRoot -PathType Container) "Local data root exists: $dataRoot"
        $dataDrive = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $dataRoot).Path))
        $driveFormat = $dataDrive.DriveFormat
        Assert-Condition ($driveFormat -eq 'NTFS') 'Local data root is on NTFS.'
        $probeFile = Join-Path $dataRoot ('.doctor-write-probe-' + [guid]::NewGuid().ToString('N'))
        try {
            Set-Content -LiteralPath $probeFile -Value 'doctor' -NoNewline -Encoding ascii
            Assert-Condition (Test-Path -LiteralPath $probeFile -PathType Leaf) 'Local data root is writable.'
        }
        finally {
            if (Test-Path -LiteralPath $probeFile) { Remove-Item -LiteralPath $probeFile -Force -ErrorAction SilentlyContinue }
        }
        $freeGb = [math]::Round($dataDrive.AvailableFreeSpace / 1GB, 2)
        Assert-Condition ($freeGb -gt 1) "Local data drive has at least 1 GiB free ($freeGb GiB)."
        $leanPinDir = Join-Path $HOME '.elan\toolchains\leanprover--lean4---v4.35.0'
        if (Test-Path -LiteralPath $leanPinDir -PathType Container) { Write-Host '[PASS] Pinned Lean 4.35.0 toolchain is installed in elan.' }
        else { Write-Host '[INFO] Pinned Lean 4.35.0 toolchain is not installed; fast verify does not require it, verify-full does.' }
        Write-Host 'Windows 11 local environment preflight passed.'
        exit 0
    }
}
