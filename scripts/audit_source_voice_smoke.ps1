[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('en', 'ja')]
    [string]$Language,
    [Parameter(Mandatory = $true)]
    [string]$AudioFile,
    [Parameter(Mandatory = $true)]
    [string]$OutputPath,
    [string]$ModelDirectory,
    [int]$TimeoutSeconds = 240
)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $workspace '.venv\Scripts\python.exe'
$smoke = Join-Path $PSScriptRoot 'live_tts_microphone_smoke.py'
$modelStore = if ([string]::IsNullOrWhiteSpace($ModelDirectory)) {
    Join-Path $workspace '.models'
} else {
    [System.IO.Path]::GetFullPath($ModelDirectory)
}
$asrStore = Join-Path $modelStore 'asr'
$audio = (Resolve-Path -LiteralPath $AudioFile).Path
$reportPath = [System.IO.Path]::GetFullPath($OutputPath)
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Python environment not found: $python" }
if (-not (Test-Path -LiteralPath $smoke -PathType Leaf)) { throw "Voice smoke script not found: $smoke" }
if (-not (Test-Path -LiteralPath $modelStore -PathType Container)) { throw "Model store not found: $modelStore" }
if ($TimeoutSeconds -lt 30 -or $TimeoutSeconds -gt 600) { throw 'TimeoutSeconds must be between 30 and 600.' }
if (Test-Path -LiteralPath $reportPath) { throw "Refusing to overwrite report: $reportPath" }
$reportDirectory = Split-Path -Parent $reportPath
New-Item -ItemType Directory -Path $reportDirectory -Force | Out-Null

