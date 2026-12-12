$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backend = Join-Path $root 'Backend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Offline installation is incomplete; run install-offline.ps1 first.' }
if (-not (Test-Path (Join-Path $root 'Frontend\dist\index.html'))) { throw 'Frontend build missing; run prepare-offline-deps.ps1 first.' }
if (-not (Test-Path (Join-Path $root 'AI\models\FS-SEG-1.0.0\model.onnx'))) { throw 'Local ONNX model is missing.' }
Set-Location $backend
$env:APP_ENV = 'production'
$env:APP_HOST = '127.0.0.1'
$env:APP_PORT = if ($env:FABRISCAN_PORT) { $env:FABRISCAN_PORT } else { '8000' }
$env:DATABASE_URL = 'sqlite+aiosqlite:///./fabriscan.db'
$env:DATABASE_SYNC_URL = 'sqlite:///./fabriscan.db'
$env:ACTUATOR_MODE = 'mock'
& $python -m uvicorn app.main:app --host $env:APP_HOST --port ([int]$env:APP_PORT)
