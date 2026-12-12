$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$wheelhouse = Join-Path $root 'wheelhouse'
New-Item -ItemType Directory -Force -Path $wheelhouse | Out-Null
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw 'Install Python 3.11 on this preparation machine first.' }
$version = & $python.Source -c 'import sys; print(sys.version_info[0], sys.version_info[1], sep=chr(46))'
if ($version -ne '3.11') { throw "Python 3.11 is required to prepare the matching offline wheelhouse; found $version." }
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'The offline wheelhouse requires Windows x64 (AMD64).' }
& $python.Source -m pip download --only-binary=:all: --dest $wheelhouse -r (Join-Path $root 'Backend\requirements-offline.txt')
if ($LASTEXITCODE -ne 0) { throw 'Python wheel download failed.' }
Push-Location (Join-Path $root 'Frontend')
try {
  npm ci
  if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
  npm run build
  if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
} finally { Pop-Location }
& (Join-Path $root 'package-offline.ps1')
Write-Host 'Prepared OfflineBundle. Copy that folder to the USB drive.'
