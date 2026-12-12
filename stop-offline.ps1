$port = if ($env:FABRISCAN_PORT) { [int]$env:FABRISCAN_PORT } else { 8000 }
$connection = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
  Where-Object { $_.LocalAddress -eq '127.0.0.1' } | Select-Object -First 1
if (-not $connection) { Write-Host "FabriScan is not listening on 127.0.0.1:$port."; exit 0 }
$process = Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
if (-not $process -or $process.ProcessName -notin @('python', 'pythonw')) {
  throw 'Port 8000 is owned by a process that does not look like the FabriScan Python server; stopping was cancelled.'
}
Stop-Process -Id $process.Id
Write-Host 'FabriScan server stopped.'
