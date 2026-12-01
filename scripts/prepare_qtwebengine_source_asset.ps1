param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$SourceArchive,
    [string]$PySide6SourceArchive
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$sourceUrl = 'https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz'
$sourceName = 'qtwebengine-everywhere-src-6.140.0.tar.xz'
$expectedSha256 = '82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3'
$pysideSourceUrl = 'https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/pyside-setup-everywhere-src-6.12.0.tar.xz'
$pysideSourceName = 'pyside-setup-everywhere-src-6.12.0.tar.xz'
$pysideExpectedSha256 = '099c1a597cf33c1b000e11cf68a0b82d216fb802bf81726efc720394f10c7751'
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

$metadata = @"
Component: Qt LGPL source companion assets for the reviewed Windows package

Qt WebEngine 6.140.0:
Archive: $sourceName
Source: $sourceUrl
SHA-256: $actualSha256

Qt for Python / PySide6 6.12.0:
Archive: $pysideSourceName
Source: $pysideSourceUrl
SHA-256: $pysideActualSha256

Retrieved UTC: $([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ'))

These hash-pinned upstream source archives are evidence for the named
components. Keep them beside the exact application package when preparing a
public release. They do not include every Qt library used by the package, the
complete native dependency crosswalk, recipient relinking instructions,
installation information, or legal clearance.
"@
Set-Content -LiteralPath (Join-Path $outputPath 'SOURCE-ARCHIVE-METADATA.txt') -Value $metadata -Encoding utf8
Write-Output "Verified Qt WebEngine source archive: $archivePath ($actualSha256)"
Write-Output "Verified Qt for Python source archive: $pysideArchivePath ($pysideActualSha256)"
