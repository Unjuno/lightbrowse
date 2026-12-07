param([string]$VirtualEnvironment)

$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$venvRoot = if ($VirtualEnvironment) {
    (Resolve-Path -LiteralPath $VirtualEnvironment).Path
} else {
    Join-Path $repoRoot '.venv'
}
$python = Join-Path $venvRoot 'Scripts\python.exe'
$deploy = Join-Path $venvRoot 'Scripts\pyside6-deploy.exe'
Set-Location -LiteralPath $repoRoot
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Create the project virtual environment first (see README.md).'
}
if (-not (Test-Path -LiteralPath $deploy)) {
    throw 'Install the locked PySide6 dependencies first (see README.md).'
}

$runtimeJson = & $python -c 'import json, sys; print(json.dumps(dict(version=list(sys.version_info[:2]), base_prefix=sys.base_prefix)))'
if ($LASTEXITCODE -ne 0) {
    throw 'Could not inspect the Python build environment.'
}
$runtime = $runtimeJson | ConvertFrom-Json
if ($runtime.base_prefix -match '[/\\]WindowsApps[/\\]PythonSoftwareFoundation\.Python\.') {
    throw 'Standalone builds require a standard CPython installation. The native linker cannot access the Microsoft Store Python library directory.'
}
$version = $runtime.version -join ' '
if ($version -notin @('3 11', '3 13', '3 14')) {
    throw "Use a Python 3.11, 3.13, or 3.14 Windows build environment; found $version."
}
$nuitkaVersion = (& $python -m nuitka --version) -join ' '
if ($nuitkaVersion -notmatch '^4\.4\b') {
    throw "Expected Nuitka 4.4 from requirements-build-win.txt; found $nuitkaVersion."
}

$originalEnvironment = @{}
Get-ChildItem Env: | ForEach-Object { $originalEnvironment[$_.Name] = $_.Value }
$originalPythonPath = $env:PYTHONPATH
$outputDirectory = $repoRoot
$buildTimeoutSeconds = 3600
if ($env:LIGHTBROWSE_BUILD_TIMEOUT_SECONDS) {
    $parsedBuildTimeout = 0
    if (-not [int]::TryParse($env:LIGHTBROWSE_BUILD_TIMEOUT_SECONDS, [ref]$parsedBuildTimeout) -or $parsedBuildTimeout -lt 60) {
        throw 'LIGHTBROWSE_BUILD_TIMEOUT_SECONDS must be an integer of at least 60.'
    }
    $buildTimeoutSeconds = $parsedBuildTimeout
}
$configFile = Join-Path $repoRoot 'pysidedeploy.spec'
$temporaryConfig = $null
if ($env:LIGHTBROWSE_BUILD_OUTPUT) {
    $outputDirectory = [System.IO.Path]::GetFullPath($env:LIGHTBROWSE_BUILD_OUTPUT)
    New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
}
if ($env:LIGHTBROWSE_BUILD_OUTPUT -or $VirtualEnvironment) {
    $temporaryConfig = Join-Path $repoRoot ".pysidedeploy-build-$PID.spec"
    $configText = [System.IO.File]::ReadAllText($configFile)
    $configText = [regex]::Replace($configText, '(?m)^project_dir\s*=\s*\.\s*$', "project_dir = $repoRoot")
    $configText = [regex]::Replace($configText, '(?m)^exec_directory\s*=\s*\.\s*$', "exec_directory = $outputDirectory")
    $icon = Join-Path $venvRoot 'Lib/site-packages/PySide6/scripts/deploy_lib/pyside_icon.ico'
    $configText = [regex]::Replace($configText, '(?m)^icon = .*$', "icon = $icon")
    $configText = [regex]::Replace($configText, '(?m)^(extra_args\s*=\s*.*)\s--quiet\b', '$1')
    $configText = [regex]::Replace($configText, '(?m)^(extra_args\s*=\s*.*)$', '$1 --show-memory --show-progress --assume-yes-for-downloads')
    [System.IO.File]::WriteAllText($temporaryConfig, $configText, [System.Text.UTF8Encoding]::new($false))
    $configFile = $temporaryConfig
}