$auditRoot = Join-Path $env:TEMP ('lightbrowse-source-voice-audit-' + [Guid]::NewGuid().ToString('N'))
$appData = Join-Path $auditRoot 'roaming'
$localAppData = Join-Path $auditRoot 'local'
$temporary = Join-Path $auditRoot 'temp'
foreach ($path in @($appData, $localAppData, $temporary)) {
    New-Item -ItemType Directory -Path $path -Force | Out-Null
}
$stdoutPath = Join-Path $auditRoot 'smoke.stdout.json'
$stderrPath = Join-Path $auditRoot 'smoke.stderr.log'
$roots = @($appData, $localAppData, $temporary)
$before = @()
$during = @()
$after = @()
$connections = @{}
$udpEndpoints = @{}
$process = $null
$envNames = @('APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP', 'LIGHTBROWSE_MODELS_DIR', 'LIGHTBROWSE_D1_ENDPOINT')
$oldEnv = @{}
foreach ($name in $envNames) { $oldEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

function Get-Snapshot {
    $items = [System.Collections.Generic.List[object]]::new()
    foreach ($root in $roots) {
        foreach ($file in Get-ChildItem -LiteralPath $root -Recurse -File -Force -ErrorAction SilentlyContinue) {
            $items.Add([pscustomobject]@{
                path = [System.IO.Path]::GetRelativePath($auditRoot, $file.FullName).Replace('\', '/')
                bytes = $file.Length
                sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            })
        }
    }
    return $items.ToArray()
}

function Get-TreeIds([int]$RootId) {
    $rows = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $ids = [System.Collections.Generic.HashSet[int]]::new()
    [void]$ids.Add($RootId)
    $changed = $true
    while ($changed) {
        $changed = $false
        foreach ($row in $rows) {
            if ($ids.Contains([int]$row.ParentProcessId) -and $ids.Add([int]$row.ProcessId)) { $changed = $true }
        }
    }
    return ,$ids
}

try {
    $env:APPDATA = $appData
    $env:LOCALAPPDATA = $localAppData
    $env:TEMP = $temporary
    $env:TMP = $temporary
    $env:LIGHTBROWSE_MODELS_DIR = $modelStore
    $env:LIGHTBROWSE_D1_ENDPOINT = 'http://127.0.0.1:9932/v1/systemone'
    $d1ServerProcessIds = @(
        Get-NetTCPConnection -State Listen -LocalPort 9932 -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique
    )
    if ($d1ServerProcessIds.Count -eq 0) {
        throw 'The configured local D1 server must be listening on port 9932 before the active voice audit.'
    }
    $before = @(Get-Snapshot)
    $prompt = if ($Language -eq 'ja') { ConvertFrom-Json '"Python\u516C\u5F0F\u30B5\u30A4\u30C8\u306E\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9\u30DA\u30FC\u30B8\u3092\u958B\u3044\u3066\u3002"' } else { 'Open the downloads page on the Python website.' }
    $target = if ($Language -eq 'ja') { ConvertFrom-Json '"\u30C0\u30A6\u30F3\u30ED\u30FC\u30C9"' } else { 'python downloads' }
    $argLine = '"{0}" --language {1} --kind positive --audio-file "{2}" --prompt "{3}" --expected-value "{4}" --asr-store "{5}" --navigation-fixture --auto-dispatch' -f $smoke, $Language, $audio, $prompt, $target, $asrStore
    $process = Start-Process -FilePath $python -ArgumentList $argLine -WorkingDirectory $workspace `
        -WindowStyle Normal -PassThru -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $duringCaptured = $false
    while ([DateTime]::UtcNow -lt $deadline -and -not $process.HasExited) {
        $ids = Get-TreeIds -RootId $process.Id
        foreach ($serverProcessId in $d1ServerProcessIds) {
            [void]$ids.Add([int]$serverProcessId)
        }
        $rows = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $ids.Contains([int]$_.ProcessId) })
        $names = @{}
        foreach ($row in $rows) { $names[[int]$row.ProcessId] = [string]$row.Name }
        foreach ($connection in @(Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue | Where-Object { $ids.Contains([int]$_.OwningProcess) })) {
            $key = '{0}|{1}|{2}' -f $connection.OwningProcess, $connection.RemoteAddress, $connection.RemotePort
            if (-not $connections.ContainsKey($key)) {
                $connections[$key] = [ordered]@{ process_id = [int]$connection.OwningProcess; process_name = $names[[int]$connection.OwningProcess]; remote_address = [string]$connection.RemoteAddress; remote_port = [int]$connection.RemotePort; samples = 0 }
            }
            $connections[$key].samples++
        }
        foreach ($endpoint in @(Get-NetUDPEndpoint -ErrorAction SilentlyContinue | Where-Object { $ids.Contains([int]$_.OwningProcess) })) {
            $key = '{0}|{1}|{2}' -f $endpoint.OwningProcess, $endpoint.LocalAddress, $endpoint.LocalPort
            if (-not $udpEndpoints.ContainsKey($key)) {
                $udpEndpoints[$key] = [ordered]@{ process_id = [int]$endpoint.OwningProcess; process_name = $names[[int]$endpoint.OwningProcess]; local_address = [string]$endpoint.LocalAddress; local_port = [int]$endpoint.LocalPort; samples = 0 }
            }
            $udpEndpoints[$key].samples++
        }
        if (-not $duringCaptured -and [DateTime]::UtcNow -gt $deadline.AddSeconds(-[Math]::Max(1, [int]($TimeoutSeconds / 2)))) {
            $during = @(Get-Snapshot)
            $duringCaptured = $true
        }
        Start-Sleep -Milliseconds 250
        $process.Refresh()
    }
    $process.Refresh()
    $timedOut = -not $process.HasExited
    if ($timedOut) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        [void]$process.WaitForExit(5000)
    } else {
        [void]$process.WaitForExit()
    }
    $process.Refresh()
    $exitCode = if ($process.HasExited) { [int]$process.ExitCode } else { $null }
    $after = @(Get-Snapshot)
    $smokeOutput = Get-Content -LiteralPath $stdoutPath -Raw -ErrorAction SilentlyContinue
    $smokeResult = $null
    if ($smokeOutput) {
        try { $smokeResult = $smokeOutput | ConvertFrom-Json -ErrorAction Stop } catch { }
    }
    $report = [ordered]@{
        scope = 'source-tree synthetic WAV -> production listener/ASR/D1 -> local navigation fixture; not the packaged binary or human speech'
        language = $Language
        audio_sha256 = (Get-FileHash -LiteralPath $audio -Algorithm SHA256).Hash.ToLowerInvariant()
        source_revision = (& git -C $workspace rev-parse HEAD).Trim()
        product_source_dirty = [bool](& git -C $workspace status --porcelain -- lightbrowse tests)
        audit_directory = $auditRoot
        timeout_seconds = $TimeoutSeconds
        socket_sampling_interval_ms = 250
        d1_server_process_ids = @($d1ServerProcessIds)
        timed_out = $timedOut
        exit_code = $exitCode
        smoke_result = $smokeResult
        tcp_endpoints = @($connections.Values | Sort-Object process_name, remote_address, remote_port)
        udp_local_endpoints = @($udpEndpoints.Values | Sort-Object process_name, local_address, local_port)
        files_before = @($before)
        files_during = @($during)
        files_after = @($after)
        monitored_roots = @('isolated roaming AppData', 'isolated LocalAppData', 'isolated TEMP/TMP')
        logs = 'stdout contains only the harness JSON by default; logs are kept in the external audit directory'
        limits = @('Monitors the Python smoke process tree plus the pre-existing D1 server identified by its local TCP listener on port 9932; also snapshots isolated roaming/local/temp roots.', 'A 250 ms polling interval can miss short-lived sockets; UDP remote destinations, TLS contents, other processes, and unmonitored storage are not captured.', 'The audio is synthetic WAV fed through the production listener interface; no physical microphone is used.', 'This is source-tree evidence, not exact-package or general privacy clearance.')
    }
    $report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $reportPath -Encoding utf8
    Write-Output "Active voice source audit written: $reportPath"
    Write-Output "Harness exit=$($report.exit_code); timed_out=$timedOut; sampled TCP endpoints=$(@($report.tcp_endpoints).Count); files after close=$($after.Count)."
}
finally {
    if ($null -ne $process) {
        $process.Refresh()
        if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
    }
    foreach ($name in $envNames) { [Environment]::SetEnvironmentVariable($name, $oldEnv[$name], 'Process') }
}
