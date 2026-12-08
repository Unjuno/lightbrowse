[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PackageDirectory,
    [Parameter(Mandatory = $true)]
    [string]$OutputPath,
    [int]$ObserveSeconds = 20
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'ProcessTree.psm1') -Force
$nativeMessageType = 'LightbrowseAudit.NativeWindowMessages' -as [type]
if ($null -eq $nativeMessageType) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace LightbrowseAudit {
    public static class NativeWindowMessages {
        [DllImport("user32.dll", SetLastError = true)]
        public static extern bool PostMessage(IntPtr hWnd, uint msg, IntPtr wParam, IntPtr lParam);
    }
}
'@
}
$wmClose = 0x0010
$application = Join-Path (Resolve-Path -LiteralPath $PackageDirectory) 'main.exe'
if (-not (Test-Path -LiteralPath $application -PathType Leaf)) {
    throw "Packaged executable not found: $application"
}
if ($ObserveSeconds -lt 5 -or $ObserveSeconds -gt 120) {
    throw 'ObserveSeconds must be between 5 and 120.'
}

$auditRoot = Join-Path $env:RUNNER_TEMP "lightbrowse-package-privacy-$env:GITHUB_RUN_ID"
if (Test-Path -LiteralPath $auditRoot) {
    throw "Expected a fresh isolated privacy-audit directory: $auditRoot"
}
$appData = Join-Path $auditRoot 'roaming'
$localAppData = Join-Path $auditRoot 'local'
$modelStore = Join-Path $localAppData 'Lightbrowse\models'
$temporary = Join-Path $auditRoot 'temp'
foreach ($directory in @($appData, $localAppData, $modelStore, $temporary)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}