try {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere -PathType Leaf)) {
        throw 'Visual Studio Installer locator (vswhere.exe) was not found.'
    }
    $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $installation) {
        throw 'No Visual Studio installation with x64 C++ build tools was found.'
    }
    $developerCommand = Join-Path $installation 'Common7\Tools\VsDevCmd.bat'
    if (-not (Test-Path -LiteralPath $developerCommand -PathType Leaf)) {
        throw 'Visual Studio VsDevCmd.bat was not found.'
    }
    $developerEnvironment = & $env:ComSpec /d /s /c ('call "' + $developerCommand + '" -no_logo -arch=x64 -host_arch=x64 >nul && set')
    if ($LASTEXITCODE -ne 0) {
        throw "Could not load the Visual Studio developer environment (exit code $LASTEXITCODE)."
    }
    foreach ($entry in $developerEnvironment) {
        if ($entry -match '^([^=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
        }
    }
    if (-not $env:WindowsSDKVersion) {
        throw 'Visual Studio did not expose a Windows SDK to the build process.'
    }
    if (-not $env:VCToolsVersion -or [version]$env:VCToolsVersion -lt [version]'14.44') {
        throw "Use the supported Visual Studio 2022 MSVC 14.44 toolset or later; found $($env:VCToolsVersion)."
    }
    Write-Output "Loaded Visual Studio developer environment: Windows SDK $($env:WindowsSDKVersion), MSVC $($env:VCToolsVersion)."

    $pcmSource = Join-Path (Join-Path $outputDirectory '.models') ('asr-source-' + [guid]::NewGuid().ToString('N'))
    Write-Output "Staging PCM-only faster-whisper source at $pcmSource."
    & $python (Join-Path $PSScriptRoot 'prepare_pcm_asr.py') $pcmSource
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not stage the PCM-only faster-whisper source.'
    }
    Write-Output 'PCM-only faster-whisper source staging completed.'
    $env:PYTHONPATH = if ($originalPythonPath) { "$pcmSource;$originalPythonPath" } else { $pcmSource }

    $buildStdout = Join-Path $outputDirectory 'lightbrowse-package-build.stdout.log'
    $buildStderr = Join-Path $outputDirectory 'lightbrowse-package-build.stderr.log'
    Write-Output "Starting standalone package build (timeout: $buildTimeoutSeconds seconds)."
    Write-Output "Build output: $buildStdout"
    Write-Output "Build errors: $buildStderr"
    $buildArguments = @(
        '--no-install'
        '--verbose'
        '--keep-deployment-files'
        '--config-file', ('"' + $configFile + '"')
        '--extra-ignore-dirs', '.models,tests,docs,scripts,.venv,.git,build,dist'
        '--name', 'Lightbrowse'
        ('"' + (Join-Path $repoRoot 'main.py') + '"')
    )
    Remove-Item -LiteralPath $buildStdout, $buildStderr -Force -ErrorAction SilentlyContinue
    Write-Output "Launching pinned PySide6 deploy tool: $deploy"
    $buildProcess = Start-Process -FilePath $deploy -ArgumentList $buildArguments -WorkingDirectory $repoRoot `
        -PassThru -NoNewWindow -RedirectStandardOutput $buildStdout -RedirectStandardError $buildStderr
    $buildStartedAt = Get-Date
    while (-not $buildProcess.HasExited) {
        Start-Sleep -Seconds 30
        $buildProcess.Refresh()
        if ($buildProcess.HasExited) { break }
        $elapsed = [int]((Get-Date) - $buildStartedAt).TotalSeconds
        Write-Output "Package build process still running after $elapsed seconds (PID $($buildProcess.Id)). Recent compiler output:"
        $processes = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
        $trackedIds = [System.Collections.Generic.HashSet[int]]::new()
        [void]$trackedIds.Add([int]$buildProcess.Id)
        $processTree = [System.Collections.Generic.List[object]]::new()
        $changed = $true
        while ($changed) {
            $changed = $false
            foreach ($process in $processes) {
                if ($trackedIds.Contains([int]$process.ParentProcessId) -and $trackedIds.Add([int]$process.ProcessId)) {
                    $processTree.Add($process)
                    $changed = $true
                }
            }
        }
        foreach ($process in $processTree) {
            Write-Output "Build child: $($process.Name) PID $($process.ProcessId), parent $($process.ParentProcessId), working set $([int64]$process.WorkingSetSize) bytes, command: $($process.CommandLine)"
        }
        foreach ($logPath in @($buildStdout, $buildStderr)) {
            if (Test-Path -LiteralPath $logPath) {
                $logItem = Get-Item -LiteralPath $logPath
                Write-Output "Build log $([System.IO.Path]::GetFileName($logPath)): $($logItem.Length) bytes"
                Get-Content -LiteralPath $logPath -Tail 8 | ForEach-Object { Write-Output $_ }
            }
        }
        if ($elapsed -ge $buildTimeoutSeconds) {
            & taskkill.exe /PID $buildProcess.Id /T /F | Out-Null
            $tail = @($buildStdout, $buildStderr) | Where-Object { Test-Path -LiteralPath $_ } | ForEach-Object { Get-Content -LiteralPath $_ -Tail 40 }
            throw "pyside6-deploy exceeded its $buildTimeoutSeconds second timeout. Recent output:`n$($tail -join [Environment]::NewLine)"
        }
    }
    $buildProcess.WaitForExit()
    if ($buildProcess.ExitCode -ne 0) {
        $tail = @($buildStdout, $buildStderr) | Where-Object { Test-Path -LiteralPath $_ } | ForEach-Object { Get-Content -LiteralPath $_ -Tail 40 }
        throw "pyside6-deploy failed with exit code $($buildProcess.ExitCode). Recent output:`n$($tail -join [Environment]::NewLine)"
    }

    $app = Join-Path $outputDirectory 'Lightbrowse.dist\main.exe'
    if (-not (Test-Path -LiteralPath $app)) {
        throw "Expected standalone app was not produced at $app."
    }
    $devtoolsDebugPak = Join-Path (Split-Path -Parent $app) 'qtwebengine_devtools_resources.debug.pak'
    if (Test-Path -LiteralPath $devtoolsDebugPak -PathType Leaf) {
        $debugPakBytes = (Get-Item -LiteralPath $devtoolsDebugPak).Length
        Remove-Item -LiteralPath $devtoolsDebugPak
        if (Test-Path -LiteralPath $devtoolsDebugPak) {
            throw 'Could not remove unused Qt WebEngine DevTools debug resources.'
        }
        Write-Output "Removed unused Qt WebEngine DevTools debug resources ($debugPakBytes bytes)."
    }
    $devtoolsFrontendPak = Join-Path (Split-Path -Parent $app) 'qtwebengine_devtools_resources.pak'
    if (Test-Path -LiteralPath $devtoolsFrontendPak -PathType Leaf) {
        $frontendPakBytes = (Get-Item -LiteralPath $devtoolsFrontendPak).Length
        Remove-Item -LiteralPath $devtoolsFrontendPak
        if (Test-Path -LiteralPath $devtoolsFrontendPak) {
            throw 'Could not remove unused Qt WebEngine DevTools frontend resources.'
        }
        Write-Output "Removed unused Qt WebEngine DevTools frontend resources ($frontendPakBytes bytes)."
    }
    $webEngineDebugPaks = @(
        'qtwebengine_resources.debug.pak',
        'qtwebengine_resources_100p.debug.pak',
        'qtwebengine_resources_200p.debug.pak'
    )
    foreach ($debugPakName in $webEngineDebugPaks) {
        $debugPak = Join-Path (Split-Path -Parent $app) $debugPakName
        if (Test-Path -LiteralPath $debugPak -PathType Leaf) {
            $debugPakBytes = (Get-Item -LiteralPath $debugPak).Length
            Remove-Item -LiteralPath $debugPak
            if (Test-Path -LiteralPath $debugPak) {
                throw "Could not remove unused Qt WebEngine debug resource pack: $debugPakName"
            }
            Write-Output "Removed unused Qt WebEngine debug resource pack $debugPakName ($debugPakBytes bytes)."
        }
    }
    $licenseSource = Join-Path $repoRoot 'LICENSE'
    if (-not (Test-Path -LiteralPath $licenseSource -PathType Leaf)) {
        throw 'The first-party LICENSE file is missing from the source checkout.'
    }
    $licenseTarget = Join-Path (Split-Path -Parent $app) 'LICENSE'
    if (Test-Path -LiteralPath $licenseTarget -PathType Leaf) {
        if ((Get-FileHash -LiteralPath $licenseSource).Hash -ne (Get-FileHash -LiteralPath $licenseTarget).Hash) {
            throw 'The standalone folder already contains a different LICENSE file.'
        }
    } else {
        Copy-Item -LiteralPath $licenseSource -Destination $licenseTarget
        if ((Get-FileHash -LiteralPath $licenseSource).Hash -ne (Get-FileHash -LiteralPath $licenseTarget).Hash) {
            throw 'Could not verify the first-party LICENSE in the standalone folder.'
        }
    }
    $setupTarget = Join-Path (Split-Path -Parent $app) 'setup'
    New-Item -ItemType Directory -Path $setupTarget -Force | Out-Null
    foreach ($setupScript in @('download_windows_runtime.py', 'download_asr.py', 'download_reazon_asr.py', 'download_d1_2b.py')) {
        $sourceScript = Join-Path (Join-Path $repoRoot 'scripts') $setupScript
        $targetScript = Join-Path $setupTarget $setupScript
        Copy-Item -LiteralPath $sourceScript -Destination $targetScript -Force
        if ((Get-FileHash -LiteralPath $sourceScript).Hash -ne (Get-FileHash -LiteralPath $targetScript).Hash) {
            throw "Could not verify the bundled model setup tool: $setupScript"
        }
    }
    foreach ($installScript in @('Install-Lightbrowse.ps1', 'Uninstall-Lightbrowse.ps1')) {
        $sourceScript = Join-Path (Join-Path $repoRoot 'scripts') $installScript
        $targetScript = Join-Path (Split-Path -Parent $app) $installScript
        Copy-Item -LiteralPath $sourceScript -Destination $targetScript -Force
        if ((Get-FileHash -LiteralPath $sourceScript).Hash -ne (Get-FileHash -LiteralPath $targetScript).Hash) {
            throw "Could not verify the bundled install tool: $installScript"
        }
    }
    & $python (Join-Path $PSScriptRoot 'stage_python_license_materials.py') (Split-Path -Parent $app)
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not stage the locked runtime Python license materials.'
    }
    $packageFiles = Get-ChildItem -LiteralPath (Split-Path -Parent $app) -Recurse -File
    $unexpectedFiles = $packageFiles |
        Where-Object { $_.Name -match '^(?:lib)?(?:avcodec|avdevice|avfilter|avformat|avutil|swresample|swscale|x264|x265)[._-]' -or
            $_.FullName -match '[\/](?:av|av\.libs)[\/]' }
    if ($unexpectedFiles) {
        throw "The PCM-only package contains unexpected PyAV or FFmpeg files: $($unexpectedFiles.Name -join ', ')"
    }
    if ($packageFiles.FullName -match '[\\/](?:PIL|pillow\.libs)[\\/]') {
        throw 'The package contains an unexpected Pillow image-codec payload.'
    }
    if ($packageFiles.Name -like 'libportaudio*-asio.dll') {
        throw 'The Windows microphone package contains an ASIO-enabled PortAudio DLL.'
    }
    if (-not ($packageFiles.Name -match '^libportaudio(?:32bit|64bit|arm64)\.dll$')) {
        throw 'The standard Windows PortAudio DLL is missing.'
    }
    if (-not ($packageFiles | Where-Object { $_.Name -like '_sherpa_onnx*.pyd' })) {
        throw 'The Japanese ASR native extension is missing from the standalone folder.'
    }
    if (-not ($packageFiles.Name -contains 'onnxruntime.dll')) {
        throw 'The Japanese ASR ONNX Runtime library is missing from the standalone folder.'
    }
    Write-Output "Built: $app"
    Write-Output 'The model/runtime assets are intentionally not included. See docs/packaging/windows-guide.md.'
}
finally {
    Get-ChildItem Env: | Where-Object { -not $originalEnvironment.ContainsKey($_.Name) } | ForEach-Object {
        [Environment]::SetEnvironmentVariable($_.Name, $null, 'Process')
    }
    foreach ($name in $originalEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    if ($temporaryConfig -and (Test-Path -LiteralPath $temporaryConfig)) {
        Remove-Item -LiteralPath $temporaryConfig
    }
}
