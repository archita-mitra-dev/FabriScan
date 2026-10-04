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
