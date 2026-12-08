param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$SourceArchive,
    [string]$PySide6SourceArchive,
    [string]$SourceArchiveDirectory
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$sourceUrl = 'https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz'
$sourceName = 'qtwebengine-everywhere-src-6.140.0.tar.xz'
$expectedSha256 = '82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3'
$pysideSourceUrl = 'https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz'
$pysideSourceName = 'pyside-setup-everywhere-src-6.12.0.tar.xz'
$pysideExpectedSha256 = '099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751'
$qtModuleSources = @(
    [pscustomobject]@{ Name = 'qtbase-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtbase-everywhere-src-6.12.0.tar.xz'; Sha256 = 'a951bd163c7b80fc6b8c88d7668fb56abf91c152373e13c10666763238131307'; Covers = 'Qt Core, Gui, Network, OpenGL, PrintSupport, Test, Widgets' },
    [pscustomobject]@{ Name = 'qtdeclarative-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtdeclarative-everywhere-src-6.12.0.tar.xz'; Sha256 = '311f3a2603e1973bb59baef9dfa740a376de713157d4782ee043681e889c9260'; Covers = 'Qt Qml, QmlMeta, QmlModels, QmlWorkerScript, Quick, QuickWidgets' },
    [pscustomobject]@{ Name = 'qtimageformats-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtimageformats-everywhere-src-6.12.0.tar.xz'; Sha256 = '0943132b5db8de6b6a7f1d162682173e8763c7ed94e80fd39113292845f67762'; Covers = 'Qt image format plugins' },
    [pscustomobject]@{ Name = 'qtsvg-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtsvg-everywhere-src-6.12.0.tar.xz'; Sha256 = 'e4ab39534ec97987b1b9b60ef7f4d3253d5912a69f8c713a01753174a4029331'; Covers = 'Qt SVG' },
    [pscustomobject]@{ Name = 'qtpositioning-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtpositioning-everywhere-src-6.12.0.tar.xz'; Sha256 = 'b060d410fac7413b05a0e7938bbf3325f7ad08d7df14af3956270f0696e76763'; Covers = 'Qt Positioning' },
    [pscustomobject]@{ Name = 'qtwebchannel-everywhere-src-6.12.0.tar.xz'; Url = 'https://download.qt.io/archive/qt/6.12/6.12.0/submodules/qtwebchannel-everywhere-src-6.12.0.tar.xz'; Sha256 = '9afdfb64855b33c1cc16a4fdce69a556876f0d5b9df79d88de7306ffa2dca327'; Covers = 'Qt WebChannel' }
)
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $outputPath) {
    throw "Output directory must not already exist: $outputPath"
}
New-Item -ItemType Directory -Path $outputPath | Out-Null

$archivePath = Join-Path $outputPath $sourceName
if ($SourceArchive) {
    $sourceArchivePath = (Resolve-Path -LiteralPath $SourceArchive).Path
    Copy-Item -LiteralPath $sourceArchivePath -Destination $archivePath
} else {
    $curl = (Get-Command curl.exe -ErrorAction Stop).Source
    & $curl --fail --location --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 2700 --output $archivePath $sourceUrl
    if ($LASTEXITCODE -ne 0) {
        throw "Qt WebEngine source archive download failed (curl exit $LASTEXITCODE)."
    }
}

$actualSha256 = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualSha256 -ne $expectedSha256) {
    throw "Qt WebEngine source archive SHA-256 mismatch: $actualSha256"
}

$pysideArchivePath = Join-Path $outputPath $pysideSourceName
if ($PySide6SourceArchive) {
    $pysideSourceArchivePath = (Resolve-Path -LiteralPath $PySide6SourceArchive).Path
    Copy-Item -LiteralPath $pysideSourceArchivePath -Destination $pysideArchivePath
} else {
    $curl = (Get-Command curl.exe -ErrorAction Stop).Source
    & $curl --fail --location --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 900 --output $pysideArchivePath $pysideSourceUrl
    if ($LASTEXITCODE -ne 0) {
        throw "Qt for Python source archive download failed (curl exit $LASTEXITCODE)."
    }
}

$pysideActualSha256 = (Get-FileHash -LiteralPath $pysideArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($pysideActualSha256 -ne $pysideExpectedSha256) {
    throw "Qt for Python source archive SHA-256 mismatch: $pysideActualSha256"
}

$moduleMetadata = [System.Collections.Generic.List[string]]::new()
foreach ($source in $qtModuleSources) {
    $modulePath = Join-Path $outputPath $source.Name
    if ($SourceArchiveDirectory) {
        $providedPath = Join-Path (Resolve-Path -LiteralPath $SourceArchiveDirectory).Path $source.Name
        if (-not (Test-Path -LiteralPath $providedPath -PathType Leaf)) {
            throw "Provided Qt module source archive is missing: $providedPath"
        }
        Copy-Item -LiteralPath $providedPath -Destination $modulePath
    } else {
        $curl = (Get-Command curl.exe -ErrorAction Stop).Source
        & $curl --fail --location --retry 3 --retry-delay 2 --connect-timeout 30 --max-time 1800 --output $modulePath $source.Url
        if ($LASTEXITCODE -ne 0) {
            throw "Qt module source archive download failed: $($source.Name) (curl exit $LASTEXITCODE)."
        }
    }
    $moduleSha256 = (Get-FileHash -LiteralPath $modulePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($moduleSha256 -ne $source.Sha256) {
        throw "Qt module source archive SHA-256 mismatch for $($source.Name): $moduleSha256"
    }
    $moduleMetadata.Add("$($source.Name): SHA-256 $moduleSha256; covers $($source.Covers)")
    Write-Output "Verified Qt module source archive: $modulePath ($moduleSha256)"
}

$metadata = @"
Component: Qt/PySide upstream source archive candidates for review

Qt WebEngine 6.140.0:
Archive: $sourceName
Source: $sourceUrl
SHA-256: $actualSha256
Covers: Qt WebEngine and Qt PDF modules

Qt for Python / PySide6 6.12.0:
Archive: $pysideSourceName
Source: $pysideSourceUrl
SHA-256: $pysideActualSha256

Retrieved UTC: $([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ'))

These hash-pinned upstream source archives are evidence for the named
components only. Qt modules:
$($moduleMetadata -join "`n")

These archives are hash-verified upstream source candidates. Exact binary-to-source
correspondence is not established by this manifest. The archives do not replace
the exact binary-to-source and license crosswalk, any additional third-party build
inputs and notices, recipient relinking instructions, installation information,
or legal clearance.
"@
Set-Content -LiteralPath (Join-Path $outputPath 'SOURCE-ARCHIVE-METADATA.txt') -Value $metadata -Encoding utf8
Write-Output "Verified Qt WebEngine source archive: $archivePath ($actualSha256)"
Write-Output "Verified Qt for Python source archive: $pysideArchivePath ($pysideActualSha256)"
