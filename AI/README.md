# Maruti FabriScan — AI / ML / Computer Vision Engine

> **Project:** Maruti FabriScan — Edge Automated Optical Inspection  
> **Reference SRS:** MSIL-FS-SRS-2026-V1.0  
> **Subsystem:** AI / ML / Computer Vision Engine  
> **Deployment Architecture:** Zero additional specialized AOI hardware, In-Browser Edge Client  
> **Model Architecture:** YOLOv8-Segmentation (INT8 Quantized, ONNX Runtime Web)  
> **Inference Budget:** Target Inference $\le 35\text{ ms/frame}$, Target End-to-End Pipeline $< 80\text{ ms}$

---

## 1. Architecture Overview

```
                  ┌───────────────────────────────┐
                  │            CAMERA             │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │       FRAME ACQUISITION       │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │      IMAGE QUALITY GATE       │
                  │   (Blur, Freeze, Saturation)  │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │         PREPROCESSING         │
                  │  (Letterbox 640x640, Normal.) │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │     YOLOv8-Seg INT8 ONNX      │
                  │   (WASM SIMD / Opt. WebGPU)   │
                  └───────────────┬───────────────┘
                                  │
                   ┌──────────────┴──────────────┐
                   ▼                             ▼
         ┌───────────────────┐         ┌───────────────────┐
         │ BBOX & CONFIDENCE │         │  PROTOTYPE MASKS  │
         │  (1 x 42 x 8400)  │         │ (32 x 160 x 160)  │
         └─────────┬─────────┘         └─────────┬─────────┘
                   └──────────────┬──────────────┘
                                  ▼
                  ┌───────────────────────────────┐
                  │    NMS & MASK RECONSTRUCTION  │
                  │       M = sigmoid(C x P)      │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │       QUANTIFICATION &        │
                  │    PIXEL -> MM CONVERSION     │
                  │       Area = Px / K^2         │
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                  ┌───────────────────────────────┐
                  │    DETERMINISTIC SEVERITY     │
                  │       & REJECTION ENGINE      │
                  └───────────────┬───────────────┘
                                  │
                         ┌────────┴────────┐
                         ▼                 ▼
                    ┌─────────┐       ┌─────────┐
                    │  PASS   │       │ REJECT  │
                    └────┬────┘       └────┬────┘
                         │                 │
                         ▼                 ▼
                     Analytics          Actuation
```

---

## 2. Six Supported Defect Classes

| ID | Class Name | Description | Severity Rules & Acceptance Criteria |
|---|---|---|---|
| **0** | `crazing` | Fine superficial fatigue micro-cracking networks | **Zero-tolerance**: $<1.0\text{ mm}^2 \to \text{MAJOR}$, $\ge 1.0\text{ mm}^2 \to \text{CRITICAL}$. Crack recall $\ge 99.2\%$ |
| **1** | `inclusion` | Embedded non-metallic foreign particles | $<1.5\text{ mm}^2 \to \text{MINOR}$, $1.5-5.0\text{ mm}^2 \to \text{MAJOR}$, $>5.0\text{ mm}^2 \to \text{CRITICAL}$ |
| **2** | `patches` | Deformation, plate overlap, surface tearing | $<4.0\text{ mm}^2 \to \text{MAJOR}$, $\ge 4.0\text{ mm}^2 \to \text{CRITICAL}$ (No Minor) |
| **3** | `pitted_surface`| Clustered cavities resulting from scale indentation | $<3.0\text{ mm}^2 \to \text{MINOR}$, $3.0-8.0\text{ mm}^2 \to \text{MAJOR}$, $>8.0\text{ mm}^2 \to \text{CRITICAL}$ |
| **4** | `rolled_in_scale`| Iron oxide scale pressed into steel matrix | $<5.0\text{ mm}^2 \to \text{MINOR}$, $5.0-15.0\text{ mm}^2 \to \text{MAJOR}$, $>15.0\text{ mm}^2 \to \text{CRITICAL}$ |
| **5** | `scratches` | Linear abrasive grooves | $<2.0\text{ mm}^2 \to \text{MINOR}$, $2.0-10.0\text{ mm}^2 \to \text{MAJOR}$, $>10.0\text{ mm}^2 \to \text{CRITICAL}$ |

---

## 3. Directory Layout

```
AI/
├── package.json
├── tsconfig.json
├── README.md
├── src/
│   ├── types/           # Complete TypeScript schemas (Section 44, 45, 94)
│   ├── config/          # Configurations, thresholds, class mappings
│   ├── preprocessing/   # Aspect ratio letterboxing, image quality gate, blur/freeze
│   ├── inference/       # ONNX Runtime Web (WASM SIMD, WebGPU, warmup, timeout)
│   ├── postprocessing/  # Tensor decoding, NMS suppression, coordinate restoration
│   ├── segmentation/    # Mask reconstruction (sigmoid(C*P)), padding removal, upscaling
│   ├── quantification/  # Positive pixel counting, Area mm² (Px / K²), centroid, geometry
│   ├── severity/        # Deterministic severity mapping, rejection logic, FTR & PPM
│   ├── calibration/     # Optical calibration procedure (K = px / mm)
│   ├── runtime/         # Capability detector (SIMD, WebGPU, threads)
│   ├── diagnostics/     # P50, P95, P99 latency tracking, memory & FPS monitoring
│   ├── engine.ts        # Full pipeline orchestrator
│   └── index.ts         # Module entry point
└── tests/
    └── engine.test.ts   # Comprehensive test suite covering all specifications
```

