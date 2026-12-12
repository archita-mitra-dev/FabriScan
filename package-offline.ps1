$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$bundle = Join-Path $root 'OfflineBundle'
if (Test-Path -LiteralPath $bundle) { throw "Output already exists; move or remove it before packaging: $bundle" }
$required = @(
  (Join-Path $root 'wheelhouse'),
  (Join-Path $root 'Frontend\dist\index.html'),
  (Join-Path $root 'AI\models\FS-SEG-1.0.0\model.onnx')
)
foreach ($item in $required) { if (-not (Test-Path -LiteralPath $item)) { throw "Required offline package input is missing: $item" } }

New-Item -ItemType Directory -Force -Path (Join-Path $bundle 'Backend') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $bundle 'AI\models') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $bundle 'Frontend') | Out-Null
Copy-Item (Join-Path $root 'Backend\app') (Join-Path $bundle 'Backend\app') -Recurse
Copy-Item (Join-Path $root 'Backend\migrations') (Join-Path $bundle 'Backend\migrations') -Recurse
Copy-Item (Join-Path $root 'Backend\alembic.ini') (Join-Path $bundle 'Backend\alembic.ini')
Copy-Item (Join-Path $root 'Backend\requirements-offline.txt') (Join-Path $bundle 'Backend\requirements-offline.txt')
Copy-Item (Join-Path $root 'Backend\.env.example') (Join-Path $bundle 'Backend\.env.example')
Copy-Item (Join-Path $root 'Backend\install-offline.ps1') (Join-Path $bundle 'Backend\install-offline.ps1')
Copy-Item (Join-Path $root 'Backend\initialize_offline.py') (Join-Path $bundle 'Backend\initialize_offline.py')
Copy-Item (Join-Path $root 'AI\models\*') (Join-Path $bundle 'AI\models') -Recurse
Copy-Item (Join-Path $root 'Frontend\dist') (Join-Path $bundle 'Frontend\dist') -Recurse
Copy-Item (Join-Path $root 'wheelhouse') $bundle -Recurse
Copy-Item (Join-Path $root 'start-offline.ps1') $bundle
Copy-Item (Join-Path $root 'stop-offline.ps1') $bundle
Copy-Item (Join-Path $root 'test-offline.ps1') $bundle
Copy-Item (Join-Path $root 'OFFLINE_DEPLOYMENT.md') $bundle
Copy-Item (Join-Path $root 'OFFLINE_AUDIT.md') $bundle
Copy-Item (Join-Path $root 'OFFLINE_TEST_REPORT.md') $bundle
Copy-Item (Join-Path $root 'OFFLINE_FACTORY_ACCEPTANCE.md') $bundle
Write-Host "Created self-contained offline folder: $bundle"
