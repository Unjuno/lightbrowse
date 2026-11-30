[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PackageRoot,

    [Parameter(Mandatory = $true)]
    [string]$OutputCsv
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path -LiteralPath $PackageRoot).Path.TrimEnd([char[]]@('\', '/'))
if (-not (Test-Path -LiteralPath $root -PathType Container)) {
    throw "PackageRoot must be a directory: $PackageRoot"
}

$output = [System.IO.Path]::GetFullPath($OutputCsv)
$outputParent = Split-Path -Parent $output
if (-not (Test-Path -LiteralPath $outputParent -PathType Container)) {
    throw "Output directory does not exist: $outputParent"
}
$packagePrefix = $root + [System.IO.Path]::DirectorySeparatorChar
if ($output.StartsWith($packagePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'OutputCsv must be outside PackageRoot so the inspected package remains unchanged.'
}
if (Test-Path -LiteralPath $output) {
    throw "Refusing to overwrite an existing audit report: $output"
}

$extensions = @('.dll', '.pyd', '.exe')
$files = @(Get-ChildItem -LiteralPath $root -Recurse -File | Where-Object {
    $extensions -contains $_.Extension.ToLowerInvariant()
} | Sort-Object FullName)

$records = foreach ($file in $files) {
    $signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
    [pscustomobject]@{
        path = $file.FullName.Substring($root.Length + 1)
        bytes = $file.Length
        sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        authenticode_status = $signature.Status.ToString()
        signer_subject = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { '' }
        signer_thumbprint = if ($signature.SignerCertificate) { $signature.SignerCertificate.Thumbprint } else { '' }
    }
}

$records | Export-Csv -LiteralPath $output -NoTypeInformation -Encoding utf8
Write-Output "Native binary files: $($records.Count)"
$records | Group-Object authenticode_status | Sort-Object Name | ForEach-Object {
    Write-Output ("Authenticode {0}: {1}" -f $_.Name, $_.Count)
}
Write-Output "Inventory: $output"
Write-Output 'Authenticode status records signature provenance only; it does not determine license compliance.'
