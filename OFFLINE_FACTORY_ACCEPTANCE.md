# Factory Offline Acceptance Checklist

Run this checklist on the intended factory workstation with the commissioned camera and line hardware. The workstation used to prepare the bundle cannot certify those devices or a physical air gap.

## Before the shift

- Copy `OfflineBundle` to a local writable disk. Confirm the model and frontend files exist:
  - `AI\models\FS-SEG-1.0.0\model.onnx`
  - `Frontend\dist\assets\ort-wasm-simd-threaded.jsep-*.wasm`
  - `Frontend\dist\assets\ort-wasm-simd-threaded.jsep-*.mjs`
- Physically unplug Ethernet and disable Wi-Fi using the factory's approved procedure. If adapters cannot be disabled under the operator account, have IT perform this step. Record adapter names and disabled state; do not assume localhost success proves disconnection.
- Start a packet capture using the factory-approved capture tool and permissions. Start capture before launching FabriScan; record whether any non-loopback outbound connection is attempted.
- Install and start using `Backend\install-offline.ps1` and `start-offline.ps1` as described in `OFFLINE_DEPLOYMENT.md`. Keep the service on loopback.

## Browser and camera

- Open `http://127.0.0.1:8000` in the supported factory browser.
- Sign in with the locally commissioned administrator account. Do not use development demo accounts.
- Verify browser developer tools show the ONNX Runtime WASM module and WASM binary loaded from `127.0.0.1`; confirm there are no failed requests to public hosts.
- Load the approved known-good sample frame and run inference. Record the model version, result, and inference latency. This specifically verifies browser WASM, unlike the Node AI test.
- Connect the intended camera. Grant camera permission only to the loopback FabriScan origin if the browser asks. Confirm a live frame, capture, inference, and saved inspection. Revoke any broader camera permissions after the check.
- Select the commissioned batch in the Live Inspection screen. Confirm it resolves to the expected backend line; an unknown batch must remain interlocked.
- In a safe maintenance window, disconnect the camera and verify the UI warns and blocks capture. Restore the camera and verify the line returns to RUNNING only after a healthy frame rate is sustained.
- Save a known test inspection, refresh the page, and verify it remains in history. Export PDF and Excel and open both files locally.

## Network and reject path

- Keep the packet capture running through startup, sign-in, inference, save, refresh, and exports. Confirm no non-loopback egress; retain the capture and timestamps with the acceptance record.
- Confirm the backend rejects production inspection requests when the line heartbeat is stale or reports a camera warning. The browser refreshes the authenticated line safety lease once per second; the backend expires it after 3.5 seconds.
- Stop the service, restore network adapters only under the factory's approved procedure, and document who performed the change.
- Physical rejection remains uncommissioned until the factory supplies the gateway/PLC type, verified coil/register mapping, line interlocks, and a safe maintenance test setup. A WebSocket gateway ACK must explicitly report `physical_acknowledged: true`; a mock acknowledgment or a generic message receipt is not proof of ejector movement.

Record workstation ID, OS/browser versions, bundle/model checksums, camera ID, test image ID, inspection ID, network capture location, result, and operator/date. Do not include credentials in the record.
