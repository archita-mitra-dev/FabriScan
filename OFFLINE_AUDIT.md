# FabriScan Offline Audit

Audit performed against the checked out source on 2026-12-10. This audit describes source configuration; it does not claim an air-gapped acceptance test has passed.

## Findings

| Area | Current implementation | Offline status / required action |
| --- | --- | --- |
| Frontend | React/Vite/TypeScript; npm lockfile; fonts and UI libraries are npm packages | Runtime assets can be bundled. Production build uses FastAPI same-origin hosting; Vite development server is not part of deployment. |
| API addressing | `Frontend/src/services/apiClient.ts` uses same-origin `/api/v1` by default, with `VITE_API_BASE_URL` override | Local compatible. Do not set the override to an internet host. |
| AI inference | `AI/src/inference/index.ts` uses ONNX Runtime Web; model is served by local backend model artifact endpoint and checksum verified | Model is local. WASM URLs now point to assets bundled by Vite. Inference has not yet been executed in an offline browser. |
| Model management | `Backend/app/api/v1/system.py`, `Backend/app/services/model_service.py`, `AI/models/registry.json` | Registry and model files are local. Browser initialization needs the local API for active model, calibration, and model bytes. No startup download is intended. |
| Backend | FastAPI, SQLAlchemy, local configuration | SQLite is the standalone default; PostgreSQL remains configurable. Dependencies must be supplied in `wheelhouse`. |
| Authentication | Local user/password and signed JWT (`Backend/app/services/authentication_service.py`, `Backend/app/core/security.py`) | No external identity provider is configured. Offline installation creates one local admin with a user-selected password; hardcoded demo accounts are development-only. Protect and back up the generated JWT secret. |
| Storage | Browser IndexedDB (`Frontend/src/services/inspectionStore.ts`) is authoritative for this single-workstation UI history and exports. The backend SQL database is a local audit mirror. | A durable IndexedDB outbox records the exact payload before backend submission. Normal immediate submission can actuate only while the operator is present; retries use `/inspections/archive`, which never actuates. Idempotency uses the inspection UUID. Pending entries retry on startup, browser online events, and every 15 seconds. Ambiguous no-target results and declined rejections stay local with `not_submitted` status. Multi-workstation history still requires central query aggregation. |
| Reports | `Backend/app/services/report_service.py` uses ReportLab; frontend `reportExport.ts` uses locally bundled jsPDF/ExcelJS | No report API dependency. Excel and PDF paths need runtime verification on the target build. |
| Camera | `AI/src/camera/index.ts` uses browser media capture; image import/capture UI in `Frontend/src/components/features/inspection/CameraViewport.tsx` | Works locally subject to camera hardware and browser secure-context policy. `localhost` is considered secure by modern browsers; LAN HTTP may block camera access. |
| WebSocket | Backend rejection relay and frontend local stream clients | Local-network only when configured. No cloud relay is required. |
| Actuator | Mock gateway is in-memory. PLC gateway was a placeholder that falsely marked a dispatch | PLC mode now reports unavailable and refuses to claim a pulse; a real protocol driver, coil mapping, and acknowledgment are not present. Use mock mode only for simulation. |
| External references | `AI/python/prepare_dataset.py` downloads NEU dataset for development/training; `vercel.json` targets hosted deployment | Dataset downloader is not imported by runtime. Vercel is not an offline deployment target. No CDN/tracker reference was found in runtime frontend source. |

## Exact files inspected or changed

- Frontend: `Frontend/package.json`, lockfile, `vite.config.ts`, `index.html`, `src/services/apiClient.ts`, `src/services/aiInferenceService.ts`, `src/services/inspectionStore.ts`, report export and inspection UI.
- AI: `AI/package.json`, lockfile, model registry/package metadata, `src/engine.ts`, `src/inference/index.ts`, worker/runtime/camera modules, and dataset preparation scripts.
- Backend: `Backend/requirements.txt`, `.env.example` (never copied over an existing `.env`), settings, DB session/lifecycle, evidence/report services, API routes, actuator gateways, and Docker/start scripts.
- Deployment: new root PowerShell preparation/start/stop scripts and backend offline installer.

## Remaining deployment and reliability issues

1. The browser IndexedDB is the declared local source of truth. Backend reports and API history are derived mirrors and can lag while an outbox item is pending; the UI's PDF/Excel exports use IndexedDB. Multi-workstation deployments need a server-authoritative query view across stations.
2. Current `PLCActuatorGateway` does not implement Modbus or OPC-UA. Physical rejection requires an approved protocol implementation and hardware commissioning.
3. Browser camera access on a factory LAN may require HTTPS or localhost; the provided default binds only to loopback. A LAN rollout needs a local TLS termination plan and configured host/origins.
4. The deployment assumes Python 3.11, matching prebuilt wheelhouse, a locally installed Python runtime, and a built `Frontend/dist`. `prepare-offline-deps.ps1` downloads packages on a preparation machine; `install-offline.ps1` uses `pip --no-index`.
5. `Frontend/dist` and `wheelhouse` are generated artifacts and are not present in the source checkout until the preparation script runs.
6. The model file is served over the local backend API. The browser requires the local backend at initialization; there is no browser-only model cache. Browser WASM module loading was build-verified but needs browser inference on the factory PC for final acceptance.

## Runtime internet dependencies

No intentional runtime internet dependency was identified in the application source. Build/preparation dependencies require internet on the preparation machine unless npm and Python package caches are already populated. The training dataset helper downloads from GitHub only when explicitly run. Vercel deployment is remote hosting and is outside the offline path.
