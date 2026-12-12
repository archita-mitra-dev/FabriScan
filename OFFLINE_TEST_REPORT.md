# Offline Test Report

Updated: 2026-12-11. These workstation checks did not physically disconnect network adapters.

## Executed checks

| Check | Result | Evidence |
| --- | --- | --- |
| Runtime CDN/tracker source scan | Passed | No external runtime URL or analytics reference found in audited UI/AI/backend source. The GitHub URL found is in the explicitly invoked training dataset preparation helper. |
| Local model and metadata | Passed | `AI/models/FS-SEG-1.0.0/model.onnx` and package metadata/checksum are present. |
| ONNX Runtime WASM packaging | Passed | Production Vite output contains local `.mjs` and `.wasm` assets; WASM is about 28 MB. |
| Frontend production build and TypeScript check | Passed | `npm run build` and `npm run lint` completed. |
| Offline Python dependency install | Passed | Staged `Backend/install-offline.ps1` installation used `pip --no-index --find-links wheelhouse`. |
| First install and local credentials | Passed | Staged commissioning created SQLite, local line/batch/supplier/calibration, a unique JWT secret, and one admin. Password hash verified; no default production accounts. |
| Production app startup and static UI | Passed | Staged FastAPI service started with local SQLite; frontend returned HTTP 200. |
| Health and model APIs | Passed | Liveness, active model, calibration, and local model artifact succeeded; artifact was 6,738,419 bytes. |
| Inspection save/history/restart | Passed | A critical inspection was saved through the non-actuating archive endpoint, retrieved, and persisted across server restart. Stored fields: `rejection_decision=true`, `rejection_actuated=false`. |
| Backend tests | Passed | 51 passed; one Starlette/httpx deprecation warning. Includes archive replay non-actuation and legacy schema upgrade coverage. |
| AI tests | Passed with fixture skips | Aggregate `npm test` completed with 39 pass, 0 fail, 0 known failure. D2 fixture checks skipped because `scratches_241_200x200.rgba` is absent. The compiled end-to-end suite separately passed 54/54 checks using the local model. This does not verify browser WASM. |
| PDF export | Passed | Frontend export produced and signature-checked a PDF (15,088 bytes); authenticated local NCR endpoint returned a `%PDF-` file (3,899 bytes). |
| Excel export | Passed | Frontend export produced and reopened an XLSX (9,862 bytes) with Summary and Records sheets. |
| Mock actuator | Passed simulation check | Smoke test observed mock acknowledgment; this is not physical confirmation. |
| Browser automation availability | Blocked on this workstation | Browser access host returned unavailable and its continuation expired; no browser tab or automated WASM run could be opened through the supported computer-use path. |
| Network adapter inventory | Blocked on this workstation | Windows denied `Get-NetAdapter`, `Get-NetIPConfiguration`, and process inventory queries with access denied. No adapter state was changed. |
| Camera permission / target camera | Not run | Camera access requires explicit browser permission; intended factory camera was not identified or connected in this session. DroidCam client was not running. |
| PLC hardware / driver | Not available | Source inspection confirms the PLC gateway fails closed and raises that no physical driver or verified coil mapping is installed. No PLC was exposed to this workstation. |

## Not verified / unavailable

| Check | Status |
| --- | --- |
| Physically disconnect the factory PC from internet and capture outbound traffic | Not done. Adapter inventory was access denied, so no adapters were changed. Source scan and localhost operation are evidence, not a physical air-gap test. |
| Browser-hosted ONNX Runtime WASM inference | Not executed; browser access host was unavailable. WASM assets build and package locally. |
| Camera capture | Not executed; factory camera was not identified/connected and camera permission was not granted. |
| PLC / physical reject | Unsupported by checked-out code. PLC gateway fails closed; WebSocket dispatch has no device acknowledgment implementation. |

## Acceptance status

The staged USB bundle, local backend, local SQLite, authentication, model artifact delivery, local exports, and archive persistence passed. Full factory acceptance remains pending browser WASM inference and target-camera checks on the factory workstation, plus a physically disconnected-network check. Physical rejection requires a commissioned PLC driver and confirmed device acknowledgment; mock mode is simulation only. Follow `OFFLINE_FACTORY_ACCEPTANCE.md` to close these items at the line.

## Retest on 2026-12-11

- Backend: 51 passed, one Starlette/httpx deprecation warning.
- Frontend: TypeScript lint passed; PDF export passed (15,088 bytes); Excel export passed (9,861 bytes); production build passed. Vite reports the existing Node built-in externalization warnings and a large ExcelJS chunk.
- AI: `npm test` passed all suites. Compliance suite reports 39 pass, 0 fail, and 0 known failures; three D2 raw-frame fixtures are skipped because their `.rgba` files are absent. The end-to-end suite passed 54/54. The 30-run local Node inference measurement had p95 1,231.9 ms and max 1,284 ms against the configured 1,500 ms budget.
- Isolated runtime smoke: launched the current backend on loopback port 8787 with a temporary SQLite database, then passed UI, liveness, 6,738,419-byte local model delivery, local WASM asset presence, and mock actuator checks. The service and temporary database were removed afterward.
- Bundle parity: built frontend index and ONNX model SHA-256 hashes match the packaged copies.
- External URL scan: source references are limited to localhost/127.0.0.1 CORS development defaults; no external runtime URL was found in audited frontend, AI, backend, or first-run initializer code.
- The default port 8000 was already occupied by a service returning 404 at `/`; the smoke test therefore used isolated port 8787 and did not modify or stop the existing service.
