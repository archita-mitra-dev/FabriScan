$ErrorActionPreference = 'Stop'
$base = if ($env:FABRISCAN_TEST_URL) { $env:FABRISCAN_TEST_URL.TrimEnd('/') } else { 'http://127.0.0.1:8000' }
$root = $PSScriptRoot
$ui = Invoke-WebRequest -Uri "$base/" -UseBasicParsing
if ($ui.StatusCode -ne 200 -or -not $ui.Content.Contains('id="root"')) { throw 'Local frontend smoke check failed.' }
Write-Host '[PASS] Frontend is served locally.'

$health = Invoke-WebRequest -Uri "$base/api/v1/health/live" -UseBasicParsing
if ($health.StatusCode -ne 200) { throw 'Local backend liveness check failed.' }
Write-Host '[PASS] Backend liveness endpoint responds.'

$model = Invoke-WebRequest -Uri "$base/api/v1/system/models/FS-SEG-1.0.0/artifact" -UseBasicParsing
if ($model.StatusCode -ne 200 -or $model.RawContentLength -lt 1024) { throw 'Local ONNX artifact endpoint failed.' }
Write-Host "[PASS] Local ONNX artifact served ($($model.RawContentLength) bytes)."

$assets = Join-Path $root 'Frontend\dist\assets'
if (-not (Get-ChildItem -LiteralPath $assets -Filter 'ort-wasm-simd-threaded.jsep-*.wasm' -File)) { throw 'Bundled ONNX Runtime WASM is missing.' }
if (-not (Get-ChildItem -LiteralPath $assets -Filter 'ort-wasm-simd-threaded.jsep-*.mjs' -File)) { throw 'Bundled ONNX Runtime module is missing.' }
Write-Host '[PASS] ONNX Runtime WASM and module assets are bundled.'

Push-Location (Join-Path $root 'Backend')
try {
  $python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
  $testCode = @'
import asyncio
from app.actuator.mock_gateway import MockActuatorGateway

async def run():
    gateway = MockActuatorGateway(simulate_latency_ms=0)
    await gateway.connect()
    result = await gateway.trigger_rejection("offline-test", 250)
    assert result["acknowledged"] and result["status"] == "ACKNOWLEDGED"
    await gateway.disconnect()

asyncio.run(run())
'@
  $testCode | & $python -
  if ($LASTEXITCODE -ne 0) { throw 'Mock actuator check failed.' }
} finally { Pop-Location }
Write-Host '[PASS] Mock actuator simulation acknowledges a test pulse.'
