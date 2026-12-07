$ErrorActionPreference = 'Stop'
$module = Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts\ProcessTree.psm1'
Import-Module $module -Force

$rows = @(
    [pscustomobject]@{ ProcessId = 201; ParentProcessId = 200 },
    [pscustomobject]@{ ProcessId = 202; ParentProcessId = 201 },
    [pscustomobject]@{ ProcessId = 203; ParentProcessId = 200 },
    [pscustomobject]@{ ProcessId = 901; ParentProcessId = 900 },
    [pscustomobject]@{ ProcessId = 902; ParentProcessId = 901 }
)
$ids = Get-ProcessTreeIds -RootProcessId 200 -ProcessRows $rows
foreach ($expected in @(200, 201, 202, 203)) {
    if (-not $ids.Contains($expected)) {
        throw "Process-tree walk omitted expected descendant $expected."
    }
}
foreach ($unrelated in @(900, 901, 902)) {
    if ($ids.Contains($unrelated)) {
        throw "Process-tree walk included unrelated process $unrelated."
    }
}

$rootOnly = Get-ProcessTreeIds -RootProcessId 200 -ProcessRows @()
if ($rootOnly.Count -ne 1 -or -not $rootOnly.Contains(200)) {
    throw 'An empty process snapshot must retain only the requested root PID.'
}

Write-Output 'Privacy audit process-tree fixtures passed.'
