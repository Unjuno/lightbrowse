param(
    [Parameter(Mandatory)][string]$Distribution,
    [Parameter(Mandatory)][string]$SdkArchive,
    [Parameter(Mandatory)][string]$SourceLicenseMaterials,
    [Parameter(Mandatory)][string]$Destination
)

$ErrorActionPreference = 'Stop'

function Assert-TreeMatches {
    param([string]$Source, [string]$Destination, [string]$Description)

    $sourceFiles = @(Get-ChildItem -LiteralPath $Source -Recurse -File)
    $destinationFiles = @(Get-ChildItem -LiteralPath $Destination -Recurse -File)
    $sourceRelative = @($sourceFiles | ForEach-Object { [IO.Path]::GetRelativePath($Source, $_.FullName).Replace('\', '/') } | Sort-Object)
    $destinationRelative = @($destinationFiles | ForEach-Object { [IO.Path]::GetRelativePath($Destination, $_.FullName).Replace('\', '/') } | Sort-Object)
    if (Compare-Object $sourceRelative $destinationRelative) {
        throw "$Description file inventory differs from its verified source."
    }
    foreach ($relative in $sourceRelative) {
        $sourceFile = Join-Path $Source ($relative.Replace('/', '\'))
        $destinationFile = Join-Path $Destination ($relative.Replace('/', '\'))
        if ((Get-FileHash -LiteralPath $sourceFile).Hash -ne (Get-FileHash -LiteralPath $destinationFile).Hash) {
            throw "$Description file failed source hash verification: $relative"
        }
    }
    return $sourceFiles.Count
}

$distributionPath = (Resolve-Path -LiteralPath $Distribution).Path
$archivePath = (Resolve-Path -LiteralPath $SdkArchive).Path
$sourceLicensePath = (Resolve-Path -LiteralPath $SourceLicenseMaterials).Path
$destinationPath = [IO.Path]::GetFullPath($Destination)
$expectedArchiveHash = '42cb94baf8f9d29a9e8f5710baab6ee036dc32d23053953257aac8fd9a22f39f'
if ((Get-FileHash -LiteralPath $archivePath).Hash -ne $expectedArchiveHash) {
    throw 'Expected the Qt WebEngine 6.140.0 Windows x64 MSVC 2022 archive.'
}
$sourceManifestPath = Join-Path $sourceLicensePath 'SHA256SUMS.json'
if (-not (Test-Path -LiteralPath $sourceManifestPath -PathType Leaf)) {
    throw 'The pinned Qt WebEngine source license-material manifest is missing.'
}
$sourceManifest = @(Get-Content -LiteralPath $sourceManifestPath -Raw | ConvertFrom-Json)
$actualSourceFiles = @(Get-ChildItem -LiteralPath $sourceLicensePath -Recurse -File | Where-Object Name -ne 'SHA256SUMS.json')
$manifestPaths = @($sourceManifest | ForEach-Object path | Sort-Object)
$actualPaths = @($actualSourceFiles | ForEach-Object { [IO.Path]::GetRelativePath($sourceLicensePath, $_.FullName).Replace('\', '/') } | Sort-Object)
if (-not $sourceManifest.Count -or (Compare-Object $manifestPaths $actualPaths)) {
    throw 'The Qt WebEngine source license-material inventory differs from its pinned manifest.'
}
foreach ($entry in $sourceManifest) {
    if ([IO.Path]::IsPathRooted($entry.path) -or $entry.path.Split('/') -contains '..') {
        throw "Unsafe path in Qt WebEngine source license-material manifest: $($entry.path)"
    }
    $file = Join-Path $sourceLicensePath ($entry.path.Replace('/', '\'))
    if ((Get-Item -LiteralPath $file).Length -ne $entry.bytes -or
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Qt WebEngine source license material failed SHA-256 verification: $($entry.path)"
    }
}
if (-not (Test-Path -LiteralPath (Join-Path $distributionPath 'main.exe') -PathType Leaf)) {
    throw 'Distribution must point to an existing Lightbrowse.dist folder.'
}
if (Test-Path -LiteralPath $destinationPath) {
    throw 'Destination must be a new candidate folder.'
}
$relativeDestination = [IO.Path]::GetRelativePath($distributionPath, $destinationPath)
if (-not [IO.Path]::IsPathRooted($relativeDestination) -and
    $relativeDestination -ne '..' -and -not $relativeDestination.StartsWith('..\')) {
    throw 'Destination must be outside the source distribution.'
}

$output = Join-Path $destinationPath 'Lightbrowse.dist'
$sdkFiles = Join-Path $destinationPath 'sdk-materials'
New-Item -ItemType Directory -Path $sdkFiles | Out-Null
$binaries = @('bin/Qt6WebEngineCore.dll', 'bin/Qt6WebEngineWidgets.dll', 'bin/QtWebEngineProcess.exe')
$sevenZipCommand = Get-Command 7z.exe -ErrorAction SilentlyContinue
$sevenZipPath = if ($sevenZipCommand) { $sevenZipCommand.Source } else { $null }
if (-not $sevenZipPath -and $env:ProgramFiles) {
    $candidateSevenZip = Join-Path $env:ProgramFiles '7-Zip/7z.exe'
    if (Test-Path -LiteralPath $candidateSevenZip -PathType Leaf) {
        $sevenZipPath = $candidateSevenZip
    }
}
if (-not $sevenZipPath) {
    throw '7-Zip is required to extract the Qt WebEngine SDK archive.'
}
& $sevenZipPath x -y "-o$sdkFiles" $archivePath @binaries resources translations/qtwebengine_locales sbom | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Could not extract Qt SDK files with 7-Zip (exit $LASTEXITCODE)."
}
& robocopy.exe $distributionPath $output /E /NFL /NDL /NJH /NJS /NP
if ($LASTEXITCODE -ge 8) {
    throw "Could not copy Lightbrowse distribution (robocopy exit $LASTEXITCODE)."
}
Assert-TreeMatches `
    -Source $distributionPath `
    -Destination $output `
    -Description 'Base application distribution copy' | Out-Null

$resources = @(Get-ChildItem -LiteralPath (Join-Path $sdkFiles 'resources') -File |
    Where-Object {
        $_.Name -NotLike '*.debug.bin' -and
        $_.Name -NotLike '*.debug.pak' -and
        $_.Name -ne 'qtwebengine_devtools_resources.debug.pak' -and
        $_.Name -ne 'qtwebengine_devtools_resources.pak'
    })
$rootFiles = @(Get-Item -LiteralPath ($binaries | ForEach-Object { Join-Path $sdkFiles $_ })) + $resources
$localePath = 'translations/qtwebengine_locales'
$locales = @(Get-ChildItem -LiteralPath (Join-Path $sdkFiles $localePath) -File -Filter '*.pak')
$localeOutput = Join-Path $output "PySide6/$localePath"
$oldLocaleNames = @(Get-ChildItem -LiteralPath $localeOutput -File -Filter '*.pak' | Select-Object -ExpandProperty Name)
if (Compare-Object ($locales.Name | Sort-Object) ($oldLocaleNames | Sort-Object)) {
    throw 'The Qt SDK and application have different locale inventories.'
}
foreach ($group in @(@{Files = $rootFiles; Path = $output}, @{Files = $locales; Path = $localeOutput})) {
    foreach ($file in $group.Files) {
        $target = Join-Path $group.Path $file.Name
        Copy-Item -LiteralPath $file.FullName -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
            throw "SDK file failed verification: $target"
        }
    }
}

# Carry the matching official source license texts and generated dependency SBOMs
# beside the runnable payload so downstream reviewers can map third-party terms.
$qtLicenseOutput = Join-Path $output 'licenses/QtWebEngine'
New-Item -ItemType Directory -Path $qtLicenseOutput -Force | Out-Null
foreach ($license in @(
    @{Source = 'LICENSE.md'; Name = 'QtWebEngine-LICENSE.md'},
    @{Source = 'LICENSE.Chromium'; Name = 'QtWebEngine-LICENSE.Chromium'},
    @{Source = 'chromium/LICENSE'; Name = 'Chromium-LICENSE'},
    @{Source = 'chromium/LICENSE.chromium_os'; Name = 'Chromium-LICENSE.chromium_os'}
)) {
    $source = Join-Path $sourceLicensePath $license.Source
    $target = Join-Path $qtLicenseOutput $license.Name
    Copy-Item -LiteralPath $source -Destination $target -Force
    if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source).Hash) {
        throw "Qt license file failed verification: $target"
    }
}
$licenseDirectory = Join-Path $qtLicenseOutput 'LICENSES'
New-Item -ItemType Directory -Path $licenseDirectory -Force | Out-Null
Get-ChildItem -LiteralPath (Join-Path $sourceLicensePath 'LICENSES') -File | Copy-Item -Destination $licenseDirectory -Force
$spdxOutput = Join-Path $qtLicenseOutput 'SPDX'
New-Item -ItemType Directory -Path $spdxOutput -Force | Out-Null
Get-ChildItem -LiteralPath (Join-Path $sdkFiles 'sbom') -Recurse -File | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath((Join-Path $sdkFiles 'sbom'), $_.FullName)
    $target = Join-Path $spdxOutput $relative
    New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
    Copy-Item -LiteralPath $_.FullName -Destination $target -Force
}
$licenseCount = Assert-TreeMatches `
    -Source (Join-Path $sourceLicensePath 'LICENSES') `
    -Destination $licenseDirectory `
    -Description 'Qt WebEngine license text'
$sbomCount = Assert-TreeMatches `
    -Source (Join-Path $sdkFiles 'sbom') `
    -Destination $spdxOutput `
    -Description 'Qt WebEngine SPDX/SBOM'
$qtReadme = @'
The license texts were extracted from the Qt WebEngine 6.140.0 source archive candidate, whose URL and SHA-256 are recorded in SOURCE-CANDIDATE.txt. The packaged WebEngine binary has not been established as corresponding to this source archive. Their source copies and SHA-256 manifest are maintained in the Lightbrowse repository under licenses/QtWebEngine/source-materials/.
The SPDX files enumerate third-party packages and extracted license data for the SDK build. They are provided for attribution and review; their presence alone is not a legal clearance or proof that every notice/source-offer requirement is met. See the Lightbrowse packaging documentation before redistribution.
'@
Set-Content -LiteralPath (Join-Path $qtLicenseOutput 'README.txt') -Value $qtReadme -Encoding utf8
$sourceCandidateNotice = @'
Qt WebEngine 6.140.0 upstream source archive candidate

Official source archive: https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz
SHA-256: 82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3

This is a hash-verified upstream source archive reference for the separately staged official Qt WebEngine SDK runtime. The SDK DLL hashes are checked against the official SDK archive, and the reviewed SDK SPDX records align with this source release. The original PySide wheel's WebEngine binary has a different Chromium version; the staged package replaces that binary. This pointer is not a durable source offer or recipient relinking kit and does not establish that all source, relinking, modification-notice, or other redistribution obligations have been met. See the package review documentation before redistribution.
'@
Set-Content -LiteralPath (Join-Path $qtLicenseOutput 'SOURCE-CANDIDATE.txt') -Value $sourceCandidateNotice -Encoding utf8

$inventory = @(Get-ChildItem -LiteralPath $output -Recurse -File | Sort-Object FullName | ForEach-Object {
    [ordered]@{
        path = [IO.Path]::GetRelativePath($output, $_.FullName).Replace('\', '/')
        bytes = $_.Length
        sha256 = (Get-FileHash -LiteralPath $_.FullName).Hash.ToLowerInvariant()
    }
})
ConvertTo-Json -InputObject $inventory -Depth 3 |
    Set-Content -LiteralPath (Join-Path $destinationPath 'package-inventory.json') -Encoding utf8
Write-Output "Verified $($rootFiles.Count) SDK binaries/resources, $($locales.Count) locales, $licenseCount license texts and $sbomCount SPDX/SBOM files in $output"
