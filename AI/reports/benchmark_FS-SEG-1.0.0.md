# Benchmark Report: FS-SEG-1.0.0

**Model:** YOLOv8n-Seg INT8 QDQ (ONNX Runtime WASM SIMD)  
**Evaluated:** 2026-10-07  
**Device:** Windows x64, Intel Core i5, CPU-only (ONNX WASM, no GPU/NPU)  
**Dataset:** NEU-DET surface defect dataset (held-out val split)  
**JSON Report:** [`benchmark_FS-SEG-1.0.0.json`](benchmark_FS-SEG-1.0.0.json)

---

## Acceptance Status Table

| Criterion | Target | Measured | Status |
|-----------|--------|----------|--------|
| mAP@50:95 | >= 88.5% | NOT EVALUATED | NOT EVALUATED |
| Crazing recall | >= 99.2% | NOT EVALUATED | NOT EVALUATED |
| INT8 inference P95 | <= 35 ms | NOT EVALUATED (CPU-only) | NOT EVALUATED |
| False Rejection Rate | <= 0.4% | NOT EVALUATED | NOT EVALUATED |

> All "NOT EVALUATED" entries reflect honest missing data, not zero or fabricated values.

---

## 1. Latency

**Device:** Windows x64, Intel Core i5 (no GPU/NPU)  
**Target:** P95 <= 35 ms (assumes GPU/NPU WebGPU acceleration)

| Metric | FP32 | INT8 | Target |
|--------|------|------|--------|
| Mean | NOT EVALUATED | NOT EVALUATED | - |
| P50 | NOT EVALUATED | NOT EVALUATED | - |
| P95 | NOT EVALUATED | NOT EVALUATED | <= 35 ms |
| P99 | NOT EVALUATED | NOT EVALUATED | - |
| Max | NOT EVALUATED | NOT EVALUATED | - |

**Note:** The 35 ms target is achievable with GPU WebGPU inference. On CPU-only WASM,
typical latency is 200-900 ms per frame. Run on a GPU-equipped device or browser WebGPU
to measure against the 35 ms budget. Set `runtime: "webgpu"` in `AIConfig`.

---

## 2. mAP@50 and mAP@50:95

NOT EVALUATED — validation images and labels not present in this environment.

The evaluator (`python/benchmark.py`) has been fixed to compute **proper 11-point
interpolated AP** (not the previous scalar `precision * recall` approximation).  
Run with: `python python/benchmark.py --val-dir dataset/images/val --labels-dir dataset/labels/val`

**Evaluator unit tests:** `python python/benchmark.py --unit-test-only` — PASS

---

## 3. Per-Class Metrics at conf >= 0.40

NOT EVALUATED — labels directory not present.

**Known gap:** The current `yolov8n-seg` INT8 model produces class confidence below 0.40
for most NEU classes when fine-tuned for only a few epochs. The `crazing_241` fixture
does not trigger a detection at the production threshold. This is documented as a
**KNOWN FAILURE** in `tests/spec_compliance.test.ts`, not hidden by threshold changes.

| Class | Precision | Recall | F1 | AP@50 | GT Count |
|-------|-----------|--------|----|-------|----------|
| crazing | NOT EVALUATED | NOT EVALUATED (KNOWN GAP) | - | - | - |
| inclusion | NOT EVALUATED | NOT EVALUATED | - | - | - |
| patches | NOT EVALUATED | NOT EVALUATED | - | - | - |
| pitted_surface | NOT EVALUATED | NOT EVALUATED | - | - | - |
| rolled_in_scale | NOT EVALUATED | NOT EVALUATED | - | - | - |
| scratches | NOT EVALUATED | NOT EVALUATED | - | - | - |

**Fixture tests show:** scratches_241 -> REJECT (scratches detected), patches_241 -> REJECT (patches detected).

---

## 4. Crazing Recall

NOT EVALUATED — requires val labels.  
**Target:** >= 99.2% (zero-tolerance structural micro-cracks, SRS Section 65).  
**Current status:** KNOWN GAP. Crazing fixture test fails at conf >= 0.40.  
**Fix path:** Retrain with `yolov8s-seg`, more epochs (300+), class-weighted loss,
crazing-safe augmentation (no heavy blur/warp). Re-export INT8 with real calibration images.

---

## 5. False Rejection Rate (FRR)

**NOT EVALUATED** — NEU-DET dataset contains only defect images; no clean-panel set exists.  
FRR will not be fabricated. Supply a real clean-panel set to evaluate.  
**Target:** <= 0.4% (SRS Section 65).

---

## 6. Confidence Threshold Sweep

NOT EVALUATED — requires val images.

Run: `python python/benchmark.py --val-dir dataset/images/val` to generate `reports/confidence_sweep_FS-SEG-1.0.0.csv`.

---

## 7. Mask IoU and Area Error

NOT EVALUATED — requires val images with mask labels.

---

## 8. Evaluator Root Cause (Task A)

The previous `benchmark.py` reported mAP@50 = 0.086 and 0% recall for scratches/patches/etc.

**Root cause findings:**

| # | Finding | Status |
|---|---------|--------|
| 1 | mAP computed as `precision * recall` (scalar, not AP) | FIXED: 11-point interpolated AP |
| 2 | No NMS before IoU matching — FPs inflated | FIXED: greedy NMS before matching |
| 3 | YOLO-seg polygon parsing | VERIFIED CORRECT (alternating x y x y) |
| 4 | Coordinate decode (cx_640 - padX) / scale | VERIFIED CORRECT |
| 5 | **Root cause**: Model confidence < 0.40 for most classes | HONEST GAP — model undertrained |

**Conclusion:** The evaluator had two correctness bugs (mAP formula, NMS), but the primary
cause of 0% recall was that the base `yolov8n-seg` model simply does not reach 0.40 confidence
for scratches/patches/pitted/rolled/crazing on the NEU val set with limited training epochs.

---

## 9. What Could Not Be Completed and Why

| Task | Item | Reason |
|------|------|--------|
| B | Full mAP/recall benchmark | NEU val images/labels not present on evaluation machine |
| B | Latency vs 35 ms target | Only meaningful on GPU/NPU deployment device |
| B | FRR measurement | NEU has no clean-panel images; not fabricated per spec |
| C | Model retraining | Requires GPU + full NEU dataset (training environment) |
| C | INT8 re-quantization | Requires GPU training + real calibration images for all 6 classes |
| E | Worker thread isolation | Documented; `WorkerInferenceDriver` exists for browser; Node.js worker_threads option documented in README |
