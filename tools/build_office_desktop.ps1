# Build the Word/Outlook desktop add-in with the C# compiler that ships with Windows.
#   powershell -ExecutionPolicy Bypass -File tools\build_office_desktop.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root 'office-addin\desktop'
$out = Join-Path $root 'dist\office-desktop'
$fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
New-Item -ItemType Directory -Force $out | Out-Null

& "$fw\csc.exe" /nologo /target:library /platform:anycpu /optimize+ `
    "/out:$out\AlishaOfficeAddin.dll" `
    "/reference:$fw\Microsoft.CSharp.dll" "/reference:$fw\System.Core.dll" `
    "/reference:$fw\System.Drawing.dll" "/reference:$fw\System.Windows.Forms.dll" `
    "/resource:$src\icon32.png,icon32.png" `
    "$src\AlishaOfficeAddin.cs"
if ($LASTEXITCODE -ne 0) { throw "C# build failed" }
Write-Output "Built $out\AlishaOfficeAddin.dll"
