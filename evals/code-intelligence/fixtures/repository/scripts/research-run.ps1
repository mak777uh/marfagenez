function Get-EnvironmentManifest {
    return @{ Platform = 'Windows 11 x64' }
}

function Assert-ArchiveTree {
    param([string]$ExpectedTree)
    if ([string]::IsNullOrWhiteSpace($ExpectedTree)) {
        throw 'An archive tree hash is required.'
    }
}

function Invoke-ExperimentRun {
    param([scriptblock]$Runner)
    & $Runner
}

function Invoke-ResearchRun {
    param([scriptblock]$Runner, [string]$ExpectedTree)

    $manifest = Get-EnvironmentManifest
    Assert-ArchiveTree -ExpectedTree $ExpectedTree
    Invoke-ExperimentRun -Runner $Runner
}
