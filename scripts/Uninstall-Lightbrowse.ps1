[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'Programs\Lightbrowse')
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-FullPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { throw 'Install path is empty.' }
    return [System.IO.Path]::GetFullPath($Path).TrimEnd([char[]]@('\', '/'))
}

function Assert-AllowedInstallRoot([string]$Path) {
    $full = Get-FullPath $Path
    $programs = Get-FullPath (Join-Path $env:LOCALAPPDATA 'Programs')
    $expected = Get-FullPath (Join-Path $programs 'Lightbrowse')
    $temp = Get-FullPath ([System.IO.Path]::GetTempPath())
    $parent = Get-FullPath (Split-Path -Parent $full)
    if (-not ($full.Equals($expected, [StringComparison]::OrdinalIgnoreCase) -or
              $parent.Equals($temp, [StringComparison]::OrdinalIgnoreCase))) {
        throw 'InstallRoot must be the per-user Lightbrowse program folder or a direct child of the current temp directory.'
    }
    return $full
}

$targetRoot = Assert-AllowedInstallRoot $InstallRoot
$marker = Join-Path $targetRoot '.lightbrowse-install-marker'
$installedApplication = Join-Path $targetRoot 'main.exe'
if (-not (Test-Path -LiteralPath $targetRoot -PathType Container) -or
    -not (Test-Path -LiteralPath $marker -PathType Leaf) -or
    (Get-Content -LiteralPath $marker -Raw).Trim() -ne 'lightbrowse-install-v1' -or
    -not (Test-Path -LiteralPath $installedApplication -PathType Leaf)) {
    throw "Refusing to remove an unverified Lightbrowse installation: $targetRoot"
}

$menuRoot = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Lightbrowse'
$shortcutPath = Join-Path $menuRoot 'Lightbrowse.lnk'
if (Test-Path -LiteralPath $shortcutPath -PathType Leaf) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    if ((Get-FullPath $shortcut.TargetPath).Equals((Get-FullPath $installedApplication), [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $shortcutPath -Force
    }
}
if ((Test-Path -LiteralPath $menuRoot -PathType Container) -and
    -not (Get-ChildItem -LiteralPath $menuRoot -Force | Select-Object -First 1)) {
    Remove-Item -LiteralPath $menuRoot -Force
}

# Only recurse after the destination, marker, and executable have been verified above.
Remove-Item -LiteralPath $targetRoot -Recurse -Force
Write-Output "Removed Lightbrowse application files from: $targetRoot"
Write-Output 'The per-user model store was preserved.'
