param(
    [Parameter(Mandatory)][string]$Distribution,
    [Parameter(Mandatory)][string]$SdkArchive,
    [Parameter(Mandatory)][string]$SourceArchive,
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
$sourceArchivePath = (Resolve-Path -LiteralPath $SourceArchive).Path
$destinationPath = [IO.Path]::GetFullPath($Destination)
$expectedArchiveHash = '42cb94baf8f9d29a9e8f5710baab6ee036dc32d23053953257aac8fd9a22f39f'
$expectedSourceArchiveHash = '82352854A1D01DFE6ABEEFAF023554E4722C1D7DF48BA3CE0078F6C0A9C7E1A3'
if ((Get-FileHash -LiteralPath $archivePath).Hash -ne $expectedArchiveHash) {
    throw 'Expected the Qt WebEngine 6.140.0 Windows x64 MSVC 2022 archive.'
}
if ((Get-FileHash -LiteralPath $sourceArchivePath).Hash -ne $expectedSourceArchiveHash) {
    throw 'Expected the matching Qt WebEngine 6.140.0 source archive.'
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
$sourceFiles = Join-Path $destinationPath 'source-materials'
New-Item -ItemType Directory -Path $sdkFiles | Out-Null
New-Item -ItemType Directory -Path $sourceFiles | Out-Null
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
$sourceMembers = @(
    'qtwebengine-everywhere-src-6.140.0/LICENSE.md',
    'qtwebengine-everywhere-src-6.140.0/LICENSE.Chromium',
    'qtwebengine-everywhere-src-6.140.0/LICENSES',
    'qtwebengine-everywhere-src-6.140.0/src/3rdparty/chromium/LICENSE',
    'qtwebengine-everywhere-src-6.140.0/src/3rdparty/chromium/LICENSE.chromium_os'
)
& tar.exe -xf $sourceArchivePath -C $sourceFiles @sourceMembers
if ($LASTEXITCODE -ne 0) {
    throw "Could not extract Qt source license materials (tar exit $LASTEXITCODE)."
}
& robocopy.exe $distributionPath $output /E /NFL /NDL /NJH /NJS /NP
if ($LASTEXITCODE -ge 8) {
    throw "Could not copy Lightbrowse distribution (robocopy exit $LASTEXITCODE)."
}

$resources = @(Get-ChildItem -LiteralPath (Join-Path $sdkFiles 'resources') -File |
    Where-Object Name -NotLike '*.debug.bin')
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
    @{Source = 'qtwebengine-everywhere-src-6.140.0/LICENSE.md'; Name = 'QtWebEngine-LICENSE.md'},
    @{Source = 'qtwebengine-everywhere-src-6.140.0/LICENSE.Chromium'; Name = 'QtWebEngine-LICENSE.Chromium'},
    @{Source = 'qtwebengine-everywhere-src-6.140.0/src/3rdparty/chromium/LICENSE'; Name = 'Chromium-LICENSE'},
    @{Source = 'qtwebengine-everywhere-src-6.140.0/src/3rdparty/chromium/LICENSE.chromium_os'; Name = 'Chromium-LICENSE.chromium_os'}
)) {
    $source = Join-Path $sourceFiles $license.Source
    $target = Join-Path $qtLicenseOutput $license.Name
    Copy-Item -LiteralPath $source -Destination $target -Force
    if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source).Hash) {
        throw "Qt license file failed verification: $target"
    }
}
$licenseDirectory = Join-Path $qtLicenseOutput 'LICENSES'
Copy-Item -LiteralPath (Join-Path $sourceFiles 'qtwebengine-everywhere-src-6.140.0/LICENSES') -Destination $licenseDirectory -Recurse
$spdxOutput = Join-Path $qtLicenseOutput 'SPDX'
Copy-Item -LiteralPath (Join-Path $sdkFiles 'sbom') -Destination $spdxOutput -Recurse
$licenseCount = Assert-TreeMatches `
    -Source (Join-Path $sourceFiles 'qtwebengine-everywhere-src-6.140.0/LICENSES') `
    -Destination $licenseDirectory `
    -Description 'Qt WebEngine license text'
$sbomCount = Assert-TreeMatches `
    -Source (Join-Path $sdkFiles 'sbom') `
    -Destination $spdxOutput `
    -Description 'Qt WebEngine SPDX/SBOM'
$qtReadme = @'
These materials were copied from the hash-verified Qt WebEngine 6.140.0 Windows SDK and matching source archive.
The SPDX files enumerate third-party packages and extracted license data for the SDK build. They are provided for attribution and review; their presence alone is not a legal clearance or proof that every notice/source-offer requirement is met. See the Lightbrowse packaging documentation before redistribution.
'@
Set-Content -LiteralPath (Join-Path $qtLicenseOutput 'README.txt') -Value $qtReadme -Encoding utf8
$matchingSourceNotice = @'
Qt WebEngine 6.140.0 corresponding source archive

Official source archive: https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz
SHA-256: 82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3

This identifies the matching upstream source archive for review and reproducible retrieval. It does not by itself establish that every source-offer, relinking, modification-notice, or other redistribution obligation for the complete application package has been met. See the package review documentation before redistribution.
'@
Set-Content -LiteralPath (Join-Path $qtLicenseOutput 'CORRESPONDING-SOURCE.txt') -Value $matchingSourceNotice -Encoding utf8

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
