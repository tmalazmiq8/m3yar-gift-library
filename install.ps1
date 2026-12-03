# Installer for Windows (PowerShell). Safe: never deletes or overwrites existing skills.
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$SK = Join-Path $env:USERPROFILE ".claude\skills"
$LIB = Join-Path $env:USERPROFILE "m3yar-library"
New-Item -ItemType Directory -Force -Path $SK, $LIB | Out-Null
$added = 0; $skipped = 0
Get-ChildItem (Join-Path $Here "skills") -Directory | ForEach-Object {
  Get-ChildItem $_.FullName -Directory | ForEach-Object {
    $dest = Join-Path $SK $_.Name
    if (Test-Path $dest) { $skipped++ } else { Copy-Item $_.FullName $dest -Recurse; $added++ }
  }
}
Copy-Item (Join-Path $Here "perfume-library"), (Join-Path $Here "sound-library") $LIB -Recurse -Force
Copy-Item (Join-Path $Here "m3yar-logo.png") $LIB -Force
# our own perfume skill is always refreshed so updates arrive
$ps = Join-Path $SK "perfume-library"; if (Test-Path $ps) { Remove-Item $ps -Recurse -Force }
Copy-Item (Join-Path $Here "skills\07-perfume\perfume-library") $ps -Recurse
$FD = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
New-Item -ItemType Directory -Force -Path $FD | Out-Null
Get-ChildItem (Join-Path $Here "fonts") -Filter *.ttf | ForEach-Object {
  Copy-Item $_.FullName $FD -Force
  New-ItemProperty -Path "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts" -Name "$($_.BaseName) (TrueType)" -Value (Join-Path $FD $_.Name) -PropertyType String -Force | Out-Null
}
Write-Host "Skills added: $added | already there (kept): $skipped"
Write-Host "Perfume library + sounds: $LIB"
Write-Host "Done. Open a NEW Claude Code session."
