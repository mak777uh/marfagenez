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
        foreach ($required in @('README.md', 'AGENTS.md', 'KERNEL.md', 'ARCHITECTURE-PLAN.md', 'ADR/0001-platform.md')) {
            Assert-Condition (Test-Path -LiteralPath (Join-Path $repoRoot $required) -PathType Leaf) "Required project file exists: $required"
        }
        Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $repoRoot 'run.sh'))) 'No legacy shell entrypoint exists at the active root.'
        $workflowRoot = Join-Path $repoRoot '.github/workflows'
        $workflowFiles = @(Get-ChildItem -LiteralPath $workflowRoot -File -Recurse | Where-Object { $_.Extension -in @('.yml', '.yaml') })
        Assert-Condition ($workflowFiles.Count -gt 0) 'At least one active GitHub Actions workflow exists.'
        $hasWindowsRunner = $false
        foreach ($workflowFile in $workflowFiles) {
            $workflow = Get-Content -LiteralPath $workflowFile.FullName -Raw
            if ($workflow -match '(?im)^\s*runs-on:\s*windows-latest\s*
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
) { $hasWindowsRunner = $true }
            $nonWindowsRunner = $workflow -match '(?im)^\s*runs-on:\s*(?!windows-latest\s*$).+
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

            Assert-Condition (-not $nonWindowsRunner) "Workflow uses only windows-latest: $($workflowFile.Name)"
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
