function Get-ProcessTreeIds {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [int]$RootProcessId,
        [AllowEmptyCollection()]
        [object[]]$ProcessRows = @()
    )

    $ids = [System.Collections.Generic.HashSet[int]]::new()
    [void]$ids.Add($RootProcessId)
    $changed = $true
    while ($changed) {
        $changed = $false
        foreach ($processInfo in $ProcessRows) {
            if ($ids.Contains([int]$processInfo.ParentProcessId) -and
                $ids.Add([int]$processInfo.ProcessId)) {
                $changed = $true
            }
        }
    }
    return ,$ids
}

Export-ModuleMember -Function Get-ProcessTreeIds
