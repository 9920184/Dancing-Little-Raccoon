$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $files = Get-Content -LiteralPath assets.txt | Where-Object { $_ -and !$_.StartsWith('#') }
    $missing = @($files | Where-Object { !(Test-Path -LiteralPath $_ -PathType Leaf) })
    if ($missing.Count) { throw ("Missing build inputs (see BUILD.md): " + ($missing -join ', ')) }
    $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if (!(Test-Path -LiteralPath $csc)) { throw 'Missing .NET Framework x64 C# compiler' }
    & .\python\python.exe -I -B .\single7\pack.py
    if ($LASTEXITCODE) { throw 'Packaging failed' }
    New-Item -ItemType Directory -Path dist -Force | Out-Null
    & $csc /nologo /platform:x64 /codepage:65001 /target:winexe /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /win32icon:v7\raccoon.ico /resource:single7\app.zip,app /out:dist\LoveYou.exe single7\One.cs
    if ($LASTEXITCODE) { throw 'Compilation failed' }
    Get-FileHash -LiteralPath dist\LoveYou.exe
} finally {
    Pop-Location
}
