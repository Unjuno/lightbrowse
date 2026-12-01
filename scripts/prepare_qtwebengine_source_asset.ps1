param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$SourceArchive
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$sourceUrl = 'https://download.qt.io/official_releases/qtwebengine/6.140/6.140.0/src/qtwebengine-everywhere-src-6.140.0.tar.xz'
$sourceName = 'qtwebengine-everywhere-src-6.140.0.tar.xz'
$expectedSha256 = '82352854a1d01dfe6abeefaf023554e4722c1d7df48ba3ce0078f6c0a9c7e1a3'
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

$metadata = @"
Component: Qt WebEngine 6.140.0 corresponding-source companion
Archive: $sourceName
Source: $sourceUrl
SHA-256: $actualSha256
Retrieved UTC: $([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ'))

This is the hash-pinned upstream Qt WebEngine source archive identified by the
Lightbrowse Windows review package. Keep this file beside the exact application
package when preparing a public release. It covers Qt WebEngine source only;
the complete Qt/PySide6 and native dependency crosswalk, recipient relinking
instructions, installation information, and legal review remain separate gates.
"@
Set-Content -LiteralPath (Join-Path $outputPath 'SOURCE-ARCHIVE-METADATA.txt') -Value $metadata -Encoding utf8
Write-Output "Verified Qt WebEngine source archive: $archivePath ($actualSha256)"
