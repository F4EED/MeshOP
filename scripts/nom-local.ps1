# Démarre l'annonce mDNS de meshop.local pour la session Windows en cours.
# Le nom est aussi relancé à l'ouverture de session si le raccourci de démarrage est présent.

$ErrorActionPreference = "Stop"
$pythonw = (Get-Command pythonw -ErrorAction Stop).Source
$mdns = Join-Path $PSScriptRoot "meshop_mdns.py"
$startup = Join-Path ([Environment]::GetFolderPath("Startup")) "MeshOP-mdns.cmd"

Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -and $_.CommandLine.Contains("meshop_mdns.py") } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

@(
  "@echo off"
  "start `"`" /B `"$pythonw`" `"$mdns`""
) | Set-Content -Path $startup -Encoding ascii

Start-Process -FilePath $pythonw -ArgumentList "`"$mdns`"" -WorkingDirectory (Split-Path -Parent $PSScriptRoot) -WindowStyle Hidden
Write-Output "meshop.local est annoncé sur le réseau local."
