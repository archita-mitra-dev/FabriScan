# FabriScan Offline Deployment

This is a Windows USB deployment for a single factory computer. It uses SQLite, the local ONNX package, a bundled frontend build, and the mock actuator by default.

## Prepare the USB folder

On a Windows x64 preparation PC with Python 3.11 and Node.js/npm installed, run from the project root:

```powershell
.\prepare-offline-deps.ps1
```

This downloads Python wheels into `wheelhouse`, installs locked frontend dependencies from `Frontend/package-lock.json`, builds `Frontend/dist`, and stages a lean `OfflineBundle` containing the backend source, model registry/model, frontend build, wheels, docs, and install/start/stop scripts. Copy `OfflineBundle` to USB media. The preparation step is where network access may be used.

## Install and run without internet

On the factory PC, install Python 3.11 from approved local installation media, copy the bundle to a writable local disk, then run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Backend\install-offline.ps1
.\start-offline.ps1
```

Open `http://127.0.0.1:8000`. The first run initializes `Backend/fabriscan.db`. Stop with Ctrl+C or run `.\stop-offline.ps1` from another PowerShell window.

With the service running, `.\test-offline.ps1` checks the local UI, backend health, model artifact, bundled ONNX runtime files, and mock actuator path.

`install-offline.ps1` installs only from `wheelhouse` using `--no-index`. `start-offline.ps1` forces local SQLite and mock actuator mode. The production frontend is served by the backend on the same origin.

## Configuration

On first install, the installer asks for the factory line, station, supplier, active batch, material grade, a measured camera pixels-per-mm calibration, and a private initial administrator password (minimum 12 characters). It creates a local administrator account instead of shipping default production credentials. The password is hashed in the database and removed from the setup process environment; default demo accounts are development-only. Calibration is never guessed. Enter the same batch ID in the UI's Start Batch dialog. The installer creates `Backend/.env` only when it is absent and generates a unique local `JWT_SECRET`. Preserve and back up that file because replacing it invalidates existing tokens. Use local filesystem paths for evidence and reports. For a locally hosted PostgreSQL database, configure both `DATABASE_URL` and `DATABASE_SYNC_URL` in `Backend/.env`, and edit the startup script to remove its SQLite environment overrides. Keep `ACTUATOR_MODE=mock` unless a commissioned physical integration exists.

Do not bind to a factory LAN until local firewall rules, TLS, CORS origins, user accounts, and camera secure-context behavior are configured. The included script binds to loopback only.

## Included local components

- `Frontend/dist`: static production UI, npm fonts/icons/styles, report libraries, and ONNX Runtime WASM assets.
- `AI/models/FS-SEG-1.0.0`: local model and model metadata.
- `Backend`: FastAPI source and Python dependency pins.
- `wheelhouse`: Python wheels produced on a compatible preparation machine.
- SQLite database, report outputs, and evidence files: local `Backend` paths by default.

Inspection history is authoritative in local browser IndexedDB; backend SQL is a local archive mirror. A durable outbox retries accepted defect records using a non-actuating endpoint. Local-only ambiguous results and operator-declined submissions are never replayed. Frontend PDF/Excel exports use the authoritative browser store; backend NCR PDFs use the SQL mirror and can lag while an archive retry is pending.

The PLC gateway is deliberately marked unavailable until a real, tested protocol driver and coil mapping are implemented. Mock actuator success is a simulation and does not establish physical rejection. WebSocket dispatch also does not count as physical confirmation until an acknowledgment implementation is added.

Before production commissioning, perform final acceptance on the actual factory workstation with the network disconnected: open the UI, inspect/import a known frame, verify ONNX inference, save and retrieve history, generate PDF and Excel, and capture outbound network traffic or verify the disconnected adapters. Camera access and PLC behavior must be checked with the intended hardware; this source package cannot certify hardware that is not connected.
