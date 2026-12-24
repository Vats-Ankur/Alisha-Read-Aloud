# Build the Word/Outlook desktop add-in with the C# compiler that ships with Windows.
#   powershell -ExecutionPolicy Bypass -File tools\build_office_desktop.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root 'office-addin\desktop'
$out = Join-Path $root 'dist\office-desktop'
$fw = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
New-Item -ItemType Directory -Force $out | Out-Null

# File and product version from read_aloud/__init__.py, the one place the version is set.
$version = (Select-String -Path (Join-Path $root 'read_aloud\__init__.py') -Pattern '__version__ = "([^"]+)"').Matches[0].Groups[1].Value
$gen = Join-Path $root 'build'
New-Item -ItemType Directory -Force $gen | Out-Null
$versionCs = Join-Path $gen 'AddinVersion.cs'
@"
[assembly: System.Reflection.AssemblyFileVersion("$version.0")]
[assembly: System.Reflection.AssemblyInformationalVersion("$version")]
"@ | Set-Content -Encoding utf8 $versionCs

& "$fw\csc.exe" /nologo /target:library /platform:anycpu /optimize+ `
    "/out:$out\ReadAloudOfficeAddin.dll" `
    "/reference:$fw\Microsoft.CSharp.dll" "/reference:$fw\System.Core.dll" `
    "/reference:$fw\System.Drawing.dll" "/reference:$fw\System.Windows.Forms.dll" `
    "/resource:$src\icon32.png,icon32.png" `
    "$src\ReadAloudOfficeAddin.cs" $versionCs
if ($LASTEXITCODE -ne 0) { throw "C# build failed" }
Write-Output "Built $out\ReadAloudOfficeAddin.dll ($version)"
