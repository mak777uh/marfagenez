[CmdletBinding()]
param(
    [string]$OutputPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# H0 discovery only. This script never launches a harness, reads its configuration,
# accesses credential/session stores, installs software, or changes machine state.
$maximumHashBytes = 512MB

$candidates = @(
    [pscustomobject]@{ Id = 'codex'; DisplayName = 'OpenAI Codex'; Commands = @('codex'); RegistryPattern = '(?i)\bcodex\b' },
    [pscustomobject]@{ Id = 'deepseek-harness'; DisplayName = 'DeepSeek Harness'; Commands = @('dsh', 'deepseek-harness'); RegistryPattern = '(?i)deepseek\s+harness|\bdeepseek\s+agent\b' },
    [pscustomobject]@{ Id = 'antigravity-cli'; DisplayName = 'Antigravity CLI'; Commands = @('antigravity', 'agy'); RegistryPattern = '(?i)\bantigravity\b' },
    [pscustomobject]@{ Id = 'goose'; DisplayName = 'Goose'; Commands = @('goose', 'goose_windows_x86_64', 'goose_windows_arm64'); RegistryPattern = '(?i)\bgoose\b' },
    [pscustomobject]@{ Id = 'opencode'; DisplayName = 'OpenCode'; Commands = @('opencode'); RegistryPattern = '(?i)\bopencode\b' },
    [pscustomobject]@{ Id = 'gemini-cli'; DisplayName = 'Gemini CLI'; Commands = @('gemini'); RegistryPattern = '(?i)gemini\s+cli|google\s+gemini' },
    [pscustomobject]@{ Id = 'claude-code'; DisplayName = 'Claude Code'; Commands = @('claude'); RegistryPattern = '(?i)claude\s+code' }
)

function Test-LocalFixedDirectory {
    param([string]$Path)

    if ([string]::IsNullOrWhiteSpace($Path) -or
        -not [System.IO.Path]::IsPathFullyQualified($Path) -or
        $Path.StartsWith('\\', [StringComparison]::OrdinalIgnoreCase)) {
        return $false
    }

    $fullPath = [System.IO.Path]::GetFullPath($Path)
    $root = [System.IO.Path]::GetPathRoot($fullPath)
    if ([string]::IsNullOrWhiteSpace($root) -or $root -notmatch '^[A-Za-z]:\\$') {
        return $false
    }

    try {
        $drive = [System.IO.DriveInfo]::new($root)
        if ($drive.DriveType -ne [System.IO.DriveType]::Fixed) {
            return $false
        }

        $current = [System.IO.DirectoryInfo]::new($fullPath)
        while ($null -ne $current) {
            $attributes = [System.IO.File]::GetAttributes($current.FullName)
            if (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
                ($attributes -band [System.IO.FileAttributes]::Directory) -eq 0) {
                return $false
            }

            if ([string]::Equals($current.FullName.TrimEnd('\'), $root.TrimEnd('\'), [StringComparison]::OrdinalIgnoreCase)) {
                return $true
            }

            $current = $current.Parent
        }
    }
    catch {
        return $false
    }

    return $false
}

function Test-LocalFixedFile {
    param([string]$Path)

    if ([string]::IsNullOrWhiteSpace($Path) -or
        -not [System.IO.Path]::IsPathFullyQualified($Path)) {
        return $false
    }

    $fullPath = [System.IO.Path]::GetFullPath($Path)
    $parent = [System.IO.Path]::GetDirectoryName($fullPath)
    if (-not (Test-LocalFixedDirectory -Path $parent)) {
        return $false
    }

    try {
        $attributes = [System.IO.File]::GetAttributes($fullPath)
        return (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -eq 0) -and
               (($attributes -band [System.IO.FileAttributes]::Directory) -eq 0)
    }
    catch {
        return $false
    }
}

function Get-ExecutableEvidence {
    param(
        [Parameter(Mandatory)]
        [string]$CommandName,
        [string]$Path
    )

    $record = [ordered]@{
        CommandName = $CommandName
        CommandType = 'PATH_FILE'
        Path = $Path
        FileLength = $null
        FileVersion = $null
        ProductVersion = $null
        Sha256 = $null
        HashState = 'NOT_CHECKED'
        IsReparsePoint = $null
    }

    if ([string]::IsNullOrWhiteSpace($Path)) {
        $record.HashState = 'PATH_UNAVAILABLE'
        return [pscustomobject]$record
    }

    if (-not (Test-LocalFixedFile -Path $Path)) {
        $record.HashState = 'SKIPPED_NONLOCAL_REPARSE_OR_MISSING_PATH'
        return [pscustomobject]$record
    }

    $path = [System.IO.Path]::GetFullPath($Path)

    try {
        $attributes = [System.IO.File]::GetAttributes($path)
        $isReparsePoint = ($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0
        $record.IsReparsePoint = $isReparsePoint
        $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
        $record.FileLength = [long]$item.Length

        if ($isReparsePoint) {
            $record.HashState = 'SKIPPED_REPARSE_POINT'
            return [pscustomobject]$record
        }

        if ($item.Length -le $maximumHashBytes) {
            try {
                $record.Sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
                $record.HashState = 'HASHED'
            }
            catch {
                $record.HashState = 'HASH_ERROR'
            }
        }
        else {
            $record.HashState = 'SKIPPED_FILE_TOO_LARGE'
        }

        $extension = [System.IO.Path]::GetExtension($path)
        if ($extension -in @('.exe', '.dll')) {
            try {
                $version = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($path)
                $record.FileVersion = $version.FileVersion
                $record.ProductVersion = $version.ProductVersion
            }
            catch {
                # Version metadata is advisory and does not change discovery status.
            }
        }

        # Trust-chain and revocation evaluation is intentionally not performed here.
    }
    catch {
        $record.HashState = 'METADATA_ERROR'
    }

    return [pscustomobject]$record
}

function Get-OptionalPropertyValue {
    param(
        [Parameter(Mandatory)]
        [object]$InputObject,
        [Parameter(Mandatory)]
        [string]$PropertyName
    )

    $property = $InputObject.PSObject.Properties[$PropertyName]
    if ($null -eq $property) {
        return $null
    }

    return $property.Value
}

$registryLocations = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)

$registeredProducts = [System.Collections.Generic.List[object]]::new()
foreach ($registryLocation in $registryLocations) {
    $entries = @()
    try {
        $entries = @(Get-ItemProperty -Path $registryLocation -ErrorAction SilentlyContinue)
    }
    catch {
        continue
    }

    foreach ($entry in $entries) {
        $displayName = [string](Get-OptionalPropertyValue -InputObject $entry -PropertyName 'DisplayName')
        if ([string]::IsNullOrWhiteSpace($displayName)) {
            continue
        }

        foreach ($candidate in $candidates) {
            if ($displayName -match $candidate.RegistryPattern) {
                $registeredProducts.Add([pscustomobject]@{
                    CandidateId = $candidate.Id
                    DisplayName = $displayName
                    DisplayVersion = [string](Get-OptionalPropertyValue -InputObject $entry -PropertyName 'DisplayVersion')
                    Publisher = [string](Get-OptionalPropertyValue -InputObject $entry -PropertyName 'Publisher')
                    InstallLocation = [string](Get-OptionalPropertyValue -InputObject $entry -PropertyName 'InstallLocation')
                    RegistryScope = if ($registryLocation.StartsWith('HKLM:', [StringComparison]::OrdinalIgnoreCase)) { 'HKLM' } else { 'HKCU' }
                })
                break
            }
        }
    }
}

$commandExtensions = @('.exe', '.cmd', '.bat', '.com', '.ps1')
$pathDirectorySet = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$safePathDirectories = [System.Collections.Generic.List[string]]::new()
foreach ($pathEntry in ([string]$env:PATH -split [System.IO.Path]::PathSeparator)) {
    $directory = ([string]$pathEntry).Trim().Trim('"')
    if (-not [string]::IsNullOrWhiteSpace($directory) -and
        (Test-LocalFixedDirectory -Path $directory)) {
        $fullDirectory = [System.IO.Path]::GetFullPath($directory)
        if ($pathDirectorySet.Add($fullDirectory)) {
            $safePathDirectories.Add($fullDirectory)
        }
    }
}

$candidateResults = foreach ($candidate in $candidates) {
    $commandEvidence = [System.Collections.Generic.List[object]]::new()
    $seenPaths = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)

    foreach ($commandName in $candidate.Commands) {
        foreach ($pathDirectory in $safePathDirectories) {
            foreach ($extension in $commandExtensions) {
                $candidatePath = Join-Path $pathDirectory ($commandName + $extension)
                if (Test-LocalFixedFile -Path $candidatePath) {
                    $resolvedPath = [System.IO.Path]::GetFullPath($candidatePath)
                    if ($seenPaths.Add($resolvedPath)) {
                        $commandEvidence.Add((Get-ExecutableEvidence -CommandName $commandName -Path $resolvedPath))
                    }
                }
            }
        }
    }

    $candidateRegistry = @($registeredProducts | Where-Object { $_.CandidateId -eq $candidate.Id })
    [pscustomobject]@{
        Id = $candidate.Id
        DisplayName = $candidate.DisplayName
        DiscoveryAliases = @($candidate.Commands)
        PathCommands = @($commandEvidence)
        RegisteredProducts = $candidateRegistry
        DiscoveryState = if ($commandEvidence.Count -gt 0 -or $candidateRegistry.Count -gt 0) { 'CANDIDATE_PRESENT' } else { 'NOT_FOUND_BY_THIS_DISCOVERY' }
    }
}

$osVersion = [System.Environment]::OSVersion.Version
$osProductName = 'Windows'
$osDisplayVersion = $null
$osBuild = [string]$osVersion.Build
$osUbr = $null
try {
    $windowsVersionRegistry = Get-ItemProperty -LiteralPath 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion' -ErrorAction Stop
    $registeredProductName = Get-OptionalPropertyValue -InputObject $windowsVersionRegistry -PropertyName 'ProductName'
    $registeredDisplayVersion = Get-OptionalPropertyValue -InputObject $windowsVersionRegistry -PropertyName 'DisplayVersion'
    $registeredBuild = Get-OptionalPropertyValue -InputObject $windowsVersionRegistry -PropertyName 'CurrentBuildNumber'
    $registeredUbr = Get-OptionalPropertyValue -InputObject $windowsVersionRegistry -PropertyName 'UBR'
    if (-not [string]::IsNullOrWhiteSpace([string]$registeredProductName)) { $osProductName = [string]$registeredProductName }
    if (-not [string]::IsNullOrWhiteSpace([string]$registeredDisplayVersion)) { $osDisplayVersion = [string]$registeredDisplayVersion }
    if (-not [string]::IsNullOrWhiteSpace([string]$registeredBuild)) { $osBuild = [string]$registeredBuild }
    if ($null -ne $registeredUbr) { $osUbr = [string]$registeredUbr }
}
catch {
    # Runtime OS metadata remains available if this optional local registry read fails.
}

$report = [ordered]@{
    SchemaVersion = 1
    CapturedAtUtc = [DateTimeOffset]::UtcNow.ToString('O')
    Platform = [ordered]@{
        IsWindows = [System.OperatingSystem]::IsWindows()
        OSName = $osProductName
        OSVersion = $osVersion.ToString()
        OSBuild = $osBuild
        OSUpdateBuildRevision = $osUbr
        OSDisplayVersion = $osDisplayVersion
        OSArchitecture = [string][System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
        ProcessArchitecture = [string][System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture
        PowerShellVersion = $PSVersionTable.PSVersion.ToString()
        PowerShellEdition = [string]$PSVersionTable.PSEdition
    }
    Collection = [ordered]@{
        Mode = 'READ_ONLY_H0_DISCOVERY'
        VersionCommandsExecuted = $false
        HarnessExecutablesLaunched = $false
        ConfigurationFilesRead = $false
        CredentialStoresRead = $false
        NativeSessionStoresRead = $false
        NetworkAccessPerformed = $false
        SoftwareInstalledOrUpdated = $false
        MachineStateChanged = $false
        Evidence = 'local Windows version metadata from .NET and HKLM CurrentVersion, PATH command candidates from local fixed non-reparse directories, executable SHA-256/version metadata, and standard HKLM/HKCU uninstall DisplayName/DisplayVersion/Publisher/InstallLocation only.'
    }
    Candidates = @($candidateResults)
    Limitations = @(
        'Command aliases and uninstall display names are heuristic discovery hints; NOT_FOUND_BY_THIS_DISCOVERY does not prove that a harness is absent.',
        'UNC, network, non-fixed, relative and reparse-point PATH directories/files are skipped. The inventory never follows a command path through a reparse point.',
        'No harness --version command or Authenticode trust-chain/revocation evaluation was executed. File version metadata may be absent or differ from the product release version; signature trust is not established.',
        'No configuration, model/provider settings, credentials, plugin/skill manifests, session history, subagent settings or permission state were read.',
        'No transport, lifecycle, cancellation, resume, event-coverage, sandbox or capability conformance has been tested. This is only H0 installation discovery, not harness approval.'
    )
}

$json = $report | ConvertTo-Json -Depth 10
if (-not [string]::IsNullOrWhiteSpace($OutputPath)) {
    if (-not [System.IO.Path]::IsPathFullyQualified($OutputPath)) {
        throw 'OutputPath must be an absolute path.'
    }

    $fullOutputPath = [System.IO.Path]::GetFullPath($OutputPath)
    $parentDirectory = [System.IO.Path]::GetDirectoryName($fullOutputPath)
    $fileName = [System.IO.Path]::GetFileName($fullOutputPath)
    if ($fileName.Contains(':') -or -not (Test-LocalFixedDirectory -Path $parentDirectory)) {
        throw 'OutputPath must be a new file under an existing local fixed non-reparse directory.'
    }

    $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($json + [Environment]::NewLine)
    $stream = [System.IO.FileStream]::new(
        $fullOutputPath,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None)
    try {
        $stream.Write($bytes, 0, $bytes.Length)
    }
    finally {
        $stream.Dispose()
    }
}

Write-Output $json

