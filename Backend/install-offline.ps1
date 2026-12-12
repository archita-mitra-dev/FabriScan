$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$wheelhouse = Join-Path $root 'wheelhouse'
$pythonVersion = '3.11'
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw 'Python 3.11 is required. Install it from the offline installation media first.' }
$version = & $python.Source -c 'import sys; print(sys.version_info[0], sys.version_info[1], sep=chr(46))'
if ($version -ne $pythonVersion) { throw "Python $pythonVersion is required; found $version." }
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'The prepared offline wheelhouse is built for Windows x64 (AMD64).' }
if (-not (Test-Path -LiteralPath $wheelhouse -PathType Container)) { throw "Offline wheelhouse missing: $wheelhouse" }
if (-not (Test-Path (Join-Path $root 'Frontend\dist\index.html'))) { throw 'Frontend production build is missing. Run prepare-offline-deps.ps1 on the preparation machine.' }
if (-not (Test-Path (Join-Path $root 'AI\models\FS-SEG-1.0.0\model.onnx'))) { throw 'Local ONNX model is missing.' }

$backend = Join-Path $root 'Backend'
$venvPython = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) { & $python.Source -m venv (Join-Path $backend '.venv') }
& $venvPython -m pip install --no-index --find-links $wheelhouse -r (Join-Path $backend 'requirements-offline.txt')
if ($LASTEXITCODE -ne 0) { throw 'Offline Python dependency installation failed.' }
if (-not (Test-Path (Join-Path $backend '.env'))) {
  $example = Get-Content -Raw (Join-Path $backend '.env.example')
  $secretBytes = New-Object byte[] 48
  $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $random.GetBytes($secretBytes)
  $random.Dispose()
  $secret = [Convert]::ToBase64String($secretBytes)
  $config = $example.Replace('JWT_SECRET=REPLACE_ON_INSTALL', "JWT_SECRET=$secret")
  [System.IO.File]::WriteAllText((Join-Path $backend '.env'), $config, [System.Text.UTF8Encoding]::new($false))
  Write-Host 'Created Backend\.env with a generated local JWT signing key.'
}
if (-not (Test-Path (Join-Path $backend 'fabriscan.db'))) {
  Write-Host 'First install requires the actual factory identifiers and a measured camera scale; no calibration value is guessed.'
  $env:FABRISCAN_PLANT_CODE = Read-Host 'Plant code'
  $env:FABRISCAN_LINE_ID = Read-Host 'Line ID'
  $env:FABRISCAN_STATION_ID = Read-Host 'Station ID'
  $env:FABRISCAN_SUPPLIER_CODE = Read-Host 'Supplier code'
  $env:FABRISCAN_SUPPLIER_NAME = Read-Host 'Supplier name'
  $env:FABRISCAN_BATCH_ID = Read-Host 'Initial active batch ID'
  $env:FABRISCAN_MATERIAL_GRADE = Read-Host 'Material grade'
  $env:FABRISCAN_PIXELS_PER_MM = Read-Host 'Measured camera calibration (pixels per mm)'
  $securePassword = Read-Host 'Set the initial administrator password (12+ characters)' -AsSecureString
  $passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
  try { $env:FABRISCAN_INITIAL_ADMIN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer) }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer) }
  Push-Location $backend
  try {
    & $venvPython (Join-Path $backend 'initialize_offline.py')
    if ($LASTEXITCODE -ne 0) { throw 'Local offline reference initialization failed.' }
  } finally {
    Pop-Location
    @('FABRISCAN_PLANT_CODE','FABRISCAN_LINE_ID','FABRISCAN_STATION_ID','FABRISCAN_SUPPLIER_CODE','FABRISCAN_SUPPLIER_NAME','FABRISCAN_BATCH_ID','FABRISCAN_MATERIAL_GRADE','FABRISCAN_PIXELS_PER_MM','FABRISCAN_INITIAL_ADMIN_PASSWORD') | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
  }
}
Write-Host 'Offline installation complete. Run .\start-offline.ps1.'
