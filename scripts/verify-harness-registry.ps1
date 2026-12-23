#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoRoot,
    [Parameter(Mandatory = $true)]
    [object]$Inventory
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
function Assert-RegistryCheck {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "Harness registry validation failed: $Message" }
    Write-Host "[PASS] $Message"
}
$root = (Resolve-Path -LiteralPath $RepoRoot).Path
$registryPath = Join-Path $root 'harness/registry.json'
$schemaPath = Join-Path $root 'harness/registry.schema.json'
$registryRaw = Get-Content -LiteralPath $registryPath -Raw -Encoding utf8
$schemaRaw = Get-Content -LiteralPath $schemaPath -Raw -Encoding utf8
$registry = $registryRaw | ConvertFrom-Json -ErrorAction Stop
$schema = $schemaRaw | ConvertFrom-Json -ErrorAction Stop
Assert-RegistryCheck ([int]$registry.schema_version -eq 1) 'Registry schema version is supported.'
Assert-RegistryCheck ($registry.registry_id -eq 'MARFAGENEZ-NATIVE-HARNESSES') 'Registry identity is stable.'
Assert-RegistryCheck ($registry.platform -eq 'windows-11-x64') 'Registry is bound to the only supported platform.'
[System.DateTime]$dateValue = [System.DateTime]::MinValue
$dateValid = [System.DateTime]::TryParseExact([string]$registry.as_of, 'yyyy-MM-dd', [System.Globalization.CultureInfo]::InvariantCulture, [System.Globalization.DateTimeStyles]::None, [ref]$dateValue)
Assert-RegistryCheck $dateValid 'Registry research date is a valid ISO calendar date.'
Assert-RegistryCheck ($schema.'$schema' -eq 'https://json-schema.org/draft/2020-12/schema') 'Registry schema declares JSON Schema 2020-12.'
Assert-RegistryCheck ($schema.additionalProperties -eq $false) 'Registry root schema rejects undeclared fields.'
$rootProperties = @('schema_version', 'registry_id', 'as_of', 'platform', 'evidence_basis', 'candidates')
$schemaRootRequired = @($schema.required | Sort-Object)
$expectedRootRequired = @($rootProperties | Sort-Object)
Assert-RegistryCheck (($schemaRootRequired -join '|') -eq ($expectedRootRequired -join '|')) 'Registry schema requires every root field.'
$schemaDefinitions = $schema.'$defs'
Assert-RegistryCheck ($schemaDefinitions.candidate.additionalProperties -eq $false) 'Candidate schema rejects undeclared fields.'
Assert-RegistryCheck ($schemaDefinitions.transport.additionalProperties -eq $false) 'Transport schema rejects undeclared fields.'
$schemaCandidateRequired = @($schemaDefinitions.candidate.required | Sort-Object)
$expectedCandidateRequired = @('id', 'name', 'evaluation_order', 'evaluation_rationale', 'transport_candidates', 'source_urls', 'host_installation_state', 'capability_state', 'lifecycle_state', 'isolation_state', 'unattended_approval', 'security_note')
$expectedCandidateRequired = @($expectedCandidateRequired | Sort-Object)
Assert-RegistryCheck (($schemaCandidateRequired -join '|') -eq ($expectedCandidateRequired -join '|')) 'Candidate schema requires every candidate field.'
$schemaTransportRequired = @($schemaDefinitions.transport.required | Sort-Object)
$expectedTransportRequired = @('name', 'class', 'source_urls', 'notes')
$expectedTransportRequired = @($expectedTransportRequired | Sort-Object)
Assert-RegistryCheck (($schemaTransportRequired -join '|') -eq ($expectedTransportRequired -join '|')) 'Transport schema requires every transport field.'
$registryRootNames = @($registry.PSObject.Properties.Name)
foreach ($name in $rootProperties) { Assert-RegistryCheck ($registryRootNames -contains $name) "Registry root field is present: $name" }
$unknownRootProperties = @($registryRootNames | Where-Object { $_ -notin $rootProperties })
Assert-RegistryCheck ($unknownRootProperties.Count -eq 0) 'Registry contains no undeclared root properties.'
$evidenceProperties = @('audit', 'interpretation')
$evidenceNames = @($registry.evidence_basis.PSObject.Properties.Name)
foreach ($name in $evidenceProperties) { Assert-RegistryCheck ($evidenceNames -contains $name) "Evidence-basis field is present: $name" }
Assert-RegistryCheck (@($evidenceNames | Where-Object { $_ -notin $evidenceProperties }).Count -eq 0) 'Evidence basis contains no undeclared fields.'
$auditRelativePath = [string]$registry.evidence_basis.audit
Assert-RegistryCheck ($auditRelativePath -match '^audits/[A-Za-z0-9._-]+\.md$') 'Audit reference is a constrained repository-relative path.'
$auditPath = Join-Path $root $auditRelativePath
Assert-RegistryCheck (Test-Path -LiteralPath $auditPath -PathType Leaf) 'Dated source audit referenced by registry exists.'
Assert-RegistryCheck ([string]$registry.evidence_basis.interpretation -match '^.{20,}$') 'Evidence limitations are explicitly described.'
$inventoryIds = @($Inventory.Candidates | ForEach-Object { [string]$_.Id } | Sort-Object -Unique)
$candidateRows = @($registry.candidates)
$rawRegistryIds = @($candidateRows | ForEach-Object { [string]$_.id })
$registryIds = @($rawRegistryIds | Sort-Object -Unique)
Assert-RegistryCheck ($candidateRows.Count -eq 7) 'Registry contains exactly seven candidate rows.'
Assert-RegistryCheck ($registryIds.Count -eq $rawRegistryIds.Count) 'Candidate IDs contain no duplicates.'
Assert-RegistryCheck (($inventoryIds -join '|') -eq ($registryIds -join '|')) 'Registry candidate IDs exactly match the H0 discovery contract.'
$orders = @($candidateRows | ForEach-Object { [int]$_.evaluation_order } | Sort-Object -Unique)
Assert-RegistryCheck (($orders.Count -eq 7) -and (($orders -join ',') -eq '1,2,3,4,5,6,7')) 'Evaluation order is unique and contiguous; it is not a quality score.'
$candidateProperties = @('id', 'name', 'evaluation_order', 'evaluation_rationale', 'transport_candidates', 'source_urls', 'host_installation_state', 'capability_state', 'lifecycle_state', 'isolation_state', 'unattended_approval', 'security_note')
$transportProperties = @('name', 'class', 'source_urls', 'notes')
$allowedTransportClasses = @('acp_v1_stdio', 'vendor_sdk', 'native_app_server', 'native_http_api', 'cli_stream', 'native_cli')
foreach ($candidate in $candidateRows) {
    $id = [string]$candidate.id
    $candidateNames = @($candidate.PSObject.Properties.Name)
    foreach ($requiredName in $candidateProperties) { Assert-RegistryCheck ($candidateNames -contains $requiredName) "Candidate field is present: $id / $requiredName" }
    $unknownCandidateProperties = @($candidateNames | Where-Object { $_ -notin $candidateProperties })
    Assert-RegistryCheck ($unknownCandidateProperties.Count -eq 0) "Candidate has no undeclared fields: $id"
    Assert-RegistryCheck ($id -match '^[a-z0-9-]+$') "Candidate ID is well-formed: $id"
    Assert-RegistryCheck (-not [string]::IsNullOrWhiteSpace([string]$candidate.name)) "Candidate name is present: $id"
    Assert-RegistryCheck (-not [string]::IsNullOrWhiteSpace([string]$candidate.evaluation_rationale)) "Candidate evaluation rationale is explicit: $id"
    Assert-RegistryCheck ($candidate.host_installation_state -eq 'NOT_CHECKED_ON_TARGET_HOST') "Local installation is not fabricated: $id"
    Assert-RegistryCheck ($candidate.capability_state -eq 'DOCUMENTATION_REVIEWED_NOT_HOST_VERIFIED') "Documentation evidence is not promoted to host verification: $id"
    Assert-RegistryCheck ($candidate.lifecycle_state -eq 'NOT_TESTED') "Lifecycle remains unverified: $id"
    Assert-RegistryCheck ($candidate.isolation_state -eq 'NOT_VERIFIED') "OS isolation remains unverified: $id"
    Assert-RegistryCheck ($candidate.unattended_approval -eq 'NOT_APPROVED') "Unattended execution remains denied: $id"
    Assert-RegistryCheck ([string]$candidate.security_note -match '^.{20,}$') "Candidate security limitation is recorded: $id"
    $candidateUrls = @($candidate.source_urls)
    Assert-RegistryCheck ($candidateUrls.Count -gt 0) "Candidate has source evidence: $id"
    foreach ($url in $candidateUrls) {
        [System.Uri][System.Uri]$parsed = $null
        Assert-RegistryCheck ([System.Uri]::TryCreate([string]$url, [System.UriKind]::Absolute, [ref]$parsed) -and $parsed.Scheme -eq 'https') "Candidate source is HTTPS: $id"
    }
    $transports = @($candidate.transport_candidates)
    Assert-RegistryCheck ($transports.Count -gt 0) "At least one documented transport candidate is listed: $id"
    foreach ($transport in $transports) {
        $transportNames = @($transport.PSObject.Properties.Name)
        foreach ($requiredName in $transportProperties) { Assert-RegistryCheck ($transportNames -contains $requiredName) "Transport field is present: $id / $($transport.name) / $requiredName" }
        $unknownTransportProperties = @($transportNames | Where-Object { $_ -notin $transportProperties })
        Assert-RegistryCheck ($unknownTransportProperties.Count -eq 0) "Transport has no undeclared fields: $id / $($transport.name)"
        Assert-RegistryCheck (-not [string]::IsNullOrWhiteSpace([string]$transport.name)) "Transport name is present: $id"
        Assert-RegistryCheck ($allowedTransportClasses -contains [string]$transport.class) "Transport class is known: $id / $($transport.name)"
        Assert-RegistryCheck (-not [string]::IsNullOrWhiteSpace([string]$transport.notes)) "Transport limitations/usage notes are present: $id / $($transport.name)"
        Assert-RegistryCheck (@($transport.source_urls).Count -gt 0) "Transport has primary source evidence: $id / $($transport.name)"
        foreach ($url in @($transport.source_urls)) {
            [System.Uri]$parsed = $null
            Assert-RegistryCheck ([System.Uri]::TryCreate([string]$url, [System.UriKind]::Absolute, [ref]$parsed) -and $parsed.Scheme -eq 'https') "Transport source is HTTPS: $id / $($transport.name)"
        }
    }
}
Assert-RegistryCheck ($registryRaw -notmatch '(?i)"(password|access_token|refresh_token|client_secret|private_key|api_key)"\s*:') 'Registry contains no credential-value fields.'
Assert-RegistryCheck ($registryRaw -notmatch '(?m)"(?:[A-Z]:\\|\\\\)[^"]*"') 'Registry contains no absolute local or network paths.'
Write-Host "Native harness registry verified: $($candidateRows.Count) candidates; none approved for unattended execution."
