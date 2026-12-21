<#
Register Alisha Read Aloud with Windows for the current user (no administrator rights needed):
  * File Explorer: right-click a .txt, .md, .docx or .pdf file > "Alisha Read Aloud"
    (on Windows 11 it is under "Show more options")
  * Word and classic Outlook: the desktop add-in (right-click "Alisha Read Aloud" and an "Alisha" ribbon group)
  * The launch command the add-in uses to start Alisha when it is not running
  * Optional: start Alisha when you sign in to Windows (-Autostart)

Usage:
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1              # from a source checkout
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -Exe "C:\...\Alisha_Read_Aloud.exe"
  powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -Unregister
Close Word and Outlook first: they load add-ins when they start.
#>
param(
    [string]$Exe,
    [string]$AddinDll,
    [switch]$Autostart,
    [switch]$Unregister
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$Clsid = '{5B0C4E1A-7D2F-4C8B-9A31-6E2D8F4A1C55}'
$ProgId = 'Alisha.OfficeAddin'
$AppKey = 'HKCU:\Software\Alisha Read Aloud'
$LegacyAppKey = 'HKCU:\Software\ALISHA Read-a-Loud'   # name used before 0.2.1
$Extensions = '.txt', '.md', '.docx', '.pdf'
$OfficeApps = 'Word', 'Outlook'
$RunKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'

function Remove-KeyIfPresent([string]$Path) {
    if (Test-Path -LiteralPath $Path) { Remove-Item -LiteralPath $Path -Recurse -Force }
}

function Set-Default([string]$Path, [string]$Value) {
    New-Item -Path $Path -Force | Out-Null
    Set-ItemProperty -LiteralPath $Path -Name '(default)' -Value $Value
}

if ($Unregister) {
    foreach ($ext in $Extensions) { Remove-KeyIfPresent "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\AlishaDictate" }
    foreach ($app in $OfficeApps) { Remove-KeyIfPresent "HKCU:\Software\Microsoft\Office\$app\Addins\$ProgId" }
    Remove-KeyIfPresent "HKCU:\Software\Classes\CLSID\$Clsid"
    Remove-KeyIfPresent "HKCU:\Software\Classes\$ProgId"
    Remove-KeyIfPresent $AppKey
    Remove-KeyIfPresent $LegacyAppKey
    if (Get-ItemProperty -LiteralPath $RunKey -Name 'Alisha Read Aloud' -ErrorAction SilentlyContinue) {
        Remove-ItemProperty -LiteralPath $RunKey -Name 'Alisha Read Aloud'
    }
    Write-Output 'Alisha Read Aloud has been unregistered.'
    return
}

# --- How to start Alisha -------------------------------------------------------------
if ($Exe) {
    $Exe = (Resolve-Path -LiteralPath $Exe).Path
    $launchExe, $launchArgs, $launchDir = $Exe, '', (Split-Path -Parent $Exe)
    $readCommand = "`"$Exe`" --read-file `"%1`""
    $icon = "`"$Exe`",0"
} else {
    $pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
    if (-not (Test-Path -LiteralPath $pythonw)) { throw "No virtual environment found at $pythonw. Create it first (see README)." }
    $launcher = Join-Path $root 'run_alisha.pyw'
    $launchExe, $launchArgs, $launchDir = $pythonw, "`"$launcher`"", $root
    $readCommand = "`"$pythonw`" `"$launcher`" --read-file `"%1`""
    $icon = Join-Path $root 'assets\alisha.ico'
}
Remove-KeyIfPresent $LegacyAppKey
New-Item -Path $AppKey -Force | Out-Null
Set-ItemProperty -LiteralPath $AppKey -Name LaunchExe -Value $launchExe
Set-ItemProperty -LiteralPath $AppKey -Name LaunchArgs -Value $launchArgs
Set-ItemProperty -LiteralPath $AppKey -Name LaunchDir -Value $launchDir
New-ItemProperty -LiteralPath $AppKey -Name BridgePort -Value 47821 -PropertyType DWord -Force | Out-Null

# --- File Explorer menu ------------------------------------------------------------------
foreach ($ext in $Extensions) {
    $verb = "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\AlishaDictate"
    Set-Default $verb 'Alisha Read Aloud'
    Set-ItemProperty -LiteralPath $verb -Name Icon -Value $icon
    Set-Default "$verb\command" $readCommand
}

# --- Word / Outlook desktop add-in (per-user COM registration) -----------------------------
if (-not $AddinDll) {
    $AddinDll = if ($Exe) { Join-Path (Split-Path -Parent $Exe) 'AlishaOfficeAddin.dll' } else { Join-Path $root 'dist\office-desktop\AlishaOfficeAddin.dll' }
}
if (Test-Path -LiteralPath $AddinDll) {
    $AddinDll = (Resolve-Path -LiteralPath $AddinDll).Path
    $clsKey = "HKCU:\Software\Classes\CLSID\$Clsid"
    Set-Default $clsKey 'Alisha Read Aloud Office add-in'
    Set-Default "$clsKey\ProgId" $ProgId
    Set-Default "$clsKey\Implemented Categories\{62C8FE65-4EBB-45e7-B440-6E39B2CDBF29}" ''
    $inproc = "$clsKey\InprocServer32"
    Set-Default $inproc 'mscoree.dll'
    $values = @{
        ThreadingModel = 'Both'; Class = 'Alisha.OfficeAddin.Connect'
        Assembly = 'AlishaOfficeAddin, Version=0.2.0.0, Culture=neutral, PublicKeyToken=null'
        RuntimeVersion = 'v4.0.30319'; CodeBase = ([Uri]$AddinDll).AbsoluteUri
    }
    foreach ($k in $values.Keys) { Set-ItemProperty -LiteralPath $inproc -Name $k -Value $values[$k] }
    Set-Default "HKCU:\Software\Classes\$ProgId\CLSID" $Clsid
    foreach ($app in $OfficeApps) {
        $addin = "HKCU:\Software\Microsoft\Office\$app\Addins\$ProgId"
        New-Item -Path $addin -Force | Out-Null
        Set-ItemProperty -LiteralPath $addin -Name FriendlyName -Value 'Alisha Read Aloud'
        Set-ItemProperty -LiteralPath $addin -Name Description -Value 'Read selected text aloud with Alisha'
        New-ItemProperty -LiteralPath $addin -Name LoadBehavior -Value 3 -PropertyType DWord -Force | Out-Null
    }
    $addinState = "registered for Word and Outlook ($AddinDll)"
} else {
    $addinState = "skipped: $AddinDll not found (run tools\build_office_desktop.ps1 first)"
}

# --- Start with Windows (optional) -------------------------------------------------------------
if ($Autostart) {
    Set-ItemProperty -LiteralPath $RunKey -Name 'Alisha Read Aloud' -Value "`"$launchExe`" $launchArgs".Trim()
}

Write-Output "File Explorer menu: registered for $($Extensions -join ', ')"
Write-Output "Office desktop add-in: $addinState"
Write-Output "Start with Windows: $(if ($Autostart) { 'on' } else { 'off' })"
Write-Output 'Restart Word and Outlook to load the add-in.'