$environmentNames = @(
    'APPDATA', 'LOCALAPPDATA', 'LIGHTBROWSE_MODELS_DIR', 'TEMP', 'TMP',
    'QT_QPA_PLATFORM', 'QTWEBENGINE_CHROMIUM_FLAGS'
)
$previousEnvironment = @{}
foreach ($name in $environmentNames) {
    $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

function Get-DirectorySnapshot([string[]]$Roots) {
    $items = [System.Collections.Generic.List[object]]::new()
    foreach ($root in $Roots) {
        if (-not (Test-Path -LiteralPath $root -PathType Container)) { continue }
        foreach ($file in Get-ChildItem -LiteralPath $root -Recurse -File -Force -ErrorAction SilentlyContinue) {
            $items.Add([pscustomobject]@{
                path = [System.IO.Path]::GetRelativePath($auditRoot, $file.FullName).Replace('\', '/')
                bytes = $file.Length
                sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            })
        }
    }
    # Preserve an empty array as [] in the JSON report instead of allowing the
    # PowerShell pipeline to collapse it to $null. Null would make “no files”
    # indistinguishable from a missing or uncollected snapshot.
    Write-Output -NoEnumerate (@($items | Sort-Object path))
}

function Get-ProcessTree([int]$RootProcessId, [DateTime]$RootProcessCreatedUtc) {
    $processes = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    return Get-ProcessTreeIds -RootProcessId $RootProcessId `
        -RootProcessCreatedUtc $RootProcessCreatedUtc -ProcessRows $processes
}

$connections = @{}
$udpEndpoints = @{}
$process = $null
$normalCloseRequested = $false
$exitedNormally = $false
$forcedTermination = $false
$before = @()
$during = @()
$after = @()
$remainingProcessesAfterClose = @()
$duringCaptured = $false
try {
    $env:APPDATA = $appData
    $env:LOCALAPPDATA = $localAppData
    $env:LIGHTBROWSE_MODELS_DIR = $modelStore
    $env:TEMP = $temporary
    $env:TMP = $temporary
    $env:QT_QPA_PLATFORM = 'windows'
    $env:QTWEBENGINE_CHROMIUM_FLAGS = '--disable-gpu --disable-gpu-compositing'

    $before = Get-DirectorySnapshot @($appData, $localAppData, $modelStore, $temporary)
    $process = Start-Process -FilePath $application -ArgumentList '--no-microphone' `
        -WorkingDirectory (Split-Path -Parent $application) -WindowStyle Normal -PassThru
    $rootProcessCreatedUtc = $process.StartTime.ToUniversalTime()
    $deadline = [DateTime]::UtcNow.AddSeconds($ObserveSeconds)
    while ([DateTime]::UtcNow -lt $deadline -and -not $process.HasExited) {
        $ids = Get-ProcessTree -RootProcessId $process.Id -RootProcessCreatedUtc $rootProcessCreatedUtc
        $processRows = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
            Where-Object { $ids.Contains([int]$_.ProcessId) })
        $processNames = @{}
        foreach ($row in $processRows) { $processNames[[int]$row.ProcessId] = [string]$row.Name }
        foreach ($connection in @(Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue |
                Where-Object { $ids.Contains([int]$_.OwningProcess) })) {
            $key = '{0}|{1}|{2}' -f $connection.OwningProcess, $connection.RemoteAddress, $connection.RemotePort
            if (-not $connections.ContainsKey($key)) {
                $connections[$key] = [ordered]@{
                    process_id = [int]$connection.OwningProcess
                    process_name = $processNames[[int]$connection.OwningProcess]
                    remote_address = [string]$connection.RemoteAddress
                    remote_port = [int]$connection.RemotePort
                    protocol = 'TCP'
                    samples = 0
                }
            }
            $connections[$key].samples++
        }
        foreach ($endpoint in @(Get-NetUDPEndpoint -ErrorAction SilentlyContinue |
                Where-Object { $ids.Contains([int]$_.OwningProcess) })) {
            $key = '{0}|{1}|{2}' -f $endpoint.OwningProcess, $endpoint.LocalAddress, $endpoint.LocalPort
            if (-not $udpEndpoints.ContainsKey($key)) {
                $udpEndpoints[$key] = [ordered]@{
                    process_id = [int]$endpoint.OwningProcess
                    process_name = $processNames[[int]$endpoint.OwningProcess]
                    local_address = [string]$endpoint.LocalAddress
                    local_port = [int]$endpoint.LocalPort
                    protocol = 'UDP'
                    samples = 0
                }
            }
            $udpEndpoints[$key].samples++
        }
        if (-not $duringCaptured -and
            [DateTime]::UtcNow -gt $deadline.AddSeconds(-[Math]::Max(1, [int]($ObserveSeconds / 2)))) {
            $during = Get-DirectorySnapshot @($appData, $localAppData, $modelStore, $temporary)
            $duringCaptured = $true
        }
        Start-Sleep -Milliseconds 250
        $process.Refresh()
    }
    $process.Refresh()
    if ($process.HasExited) {
        throw "Lightbrowse exited during the observation window with code $($process.ExitCode)."
    }

    $mainWindowHandle = $process.MainWindowHandle
    $normalCloseRequested = $process.CloseMainWindow()
    # Capture the HWND before requesting close: after Qt starts destroying
    # its window, Process.MainWindowHandle may already return zero.
    if (-not $normalCloseRequested -and $mainWindowHandle -ne [IntPtr]::Zero) {
        $normalCloseRequested = [LightbrowseAudit.NativeWindowMessages]::PostMessage(
            $mainWindowHandle, [uint32]$wmClose, [IntPtr]::Zero, [IntPtr]::Zero
        )
    }
    if ($normalCloseRequested) {
        $exitedNormally = $process.WaitForExit(30000)
    }
    if (-not $exitedNormally -and $mainWindowHandle -ne [IntPtr]::Zero) {
        # A Qt window can accept CloseMainWindow but take longer while WebEngine
        # shuts down its helper processes. Re-issue WM_CLOSE and allow a second
        # bounded grace interval before declaring forced termination.
        [void][LightbrowseAudit.NativeWindowMessages]::PostMessage(
            $mainWindowHandle, [uint32]$wmClose, [IntPtr]::Zero, [IntPtr]::Zero
        )
        $normalCloseRequested = $true
        $exitedNormally = $process.WaitForExit(30000)
    }
    if (-not $exitedNormally) {
        $forcedTermination = $true
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        [void]$process.WaitForExit(5000)
    }
    # The main process can exit while a Qt WebEngine helper remains alive.
    # Keep checking the original process tree for a bounded grace period.
    $childProcessDeadline = [DateTime]::UtcNow.AddSeconds(10)
    do {
        $treeIds = Get-ProcessTree -RootProcessId $process.Id -RootProcessCreatedUtc $rootProcessCreatedUtc
        [void]$treeIds.Remove([int]$process.Id)
        $remainingProcessesAfterClose = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
            Where-Object { $treeIds.Contains([int]$_.ProcessId) } |
            ForEach-Object {
                [pscustomobject]@{
                    process_id = [int]$_.ProcessId
                    parent_process_id = [int]$_.ParentProcessId
                    process_name = [string]$_.Name
                }
            })
        if ($remainingProcessesAfterClose.Count -eq 0) { break }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $childProcessDeadline)
    $after = Get-DirectorySnapshot @($appData, $localAppData, $modelStore, $temporary)

    $dnsCache = @(Get-DnsClientCache -ErrorAction SilentlyContinue)
    $endpointRows = foreach ($connection in ($connections.Values | Sort-Object remote_address, remote_port, process_name)) {
        $matchingDns = @($dnsCache | Where-Object { [string]$_.Data -eq [string]$connection.remote_address } |
            ForEach-Object { [string]$_.Entry } | Sort-Object -Unique)
        [pscustomobject]@{
            process_id = $connection.process_id
            process_name = $connection.process_name
            remote_address = $connection.remote_address
            remote_port = $connection.remote_port
            protocol = $connection.protocol
            samples = $connection.samples
            matching_dns_cache_names = $matchingDns
        }
    }
    $report = [ordered]@{
        run_id = $env:GITHUB_RUN_ID
        source_commit = $env:GITHUB_SHA
        executable_sha256 = (Get-FileHash -LiteralPath $application -Algorithm SHA256).Hash.ToLowerInvariant()
        probe_mode = 'idle_no_microphone'
        microphone = 'disabled via --no-microphone'
        transcript_or_audio_recorded = $false
        observation_seconds = $ObserveSeconds
        normal_close_requested = $normalCloseRequested
        exited_normally = ($normalCloseRequested -and $exitedNormally -and $process.ExitCode -eq 0)
        forced_termination = $forcedTermination
        process_exit_code = if ($process.HasExited) { $process.ExitCode } else { $null }
        main_window_handle_available = ($mainWindowHandle -ne [IntPtr]::Zero)
        endpoints = @($endpointRows)
        udp_local_endpoints = @($udpEndpoints.Values | Sort-Object process_name, local_address, local_port)
        remaining_processes_after_close = @($remainingProcessesAfterClose)
        files_before = $before
        files_during = $during
        files_after = $after
        model_store_file_count_after = @($after | Where-Object { $_.path -like 'local/Lightbrowse/models/*' }).Count
        limits = @(
            'Process-owned established TCP sockets and UDP local endpoints are sampled every 250 ms. UDP remote destinations, brief TCP sockets, TLS contents, and other OS processes are not captured.',
            'Child processes are checked by Windows parent-process ancestry for up to 10 seconds after the main process exits. Creation timestamps exclude earlier processes whose numeric PID was reused; detached/reparented helpers may still be missed.',
            'No microphone input, model installation/download, D1 inference, or user-supplied page text is included.',
            'This is an isolated no-microphone startup and default-page probe, not a complete privacy audit.'
        )
    }
    $report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding utf8
    Write-Output "Privacy probe report written: $OutputPath"
    Write-Output "Observed process-owned TCP endpoints: $(@($endpointRows).Count); app-data files after close: $($after.Count)."
    Write-Output "Close facts: normal_close_requested=$normalCloseRequested; exited_normally=$($report.exited_normally); forced_termination=$forcedTermination; exit_code=$($report.process_exit_code); main_window_handle_available=$($report.main_window_handle_available)."
}
finally {
    if ($null -ne $process) {
        $process.Refresh()
        if (-not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            [void]$process.WaitForExit(5000)
        }
    }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], 'Process')
    }
}
