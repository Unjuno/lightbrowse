[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'Programs\Lightbrowse'),
    [switch]$SkipShortcut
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

$packageRoot = Get-FullPath (Split-Path -Parent $MyInvocation.MyCommand.Path)
$targetRoot = Assert-AllowedInstallRoot $InstallRoot
$sourceApplication = Join-Path $packageRoot 'main.exe'
if (-not (Test-Path -LiteralPath $sourceApplication -PathType Leaf)) {
    throw "Lightbrowse package executable was not found: $sourceApplication"
}
if (Test-Path -LiteralPath $targetRoot) {
    throw "Install destination already exists; uninstall the existing copy first: $targetRoot"
}

New-Item -ItemType Directory -Path $targetRoot -Force | Out-Null
try {
    Get-ChildItem -LiteralPath $packageRoot -Force | Copy-Item -Destination $targetRoot -Recurse -Force
    $installedApplication = Join-Path $targetRoot 'main.exe'
    if (-not (Test-Path -LiteralPath $installedApplication -PathType Leaf)) {
        throw 'The installed package is missing main.exe.'
    }
    Set-Content -LiteralPath (Join-Path $targetRoot '.lightbrowse-install-marker') -Value 'lightbrowse-install-v1' -Encoding ascii

    if (-not $SkipShortcut) {
        $menuRoot = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Lightbrowse'
        New-Item -ItemType Directory -Path $menuRoot -Force | Out-Null
        $shortcutPath = Join-Path $menuRoot 'Lightbrowse.lnk'
        $shell = New-Object -ComObject WScript.Shell
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $shortcut.TargetPath = $installedApplication
        $shortcut.WorkingDirectory = $targetRoot
        $shortcut.IconLocation = "$installedApplication,0"
        $shortcut.Description = 'Lightbrowse local voice-controlled browser'
        $shortcut.Save()
    }
} catch {
    throw "Lightbrowse installation did not finish. Review the partial folder before removing it: $targetRoot. $($_.Exception.Message)"
}

Write-Output "Installed Lightbrowse to: $targetRoot"
Write-Output 'Model files remain in the separate per-user model store and are not removed by uninstall.'
