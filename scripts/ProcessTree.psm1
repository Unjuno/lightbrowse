function Get-ProcessTreeIds {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [int]$RootProcessId,
        [Parameter(Mandatory = $true)]
        [DateTime]$RootProcessCreatedUtc,
        [AllowEmptyCollection()]
        [object[]]$ProcessRows = @()
    )

    $ids = [System.Collections.Generic.HashSet[int]]::new()
    [void]$ids.Add($RootProcessId)

    $rootPidReusedAtUtc = $null
    foreach ($rootRow in $ProcessRows) {
        if ([int]$rootRow.ProcessId -ne $RootProcessId) { continue }
        $creationProperty = $rootRow.PSObject.Properties['CreationDate']
        if ($null -eq $creationProperty -or $null -eq $creationProperty.Value) { continue }
        $rootRowCreated = [DateTime]$creationProperty.Value
        if ($rootRowCreated.Kind -ne [DateTimeKind]::Utc) {
            $rootRowCreated = $rootRowCreated.ToUniversalTime()
        }
        if ($rootRowCreated -gt $RootProcessCreatedUtc.AddSeconds(1)) {
            $rootPidReusedAtUtc = $rootRowCreated
        }
        break
    }

    $changed = $true
    while ($changed) {
        $changed = $false
        foreach ($processInfo in $ProcessRows) {
            $processId = [int]$processInfo.ProcessId
            if ($processId -eq $RootProcessId -or -not $ids.Contains([int]$processInfo.ParentProcessId)) {
                continue
            }

            # A numeric parent PID can be reused after the app exits. A real
            # descendant cannot predate the root process instance, so reject
            # older rows rather than mistaking an earlier build helper for an
            # app child. Keep rows with no timestamp conservatively included.
            $creationProperty = $processInfo.PSObject.Properties['CreationDate']
            if ($null -ne $creationProperty -and $null -ne $creationProperty.Value) {
                $created = [DateTime]$creationProperty.Value
                if ($created.Kind -ne [DateTimeKind]::Utc) {
                    $created = $created.ToUniversalTime()
                }
                if ($created -lt $RootProcessCreatedUtc) {
                    continue
                }
                # If the root PID now names a newer process instance, a row
                # created after that reuse cannot be the original app's child.
                if ([int]$processInfo.ParentProcessId -eq $RootProcessId -and
                    $null -ne $rootPidReusedAtUtc -and $created -gt $rootPidReusedAtUtc) {
                    continue
                }
            }

            if ($ids.Add($processId)) {
                $changed = $true
            }
        }
    }
    return ,$ids
}

Export-ModuleMember -Function Get-ProcessTreeIds