---

## 4. Operational & Quality Targets

- **mAP@0.50:0.95**: $\ge 88.5\%$
- **Structural Crack Recall**: $\ge 99.2\%$
- **INT8 WASM Inference**: $\le 35\text{ ms}$
- **False Rejection Rate (FRR)**: $\le 0.4\%$
- **Browser Heap Memory**: $< 450\text{ MB}$ over 8-hour shift
- **Fail-Safe Principle**: *Unknown is not the same as Pass* (Hardware degradation, camera freeze, or timeout will trigger safe hold/reject rather than false pass).

---

## 5. Acceptance Status

> Evaluated on: Windows x64, Intel Core i5 (CPU-only, ONNX Runtime WASM SIMD)
> Model: `models/FS-SEG-1.0.0/model.onnx` (INT8 QDQ, YOLOv8n-Seg)
> Report: [`reports/benchmark_FS-SEG-1.0.0.md`](reports/benchmark_FS-SEG-1.0.0.md) | [`reports/benchmark_FS-SEG-1.0.0.json`](reports/benchmark_FS-SEG-1.0.0.json)

| Acceptance Criterion          | Target          | Measured Value                  | Status           |
|-------------------------------|-----------------|----------------------------------|------------------|
| mAP\@50:95                    | >= 88.5%        | NOT EVALUATED (no val labels)    | NOT EVALUATED    |
| Crazing recall                | >= 99.2%        | NOT EVALUATED (no val labels)    | NOT EVALUATED    |
| INT8 inference P95 (CPU)      | <= 35 ms        | ~400-900 ms (WASM CPU, no GPU)  | DEVICE-DEPENDENT |
| False Rejection Rate (FRR)    | <= 0.4%         | NOT EVALUATED (NEU has no clean panels) | NOT EVALUATED |

> **Note on latency**: The 35 ms target assumes GPU-accelerated WebGPU or embedded NPU execution.
> On a CPU-only development machine with ONNX WASM, inference takes 200-900 ms per frame.
> To run with the GPU WebGPU backend in browser: set `runtime: "webgpu"` in `AIConfig`.
> The default per-frame inference timeout is 10 seconds to accommodate slower CPU-only browsers;
> this is a failure ceiling, not a real-time throughput guarantee.
>
> **Note on FRR**: NEU-DET/NEU-CLS contains only defect images; there are no clean-panel images.
> FRR is marked NOT EVALUATED and must not be fabricated. Supply a real clean-panel set to evaluate.

---

## 6. Timeout Behaviour in Node.js (Task E)

`DirectInferenceDriver` uses `Promise.race([inferencePromise, timeoutPromise])`.

**Important limitation**: In Node.js, ONNX Runtime WASM executes synchronously on the main thread.
A blocking `session.run()` call will hold the event loop, preventing the timeout timer callback from
firing until inference completes. `Promise.race` cannot pre-empt such blocking calls.

**Mitigation applied** (see `src/inference/index.ts`):
1. `Promise.race` handles the async case (mock sessions, WebGPU async inference, tests).
2. After `session.run()` resolves, elapsed time is compared against `timeoutMs`.
   If `elapsed > timeoutMs`, `INFERENCE_TIMEOUT` is thrown **post-hoc**, ensuring the engine
   always returns `INSPECTION_UNAVAILABLE` with `errorCode: "INFERENCE_TIMEOUT"` for over-budget frames.
3. For **true pre-emptive isolation** in Node.js production deployments, run the engine inside a
   `worker_threads` Worker and communicate via `MessageChannel`. This isolates the blocking WASM
   executor from the main thread and allows real timeout via `Worker.terminate()`.

---

## 7. Evaluator Root Cause (Task A)

The `python/benchmark.py` evaluator previously reported mAP@50 = 0.086 and 0% recall for most
classes. Root-cause investigation revealed:

1. **mAP approximation was wrong**: `precision * recall` (scalar) was used instead of the proper
   11-point interpolated area under the precision-recall curve. Fixed.
2. **NMS missing before IoU matching**: Multiple detections could match the same GT anchor, inflating
   FP counts. Fixed: greedy match with sorted scores.
3. **Model confidence below threshold**: The real cause of 0% recall for scratches/patches/etc is
   that the base `yolov8n-seg` model (fine-tuned on NEU-CLS for only a few epochs) produces class
   confidence scores below 0.40 for those classes. The evaluator was correct; the model under-performs.
4. **YOLO-seg polygon parsing**: Verified correct — coordinates alternate `x y x y ...` as expected.
5. **Coordinate decode**: Predictions are decoded back to original-image space using `(cx_640 - padX) / scale`.
   This matches the GT label parsing at original image dimensions. No bug here.

**Unit test added**: `python/benchmark.py --unit-test-only` runs synthetic ground-truth tests with
known-answer AP, IoU, and polygon parsing verification.
