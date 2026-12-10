$ErrorActionPreference = 'Stop'
$module = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts\ProcessTree.psm1'
Import-Module $module -Force
$rootCreatedUtc = [DateTime]::Parse('2026-01-01T00:00:00Z').ToUniversalTime()

$rows = @(
    [pscustomobject]@{ ProcessId = 201; ParentProcessId = 200; CreationDate = $rootCreatedUtc.AddSeconds(1) },
    [pscustomobject]@{ ProcessId = 202; ParentProcessId = 201; CreationDate = $rootCreatedUtc.AddSeconds(2) },
    [pscustomobject]@{ ProcessId = 203; ParentProcessId = 200; CreationDate = $rootCreatedUtc.AddSeconds(3) },
    [pscustomobject]@{ ProcessId = 204; ParentProcessId = 200; CreationDate = $rootCreatedUtc.AddMinutes(-5) },
    # A live process now reuses the root PID. Its older orphan child is still
    # attributable to the original root; a child created after reuse is not.
    [pscustomobject]@{ ProcessId = 200; ParentProcessId = 199; CreationDate = $rootCreatedUtc.AddMinutes(10) },
    [pscustomobject]@{ ProcessId = 206; ParentProcessId = 200; CreationDate = $rootCreatedUtc.AddMinutes(5) },
    [pscustomobject]@{ ProcessId = 205; ParentProcessId = 200; CreationDate = $rootCreatedUtc.AddMinutes(11) },
    [pscustomobject]@{ ProcessId = 901; ParentProcessId = 900; CreationDate = $rootCreatedUtc.AddSeconds(2) },
    [pscustomobject]@{ ProcessId = 902; ParentProcessId = 901; CreationDate = $rootCreatedUtc.AddSeconds(3) }
)
$ids = Get-ProcessTreeIds -RootProcessId 200 -RootProcessCreatedUtc $rootCreatedUtc -ProcessRows $rows
foreach ($expected in @(200, 201, 202, 203, 206)) {
    if (-not $ids.Contains($expected)) {
        throw "Process-tree walk omitted expected descendant $expected."
    }
}
foreach ($unrelated in @(204, 205, 900, 901, 902)) {
    if ($ids.Contains($unrelated)) {
        throw "Process-tree walk included unrelated process $unrelated."
    }
}

$rootOnly = Get-ProcessTreeIds -RootProcessId 200 -RootProcessCreatedUtc $rootCreatedUtc -ProcessRows @()
if ($rootOnly.Count -ne 1 -or -not $rootOnly.Contains(200)) {
    throw 'An empty process snapshot must retain only the requested root PID.'
}

Write-Output 'Privacy audit process-tree fixtures passed.'
