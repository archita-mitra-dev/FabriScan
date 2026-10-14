$ErrorActionPreference = 'Stop'

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found at '$python'. Create it and install Backend requirements first."
}

Set-Location $PSScriptRoot
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite+aiosqlite:///./fabriscan_dev.db'
$env:DATABASE_SYNC_URL = 'sqlite:///./fabriscan_dev.db'

& $python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
exit $LASTEXITCODE
