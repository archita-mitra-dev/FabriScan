# MARUTI FABRISCAN
## AI / ML / COMPUTER VISION ENGINE
### Detailed Technical Architecture, Implementation & Engineering Specification

**Project:** Maruti FabriScan — Edge Automated Optical Inspection  
**Reference SRS:** MSIL-FS-SRS-2026-V1.0  
**Subsystem:** AI / ML / Computer Vision Engine  
**Primary Objective:** Real-time industrial surface-defect detection, segmentation, quantification and severity assessment at the edge  
**Deployment Philosophy:** Zero additional specialized AOI hardware  
**Primary Runtime:** Browser / Edge Client  
**Model Architecture:** YOLOv8-Segmentation  
**Model Format:** ONNX  
**Inference Runtime:** ONNX Runtime Web (`onnxruntime-web`)  
**Execution Target:** WebAssembly SIMD / optional WebGPU  
**Input:** 640 × 640 normalized image tensor  
**Output:** Detection boxes + classes + confidence + prototype masks  
**Target Inference:** ≤35 ms/frame  
**Target End-to-End Pipeline:** <80 ms

---

# 1. Purpose of This Document

This document defines the complete AI/ML and Computer Vision subsystem of Maruti FabriScan.

It describes not only the neural network but the entire perception pipeline:

```text
Camera
   ↓
Frame Acquisition
   ↓
Frame Preprocessing
   ↓
Optical Normalization
   ↓
Image Quality Validation
   ↓
YOLOv8-Seg INT8
   ↓
Raw Model Outputs
   ↓
Confidence Filtering
   ↓
Non-Maximum Suppression
   ↓
Mask Reconstruction
   ↓
Pixel-Level Defect Mask
   ↓
Defect Quantification
   ↓
Pixel → mm Conversion
   ↓
Severity Classification
   ↓
Inspection Decision
   ↓
Rejection / Analytics / Audit
```

The SRS defines the core inference requirement as an INT8-quantized YOLOv8 segmentation model running in-browser through ONNX Runtime Web with multi-threaded WebAssembly SIMD.

This document expands that requirement into an implementation-oriented engineering design.

---

# 2. Important Requirement Classification

Throughout this document, requirements are classified as follows.

### `[SRS-MUST]`

Explicitly required by the current SRS.

### `[SRS-SHOULD]`

Explicitly recommended by the current SRS.

### `[PROPOSED]`

Implementation recommendation introduced by this document because the SRS does not specify the implementation detail.

### `[RESEARCH / VALIDATION]`

An item that must be experimentally validated before production deployment.

This distinction is important.

The SRS specifies the target architecture and performance requirements, but it does not define every training-library version, augmentation recipe, dataset split strategy, loss weighting strategy, or model-export script.

Those details should therefore be treated as engineering decisions rather than existing contractual requirements.

---

# 3. AI/ML System Responsibilities

The AI/CV subsystem is responsible for six major jobs.

## 3.1 Detect

Determine whether an image contains one or more relevant surface anomalies.

## 3.2 Classify

Determine which of the six supported defect classes is present.

## 3.3 Segment

Determine the exact pixels belonging to each detected defect.

## 3.4 Quantify

Calculate physical defect area from the segmentation mask.

## 3.5 Assess Severity

Map defect type + physical size to Minor / Major / Critical.

## 3.6 Produce a Machine Decision

Return a structured inspection result to the application:

```json
{
  "defect_detected": true,
  "class": "scratches",
  "confidence": 0.9412,
  "area_mm2": 14.82,
  "severity": "CRITICAL",
  "reject": true
}
```

The AI engine should not directly manipulate the UI.

The AI engine produces structured machine-readable results.

The frontend and backend consume those results.

---

# 4. AI/CV Technology Stack

## 4.1 Training Language

### Python 3.10+

Recommended training environment:

```text
Python
PyTorch
Ultralytics
OpenCV
NumPy
Albumentations
ONNX
ONNX Runtime
```

The SRS already specifies Python 3.10+ for the server environment.

---

# 5. Primary ML Framework

## PyTorch

### Purpose

PyTorch should be used for:

- model training
- fine-tuning
- experimentation
- validation
- checkpoint management
- model inspection

The production browser does **not** need to run PyTorch.

The training pipeline is:

```text
PyTorch
   ↓
Trained YOLOv8-Seg
   ↓
Export
   ↓
ONNX
   ↓
Quantization
   ↓
ONNX Runtime Web
```

---

# 6. Model Framework

## Ultralytics YOLO

### Proposed model

```text
YOLOv8-Seg
```

The SRS explicitly specifies YOLOv8-Segmentation.

The exact model size must be selected through benchmarking.

Candidate:

```text
YOLOv8n-seg
YOLOv8s-seg
YOLOv8m-seg
```

The current SRS diagram indicates a YOLOv8-Seg INT8 model but does not establish a mandatory `n`, `s`, or `m` variant.

Therefore:

> Model size is a `[RESEARCH / VALIDATION]` decision.

The objective is not to select the largest model.

The objective is:

> **Maximum defect-detection performance while remaining below the 35 ms browser inference budget.**

---

# 7. Six Supported Defect Classes

The model must support exactly these six classes in the current baseline:

```text
0 — crazing
1 — inclusion
2 — patches
3 — pitted_surface
4 — rolled_in_scale
5 — scratches
```

The SRS defines these six categories.

---

# 8. Defect Class Definitions

## 8.1 Crazing

Fine superficial fatigue micro-cracking networks.

AI challenge:

- very thin structures
- low contrast
- potentially fragmented appearance
- high false-negative risk

This class receives special treatment in acceptance testing because the SRS requires structural-crack recall ≥99.2%.

---

## 8.2 Inclusion

Embedded non-metallic foreign particles.

Visual characteristics may include:

- small localized regions
- high/low contrast relative to surrounding metal
- irregular boundaries

---

## 8.3 Patches

Localized:

- deformation
- plate overlap
- surface tearing

This class may contain substantial variation in geometry.

---

## 8.4 Pitted Surface

Clustered cavities resulting from scale indentation or corrosion-related processes.

Potential visual characteristics:

- multiple small cavities
- irregular boundaries
- texture-heavy regions

---

## 8.5 Rolled-In Scale

Iron oxide scale pressed into the steel matrix.

Potential visual characteristics:

- elongated or irregular regions
- texture differences
- contrast variation

---

## 8.6 Scratches

Linear abrasive grooves.

Potential visual characteristics:

- elongated geometry
- thin structures
- variable orientation
- varying contrast

---

# 9. Training Dataset Architecture

The training dataset should be organized around the six defect classes.

Recommended structure:

```text
dataset/
│
├── images/
│   ├── train/
│   ├── val/
│   └── test/
│
├── labels/
│   ├── train/
│   ├── val/
│   └── test/
│
└── data.yaml
```

For segmentation:

Each image should have a corresponding segmentation annotation.

---

# 10. Dataset Sources

The SRS references:

- NEU Surface Defect Database
- MVTec Anomaly Detection

and specifies NEU-based model acceptance testing.

However, an important engineering distinction is required:

### Benchmark data ≠ production data.

The system should eventually be validated on representative FabriScan plant imagery.

Production images should capture:

- actual camera
- actual lighting
- actual material
- actual conveyor motion
- actual surface finish
- actual camera angle
- actual optical distance

---

# 11. Dataset Strategy

Recommended phases:

## Phase A — Public Dataset Development

Use available benchmark datasets to establish initial model capability.

## Phase B — Controlled FabriScan Dataset

Capture controlled images of representative materials and defects.

## Phase C — Production-like Dataset

Capture imagery under realistic:

- lighting
- speed
- vibration
- camera exposure
- surface contamination
- positioning

## Phase D — Blind Acceptance Dataset

Do not expose this dataset to the training pipeline.

It becomes the final test set.

---

# 12. Dataset Annotation

For segmentation training, annotations should represent the actual defect region.

Each defect should have:

```text
class
polygon / segmentation contour
image ID
annotation ID
```

Avoid bounding-box-only labels for defects where precise area measurement is required.

The reason is fundamental:

> The system eventually calculates physical defect area from positive mask pixels.

The SRS explicitly defines area using the segmented binary mask.

---

# 13. Annotation Rules

Annotators should receive a strict annotation manual.

Rules should specify:

- what constitutes a defect
- where the boundary starts
- whether adjacent defects are separate
- how fragmented defects are represented
- how ambiguous regions are treated
- minimum annotation size
- class-specific edge cases

The same visual defect should not be labeled differently by different annotators.

---

# 14. Annotation Quality Control

Recommended process:

```text
Annotator A
      ↓
Annotator B review
      ↓
Disagreement detection
      ↓
Expert adjudication
      ↓
Final annotation
```

Track:

- annotation disagreement
- missing regions
- incorrect classes
- boundary quality
- duplicate annotations

---

# 15. Dataset Split

Recommended initial split:

```text
70% training
15% validation
15% test
```

However, this is a `[PROPOSED]` starting point, not an SRS requirement.

More important than the exact percentage:

> Images from the same physical panel, production batch or nearly identical sequence should not leak across train and test sets.

Otherwise the model can appear artificially accurate.

---

# 16. Data Leakage Prevention

Never split sequential frames randomly.

Bad:

```text
Frame 001 → train
Frame 002 → test
Frame 003 → train
Frame 004 → validation
```

These images may be nearly identical.

Better:

```text
Panel A → train
Panel B → train
Panel C → validation
Panel D → test
```

Even better:

```text
Production batch A → train
Production batch B → validation
Production batch C → test
```

This measures generalization.

---

# 17. Image Preprocessing

The SRS defines:

```text
Input:
1280×720 or equivalent camera frame

↓
Letterbox

640×640

↓
uint8 [0,255]

↓
float32 [0,1]

↓
planar tensor

1×3×640×640
```

This pipeline is mandatory at the system level.

---

# 18. Letterboxing

The original aspect ratio must be preserved.

Do not simply resize:

```text
1280×720 → 640×640
```

because that distorts the geometry.

Instead:

```text
Original frame
       ↓
Scale preserving aspect ratio
       ↓
640 × N
       ↓
Padding
       ↓
640 × 640
```

The padding parameters must be retained.

Why?

Because detections returned in 640×640 coordinates need to be mapped back to the original camera coordinate system.

---

# 19. Preprocessing Metadata

For every frame, maintain:

```text
originalWidth
originalHeight

scale
padX
padY
```

Example:

```json
{
  "originalWidth": 1280,
  "originalHeight": 720,
  "scale": 0.5,
  "padX": 0,
  "padY": 140
}
```

The actual values depend on the input dimensions.

---

# 20. Color Conversion

Camera frames normally arrive as RGBA/BGRA/RGB depending on the capture path.

The model input must be converted into the expected channel order.

Recommended canonical pipeline:

```text
RGBA
 ↓
RGB
 ↓
float32
 ↓
/255
 ↓
CHW
 ↓
Tensor
```

Result:

```text
[1, 3, 640, 640]
```

---

# 21. Tensor Layout

Model input should be explicitly validated.

Expected:

```text
N = 1
C = 3
H = 640
W = 640
```

Therefore:

```text
1 × 3 × 640 × 640
```

Do not silently accept:

```text
1 × 640 × 640 × 3
```

unless the model export explicitly requires it.

---

# 22. Histogram Equalization

The SRS marks dynamic lighting and contrast equalization as a `[SHOULD]` requirement and specifies a client-side histogram equalization pass via Canvas WebGL shaders.

Recommended implementation should be evaluated carefully.

Possible approaches:

```text
RGB histogram equalization
CLAHE
luminance-channel equalization
shader-based normalization
```

### Proposed preference

Evaluate **luminance-only normalization** before modifying RGB channels.

Reason:

Aggressive RGB equalization can alter color relationships and potentially introduce artifacts.

This must be validated against defect recall and false-rejection performance.

---

# 23. Image Quality Gate

Before running inference, optionally calculate lightweight image-quality signals.

Examples:

```text
brightness
contrast
blur
saturation clipping
frame dimensions
FPS
```

If the image is severely invalid:

```text
CAMERA QUALITY DEGRADED
```

The AI engine should not blindly interpret a black, frozen or severely blurred frame as a defect-free panel.

---

# 24. Blur Detection

A proposed method:

### Variance of Laplacian

Conceptually:

```text
gray = grayscale(image)

laplacian = Laplacian(gray)

blurScore = variance(laplacian)
```

Low score:

```text
likely blurry
```

High score:

```text
likely sharp
```

The threshold must be calibrated experimentally.

It should not be hardcoded without validation.

---

# 25. Camera Freeze Detection

A camera may technically remain connected while returning the same frame repeatedly.

Track:

```text
frame timestamp
frame hash / lightweight perceptual fingerprint
```

If the frame remains effectively unchanged beyond an allowed interval:

```text
CAMERA FRAME FROZEN
```

This is a proposed reliability feature.

---

# 26. AI Model Architecture

The conceptual model:

```text
640×640 image
      ↓
Backbone
      ↓
Feature extraction
      ↓
Neck / multi-scale feature fusion
      ↓
Detection + segmentation heads
      ↓
Boxes
Classes
Confidence
Mask coefficients
Prototype masks
```

The SRS specifies the output structure around:

```text
Box Coordinates
1 × 4 × 8400

Prototype Masks
32 × 160 × 160
```

followed by matrix multiplication to generate pixel-level masks.

---

# 27. Why Segmentation Instead of Detection Only?

A bounding box tells us:

```text
The defect is approximately here.
```

A segmentation mask tells us:

```text
These exact pixels belong to the defect.
```

FabriScan requires physical defect area in mm².

Therefore segmentation is important because:

```text
Mask pixels
    ↓
Pixel count
    ↓
Physical area
    ↓
Severity
    ↓
Inspection decision
```

---

# 28. Model Confidence

Each prediction should contain:

```text
class
confidence
mask
bbox
```

Example:

```json
{
  "class": "scratches",
  "confidence": 0.9412
}
```

The SRS specifies a default confidence threshold:

```text
τconf = 0.40
```

Predictions below this threshold are discarded.

---

# 29. Confidence Threshold

Default:

```text
0.40
```

But the threshold should be configurable.

However:

> The UI should not allow an ordinary operator to arbitrarily change the threshold.

A configuration change should require appropriate authorization.

---

# 30. Non-Maximum Suppression

NMS prevents multiple overlapping predictions from representing the same defect.

The SRS specifies:

```text
IoU threshold = 0.45
```

Pipeline:

```text
Raw detections
     ↓
Confidence filtering
     ↓
Sort by confidence
     ↓
Compare IoU
     ↓
Suppress duplicates
     ↓
Final detections
```

---

# 31. Mask Reconstruction

For segmentation models with prototype masks, the mask is reconstructed from:

```text
mask coefficients
        ×
prototype masks
        ↓
combined mask
```

Conceptually:

```text
M = sigmoid(C × P)
```

where:

- `C` = mask coefficients
- `P` = prototype masks
- `M` = resulting mask

The exact tensor orientation must follow the exported model's ONNX graph.

Do not assume tensor dimensions merely from documentation.

Inspect the actual ONNX outputs.

---

# 32. Mask Upscaling

Prototype masks may exist at lower resolution.

The reconstructed mask must be:

```text
prototype resolution
        ↓
model image resolution
        ↓
remove letterbox padding
        ↓
original camera coordinates
```

This step is critical.

If padding is not removed correctly, physical area calculations become wrong.

---

# 33. Binary Mask Threshold

A probability mask needs to become binary.

Example:

```text
maskProbability > τmask
```

Possible initial value:

```text
τmask = 0.50
```

But this threshold is not specified by the SRS.

Therefore:

> Mask threshold must be experimentally tuned.

The correct threshold should optimize segmentation quality and downstream area accuracy rather than merely visual appearance.

---

# 34. Morphological Processing

Potential operations:

- opening
- closing
- erosion
- dilation
- connected-component filtering

These should **not automatically be applied**.

For thin defects such as crazing and scratches, aggressive morphology can erase true defect pixels.

Any morphological post-processing must be validated against:

- recall
- mask IoU
- area error
- false rejection rate

---

# 35. Connected Components

After binary segmentation, connected components can be used to identify separate defect regions.

For example:

```text
Mask
 ↓
Connected Components
 ↓
Component 1
Component 2
Component 3
```

This can help with:

- area
- centroid
- contour
- bounding box
- number of regions

---

# 36. Defect Geometry Extraction

For each final defect mask calculate:

```text
area_px
bbox
centroid
contour
width
height
aspect_ratio
orientation
```

Optional:

```text
perimeter
convex hull
eccentricity
```

The SRS explicitly calls for centroid, bounding contour, aspect ratio and physical surface area as defect parameters.

---

# 37. Pixel-to-Millimeter Calibration

The SRS defines:

```text
K = pixels per millimeter
```

and:

```text
Adefect = Number of positive mask pixels / K²
```

Therefore:

```text
area_mm² = area_pixels / (K × K)
```

This is a core engineering requirement.

---

# 38. Calibration Procedure

Recommended workflow:

### Step 1

Place a reference object with known physical dimensions in the inspection plane.

Example:

```text
100 mm reference length
```

### Step 2

Detect/measure its pixel length.

Example:

```text
1240 px
```

### Step 3

Calculate:

```text
K = 1240 / 100
  = 12.4 px/mm
```

### Step 4

Persist calibration.

```json
{
  "camera_id": "CAM-01",
  "pixels_per_mm": 12.4
}
```

---

# 39. Calibration Constraints

Calibration is only valid under the optical geometry for which it was obtained.

If the camera moves:

```text
camera height changes
camera angle changes
lens changes
zoom changes
```

then `K` may no longer be valid.

Therefore camera calibration should be tied to:

```text
camera_id
lens configuration
inspection station
mount position
resolution
```

---

# 40. Perspective Correction

If the inspected surface is not parallel to the camera plane, a single pixels/mm ratio may introduce area errors.

A future calibration system may require:

```text
homography
```

or another geometric transformation.

This is **not specified by the current SRS**, so it should remain a future engineering consideration unless plant geometry requires it.

---

# 41. Severity Engine

Severity is not purely an ML prediction.

The architecture should separate:

```text
AI prediction
      ↓
physical measurement
      ↓
deterministic business rule
      ↓
severity
```

This is preferable to training the neural network to predict severity directly.

---

# 42. Severity Rules

## Scratches

```text
< 2.0 mm²
MINOR

2.0–10.0 mm²
MAJOR

> 10.0 mm²
CRITICAL
```

A depth indicator can also make a scratch critical.

---

## Crazing

```text
N/A
MINOR

< 1.0 mm²
MAJOR

≥ 1.0 mm²
CRITICAL
```

The SRS describes this as zero-tolerance oriented.

---

## Rolled-In Scale

```text
< 5.0 mm²
MINOR

5.0–15.0 mm²
MAJOR

> 15.0 mm²
CRITICAL
```

---

## Pitted Surface

```text
< 3.0 mm²
MINOR

3.0–8.0 mm²
MAJOR

> 8.0 mm²
CRITICAL
```

---

## Inclusion

```text
< 1.5 mm²
MINOR

1.5–5.0 mm²
MAJOR

> 5.0 mm²
CRITICAL
```

---

## Patches

```text
N/A
MINOR

< 4.0 mm²
MAJOR

≥ 4.0 mm²
CRITICAL
```

These thresholds come directly from the current SRS.

---

# 43. AI Decision vs Rejection Decision

Do not combine these concepts.

### AI says:

```text
SCRATCH
94.1%
14.82 mm²
```

### Deterministic rule engine says:

```text
SCRATCH
14.82 mm²
>
10.0 mm²
```

### Final decision:

```text
CRITICAL
REJECT
```

This separation makes the system easier to audit and modify.

---

# 44. Inspection Result Schema

Recommended internal object:

```typescript
interface InspectionResult {
  inspectionId: string;

  timestamp: number;

  frameId: number;

  defects: DefectDetection[];

  totalDefects: number;

  rejected: boolean;

  severity: "NONE" | "MINOR" | "MAJOR" | "CRITICAL";

  processingTimeMs: number;

  preprocessingTimeMs: number;

  inferenceTimeMs: number;

  postprocessingTimeMs: number;
}
```

---

# 45. Defect Detection Schema

```typescript
interface DefectDetection {
  classId: number;

  className:
    | "crazing"
    | "inclusion"
    | "patches"
    | "pitted_surface"
    | "rolled_in_scale"
    | "scratches";

  confidence: number;

  bbox: {
    x: number;
    y: number;
    width: number;
    height: number;
  };

  areaPixels: number;

  areaMm2: number;

  centroid: {
    x: number;
    y: number;
  };

  severity:
    | "MINOR"
    | "MAJOR"
    | "CRITICAL";

  mask: Uint8Array;
}
```

---

# 46. FTR Calculation

The SRS defines:

```text
FTR =
((Ntotal - Nrejected) / Ntotal) × 100
```

The AI engine can provide rejection events, while batch aggregation should preferably be handled by the application/backend data layer.

Do not make the neural network responsible for production statistics.

---

# 47. PPM Calculation

The SRS defines:

```text
PPM =
(Nrejected / Ntotal) × 1,000,000
```

Again:

```text
AI
 ↓
inspection decision
 ↓
event
 ↓
batch aggregation
 ↓
PPM
```

This keeps ML inference independent from production accounting.

---

# 48. Model Export Pipeline

Recommended training-to-browser pipeline:

```text
PyTorch checkpoint
        ↓
YOLOv8-Seg trained model
        ↓
ONNX export
        ↓
ONNX graph validation
        ↓
FP32 benchmark
        ↓
INT8 quantization
        ↓
INT8 benchmark
        ↓
Browser compatibility test
        ↓
WASM benchmark
        ↓
Production model
```

---

# 49. ONNX

ONNX acts as the interchange format.

The model should be exported with:

```text
input:
1 × 3 × 640 × 640

outputs:
detections
mask prototypes / coefficients
```

The exact output names should be captured from the exported graph rather than assumed.

---

# 50. ONNX Graph Validation

Before browser deployment:

1. Load ONNX model.
2. Inspect input names.
3. Inspect input shapes.
4. Inspect output names.
5. Inspect output shapes.
6. Run a known test image.
7. Compare predictions against the source framework.
8. Verify numerical tolerance.

The exported model should not be accepted simply because export succeeded.

---

# 51. ONNX Runtime

Browser inference:

```text
onnxruntime-web
```

The SRS explicitly specifies `ort-web` / ONNX Runtime Web.

---

# 52. WebAssembly Execution

Preferred baseline:

```text
ONNX Runtime Web
        ↓
WASM backend
        ↓
SIMD
        ↓
multi-threading
```

The system must benchmark whether:

```text
SIMD enabled
```

actually produces the expected performance on target devices.

---

# 53. WebGPU

WebGPU may be used as an acceleration path.

Proposed architecture:

```text
Browser
  │
  ├── WebGPU available
  │       ↓
  │   benchmark / use
  │
  └── otherwise
          ↓
      WASM SIMD
```

Do not make WebGPU the only runtime path if the factory environment must support heterogeneous hardware.

---

# 54. Runtime Capability Detection

At startup:

```text
Check:
WebAssembly
SIMD
Threads
SharedArrayBuffer
WebGPU
Camera API
```

Produce:

```json
{
  "wasm": true,
  "simd": true,
  "threads": true,
  "webgpu": false
}
```

Then select an appropriate execution backend.

---

# 55. WebAssembly Threading

Multi-threaded WASM can require appropriate browser security isolation and runtime conditions.

Therefore the deployment environment must be tested for:

- browser support
- SharedArrayBuffer availability
- cross-origin isolation requirements
- worker behavior

This is an implementation constraint that should be verified early.

---

# 56. Model Initialization

Do not load the model on every frame.

Correct:

```text
Application startup
       ↓
Load model once
       ↓
Create inference session
       ↓
Warm up
       ↓
Begin inspection
```

---

# 57. Model Warm-Up

Run several dummy inference calls before production inspection.

Purpose:

- initialize runtime
- initialize WASM
- allocate buffers
- trigger compilation
- identify runtime failures before the line starts

Example:

```text
LOAD MODEL
    ↓
CREATE SESSION
    ↓
WARM-UP × 3–5
    ↓
MEASURE LATENCY
    ↓
READY
```

---

# 58. Frame Processing Loop

The ideal architecture is not:

```text
camera frame
 → React
 → inference
 → React
 → camera frame
 → React
```

Instead:

```text
Camera
  ↓
Frame buffer
  ↓
Preprocessing Worker
  ↓
Inference Worker
  ↓
Postprocessing
  ↓
Result buffer
  ↓
Canvas renderer
```

The UI subscribes to meaningful state changes rather than every internal tensor operation.

---

# 59. Frame Skipping

If inference is slower than the camera:

```text
Camera: 30 FPS
Inference: 25 FPS
```

do not allow an unbounded queue.

Use a latest-frame strategy:

```text
Frame 101
Frame 102
Frame 103
Frame 104
```

If inference is working on 101 and 104 is the latest frame:

```text
discard 102/103
process 104
```

This reduces latency.

---

# 60. Latency Is More Important Than Processing Every Frame

For a moving conveyor, processing an old frame can be worse than skipping a frame.

The objective is:

> **Inspect the most recent relevant frame with predictable latency.**

---

# 61. Ring Buffer

The SRS specifies a five-second in-memory ring buffer.

The system should maintain enough recent frames to provide the requested playback window.

For example:

```text
5-second buffer
×
30 FPS
=
150 frames
```

If the camera runs at another FPS, buffer capacity should be derived dynamically.

---

# 62. Memory Strategy

Do not store full-resolution uncompressed RGBA frames unnecessarily.

Potential memory-heavy design:

```text
1920×1080×4 bytes
×150 frames
```

This can become very large.

Consider:

- lower-resolution playback copies
- encoded JPEG/WebP frames
- shared buffers
- bounded memory
- separate inference and playback representations

The SRS sets a browser heap target below 450 MB during an eight-hour shift.

---

# 63. Performance Budget

The current SRS provides this end-to-end budget:

```text
Frame Capture             16.6 ms
Spatial Preprocessing      4.2 ms
WASM Inference            32.5 ms
Quantification             3.8 ms
WebSocket Transmission     4.5 ms
PLC Response               3.4 ms
────────────────────────────────
TOTAL                     65.0 ms
```

against a target of <80 ms.

---

# 64. AI-Specific Performance Budget

The AI subsystem should internally measure:

```text
preprocess_ms
inference_ms
decode_ms
nms_ms
mask_ms
quantification_ms
total_cv_ms
```

Example:

```json
{
  "preprocess_ms": 4.1,
  "inference_ms": 31.8,
  "nms_ms": 0.8,
  "mask_ms": 1.2,
  "quantification_ms": 1.4,
  "total_cv_ms": 39.3
}
```

---

# 65. Acceptance Targets

The SRS establishes:

| Metric | Target |
|---|---:|
| mAP@0.50:0.95 | ≥88.5% |
| Structural crack recall | ≥99.2% |
| INT8 WASM inference | ≤35 ms |
| False rejection rate | ≤0.4% |

The benchmark methodology specified in the SRS includes 360 held-out NEU images, severe crazing/rupture samples and 2,000 certified defect-free panels for false rejection testing.

These are acceptance targets, not guarantees that a newly trained model will automatically meet them.

---

# 66. Metrics Beyond mAP

mAP alone is insufficient for FabriScan.

Track:

```text
precision
recall
F1
mAP@50
mAP@50:95
per-class recall
per-class precision
false positive rate
false negative rate
mask IoU
area estimation error
latency
memory
```

---

# 67. Per-Class Evaluation

Create a table:

| Class | Precision | Recall | F1 | mAP |
|---|---:|---:|---:|---:|
| Crazing | — | — | — | — |
| Inclusion | — | — | — | — |
| Patches | — | — | — | — |
| Pitted surface | — | — | — | — |
| Rolled-in scale | — | — | — | — |
| Scratches | — | — | — | — |

Never accept only an aggregate score.

A model can achieve strong overall mAP while performing poorly on one safety-critical class.

---

# 68. Crazing Evaluation

Because the SRS specifies ≥99.2% structural-crack recall, crazing deserves a dedicated evaluation suite.

Measure:

```text
recall
false negatives
minimum detectable size
thin-line preservation
mask continuity
```

Test difficult cases:

- low contrast
- partial visibility
- glare
- multiple cracks
- fragmented cracks
- motion blur

---

# 69. False Rejection Evaluation

The SRS sets:

```text
False Rejection Rate ≤0.4%
```

using 2,000 certified defect-free baseline panels.

The test must therefore contain genuinely defect-free material.

Do not create a “clean” dataset artificially by simply removing defects from defective images.

---

# 70. False Negative Evaluation

A missed critical defect can be more consequential than an unnecessary review event.

Track:

```text
critical false negatives
major false negatives
minor false negatives
```

Especially evaluate:

```text
crazing
large scratches
large pitting
large rolled-in scale
critical patches
```

---

# 71. Area Accuracy

Because area drives severity, evaluate physical measurement separately.

For a known physical defect:

```text
Ground truth = 10.0 mm²

Predicted = 9.6 mm²

Absolute error = 0.4 mm²

Relative error = 4%
```

Recommended reporting:

```text
MAE
MAPE where appropriate
median absolute error
95th percentile error
```

---

# 72. Confidence Calibration

A confidence value of:

```text
0.94
```

should not automatically be interpreted as “94% probability of correctness.”

Evaluate confidence calibration.

Potential tools:

- reliability diagrams
- expected calibration error
- threshold sweep

This is especially useful when the frontend displays confidence to operators.

---

# 73. Threshold Tuning

Run validation across:

```text
confidence:
0.20
0.25
0.30
0.35
0.40
0.45
0.50
...
0.90
```

For each threshold calculate:

```text
precision
recall
false rejection
false negative
```

Then choose the operational threshold based on the project's quality/safety requirements.

The SRS default remains:

```text
τconf = 0.40
```

until formally changed.

---

# 74. Model Quantization

The production model must be INT8.

Conceptual flow:

```text
FP32 model
   ↓
Calibration dataset
   ↓
Quantization
   ↓
INT8 model
   ↓
Accuracy evaluation
   ↓
Latency evaluation
   ↓
Browser compatibility
```

---

# 75. Quantization Risk

Quantization can change:

- confidence
- boundary quality
- small-defect recall
- thin-defect detection
- area measurement

Therefore compare:

```text
FP32
vs
INT8
```

for every important metric.

Do not compare only inference speed.

---

# 76. Quantization Acceptance Table

Example:

| Metric | FP32 | INT8 | Allowed change |
|---|---:|---:|---:|
| mAP | — | — | Define experimentally |
| Crazing recall | — | — | Must remain ≥ target |
| FPR | — | — | Must remain within target |
| Inference | — | — | ≤35 ms |
| Area error | — | — | Define experimentally |

The SRS establishes the final acceptance thresholds but does not specify an allowable FP32→INT8 accuracy degradation.

---

# 77. Quantization Calibration Dataset

Use representative images covering:

- all six classes
- different lighting
- defect sizes
- surface finishes
- camera exposure
- normal defect-free panels

Do not calibrate exclusively on easy images.

---

# 78. Model Versioning

Every model must have a version.

Example:

```text
FS-SEG-1.0.0
FS-SEG-1.0.1
FS-SEG-1.1.0
```

Store metadata:

```json
{
  "model_version": "FS-SEG-1.0.0",
  "architecture": "YOLOv8-Seg",
  "input_size": [640, 640],
  "quantization": "INT8",
  "classes": 6,
  "confidence_threshold": 0.40,
  "iou_threshold": 0.45
}
```

---

# 79. Model Integrity

The deployed model should have a checksum/hash.

Example:

```text
model_sha256
```

At startup:

```text
load model
 ↓
calculate/verify hash
 ↓
if valid → initialize
if invalid → reject model
```

This complements the system's broader tamper-evident audit requirements.

---

# 80. Model Registry

Recommended structure:

```text
models/
│
├── FS-SEG-1.0.0/
│   ├── model.onnx
│   ├── metadata.json
│   └── checksum.txt
│
├── FS-SEG-1.1.0/
│   ├── model.onnx
│   ├── metadata.json
│   └── checksum.txt
```

Only one model should be marked:

```text
ACTIVE
```

at a given production station.

---

# 81. Training Experiment Tracking

Recommended tool:

### MLflow

Use it to track:

- experiment ID
- dataset version
- hyperparameters
- metrics
- model artifacts
- training duration
- git commit
- model version

This is a `[PROPOSED]` tooling choice.

---

# 82. Dataset Versioning

Recommended:

### DVC

or an equivalent versioning strategy.

Track:

```text
dataset version
annotation version
training configuration
model version
```

A production model should always be traceable back to the dataset and code used to create it.

---

# 83. Training Configuration

Example:

```yaml
model: yolov8-seg
imgsz: 640
epochs: 100
batch: 16
optimizer: auto
```

These values are examples, not final production settings.

Training hyperparameters should be determined experimentally.

---

# 84. Data Augmentation

Potential augmentation:

```text
horizontal flip
small rotation
scale
translation
brightness
contrast
blur
noise
```

However, augmentations must reflect the physical manufacturing environment.

Avoid unrealistic transformations.

For example, aggressive perspective warping may create images that do not resemble actual camera geometry.

---

# 85. Augmentation for Scratches

Potentially useful:

- slight rotation
- brightness variation
- contrast variation
- mild blur
- sensor noise

Be careful with:

- aggressive cropping
- strong blur
- morphology

because these can erase thin scratches.

---

# 86. Augmentation for Crazing

Crazing requires particularly careful augmentation.

Do not destroy fine cracks.

Potentially useful:

- controlled contrast variation
- illumination variation
- mild sensor noise

Avoid:

- heavy downsampling
- strong blur
- aggressive erosion

---

# 87. Hard-Negative Mining

After initial deployment testing, collect:

```text
false positives
```

and add them to a hard-negative dataset.

Example:

```text
reflection
    ↓
incorrectly classified as scratch
    ↓
capture image
    ↓
label as defect-free
    ↓
retrain
```

This is one of the most valuable iterative-improvement mechanisms for the project.

---

# 88. Defect-Free Dataset

The system must have a substantial clean-panel dataset.

It should contain difficult normal conditions:

- reflections
- oil marks
- normal texture
- machining marks
- lighting variation
- dust
- harmless discoloration

The goal is not merely:

```text
easy clean image
```

but:

```text
realistic non-defect appearance
```

---

# 89. Domain Shift

The model may encounter different:

- plants
- cameras
- lighting
- materials
- panel geometries
- surface finishes

Therefore production deployment should monitor for domain shift.

Possible indicators:

```text
confidence distribution
false positive rate
class distribution
image quality
feature distribution
```

---

# 90. Camera-Specific Calibration

Each camera should have a configuration:

```json
{
  "cameraId": "CAM-01",
  "resolution": [1280, 720],
  "fps": 30,
  "pixelsPerMm": 12.42,
  "confidenceThreshold": 0.40,
  "iouThreshold": 0.45
}
```

The model remains the same, but optical calibration can vary by camera.

---

# 91. Camera Placement

AI accuracy is strongly dependent on optics.

The engineering team must document:

- camera height
- camera angle
- lens
- field of view
- inspection area
- working distance
- lighting
- expected part position

A better model cannot fully compensate for fundamentally inadequate imaging.

---

# 92. Smartphone Mode

For zero-additional-hardware demonstrations and portable inspection, smartphone cameras can act as the image source.

The AI pipeline remains:

```text
Phone camera
 ↓
getUserMedia
 ↓
frame
 ↓
640×640
 ↓
YOLOv8-Seg
 ↓
defect
```

However, smartphone mode should be considered a separate optical operating condition.

A model trained exclusively on fixed industrial-camera images should not automatically be assumed to perform equivalently on smartphone imagery.

---

# 93. Smartphone Domain Dataset

If smartphone operation becomes a supported product mode, add training/validation data from:

- different phone models
- different camera sensors
- daylight
- factory lighting
- different distances
- hand-held motion
- autofocus behavior
- exposure changes

---

# 94. AI Engine Error Taxonomy

Every failure should have a recognizable category.

```text
MODEL_LOAD_ERROR
MODEL_RUNTIME_ERROR
INVALID_INPUT
CAMERA_FRAME_INVALID
LOW_IMAGE_QUALITY
INFERENCE_TIMEOUT
POSTPROCESSING_ERROR
CALIBRATION_MISSING
CALIBRATION_INVALID
UNSUPPORTED_RUNTIME
MEMORY_PRESSURE
```

---

# 95. Inference Timeout

If inference exceeds an operational timeout:

```text
Inference timeout
      ↓
do not treat as PASS
      ↓
mark inspection unavailable/degraded
      ↓
fail-safe handling
```

The system must never silently convert an AI failure into:

```text
NO DEFECT
```

---

# 96. AI Fail-Safe Principle

The most important rule:

> **Unknown is not the same as Pass.**

Valid results:

```text
PASS
REJECT
```

But system-level state may also be:

```text
INSPECTION UNAVAILABLE
```

If the camera or inference engine fails, the system should not pretend the part is defect-free.

This aligns with the SRS fail-safe requirement for sensor disconnection or FPS degradation.

---

# 97. AI Result Lifecycle

```text
FRAME RECEIVED
      ↓
FRAME VALID?
      │
   NO ─────→ INSPECTION INVALID
      │
     YES
      ↓
PREPROCESS
      ↓
INFERENCE
      ↓
POSTPROCESS
      ↓
VALID DETECTIONS?
      │
   NO ─────→ PASS / NO DEFECT
      │
     YES
      ↓
MASK
      ↓
AREA
      ↓
SEVERITY
      ↓
REJECTION RULE
      ↓
INSPECTION RESULT
```

---

# 98. Rejection Decision Engine

The AI engine should return a structured severity result.

The actuator service determines the physical action.

Example:

```text
AI
 ↓
CRITICAL
 ↓
Decision Engine
 ↓
REJECT = true
 ↓
Actuator Gateway
```

This separation makes the system safer and easier to test.

---

# 99. Major Defect Aggregation

The SRS permits rejection when a configurable number of Major Anomalies occur within a single panel.

Example:

```text
Major threshold = 3

Defect 1 → MAJOR
Defect 2 → MAJOR
Defect 3 → MAJOR

Panel → REJECT
```

This threshold should be a configuration parameter rather than hardcoded.

---

# 100. Temporal Consistency

A moving part can produce multiple frames containing the same defect.

Do not count:

```text
same physical defect
frame 100
frame 101
frame 102
```

as three separate production defects.

A future tracking layer may associate detections across frames.

Potential methods:

- centroid tracking
- IoU tracking
- Kalman filtering
- ByteTrack-style association

This is `[PROPOSED / FUTURE]` unless panel-level synchronization already guarantees one decision per panel.

---

# 101. Panel-Level Inspection

The system ultimately needs a notion of:

```text
one physical panel
```

rather than simply:

```text
one frame
```

Potential panel identification methods:

- conveyor timing
- trigger signal
- barcode
- serial number
- visual identification
- PLC event
- operator selection

The current SRS references panel serial IDs but does not fully define how those IDs are obtained.

Therefore this interface needs to be resolved during backend/industrial integration.

---

# 102. Explainability

The system should be able to show:

```text
What was detected?
Where?
How confident?
How large?
Why was it critical?
What action occurred?
```

Example:

```text
SCRATCH
Confidence: 94.12%
Area: 14.82 mm²

Severity rule:
>10.0 mm² = CRITICAL

Action:
PNEUMATIC REJECTION
```

This is more useful than simply displaying:

```text
AI: 94%
```

---

# 103. AI Debug Mode

Administrators should have an optional diagnostic mode showing:

```text
Input resolution
Inference backend
Inference time
Postprocess time
FPS
Model version
Confidence threshold
IoU threshold
Detected objects
Mask area
Memory
```

This should not be visible by default to ordinary line operators.

---

# 104. AI Benchmark Tool

Create a dedicated internal benchmark page/tool.

Input:

```text
model
dataset
runtime
device
resolution
```

Output:

```text
mean latency
p50 latency
p95 latency
p99 latency
FPS
memory
accuracy
```

---

# 105. Latency Statistics

Do not report only:

```text
32 ms
```

Measure:

```text
mean
median
p95
p99
max
```

Industrial systems care about predictable worst-case behavior.

---

# 106. Browser Benchmark Matrix

Benchmark on representative devices.

Example:

| Device | Runtime | Inference |
|---|---|---:|
| Intel i5-1135G7 | WASM SIMD | — |
| Ryzen 5 | WASM SIMD | — |
| ARM laptop | WASM SIMD | — |
| Industrial Panel PC | WASM SIMD | — |
| Modern browser | WebGPU | — |
| Smartphone | WASM/WebGPU | — |

The SRS specifically names an Intel i5-1135G7 for the ≤35 ms benchmark.

---

# 107. Browser Compatibility

The baseline browser environment in the SRS is:

```text
Chrome 118+
Edge 118+
```

with WebAssembly SIMD and WebGL/WebGPU acceleration.

The AI engine should therefore maintain a compatibility matrix rather than assuming identical performance across browsers.

---

# 108. AI Pipeline Logging

Each production inspection should be able to record:

```text
model version
runtime
confidence threshold
IoU threshold
inference latency
camera ID
calibration version
defects
decision
```

This allows later investigation of:

> Which model and configuration produced this decision?

---

# 109. Reproducibility

A production result should ideally be reproducible from:

```text
image
model version
model hash
preprocessing version
configuration
calibration
postprocessing version
```

This is essential for quality investigations.

---

# 110. AI Configuration Object

Recommended:

```json
{
  "modelVersion": "FS-SEG-1.0.0",
  "confidenceThreshold": 0.40,
  "iouThreshold": 0.45,
  "maskThreshold": 0.50,
  "inputSize": 640,
  "pixelsPerMm": 12.42,
  "runtime": "wasm-simd"
}
```

---

# 111. Separation of Configuration and Code

Never hardcode:

```text
0.40
0.45
12.42
```

throughout the source code.

Use configuration.

Bad:

```typescript
if (confidence > 0.4)
```

Better:

```typescript
if (confidence > config.confidenceThreshold)
```

This makes the system testable and auditable.

---

# 112. Test Architecture

The AI subsystem should have:

```text
unit tests
integration tests
model tests
performance tests
browser tests
regression tests
```

---

# 113. Unit Tests

Test:

- letterbox calculation
- coordinate restoration
- mask thresholding
- NMS
- area calculation
- severity rules
- calibration
- FTR
- PPM

Example:

```text
100 pixels
K = 10 px/mm

Area = 100 / 100
     = 1 mm²
```

---

# 114. NMS Tests

Construct synthetic overlapping boxes.

Example:

```text
Box A confidence 0.90
Box B confidence 0.80
IoU = 0.60
```

With:

```text
IoU threshold = 0.45
```

B should be suppressed.

---

# 115. Mask Tests

Verify:

```text
known mask
 ↓
known pixel count
 ↓
known physical area
```

Example:

```text
10,000 mask pixels
K = 100 px/mm

area = 10,000 / 10,000
     = 1 mm²
```

---

# 116. Severity Tests

For every class test:

```text
just below threshold
exactly at threshold
just above threshold
```

This is essential.

For example, scratches:

```text
9.99 mm²
10.00 mm²
10.01 mm²
```

The classification at boundary values must be explicitly defined.

---

# 117. Model Regression Tests

Maintain a fixed test suite.

Every new model must be compared against the previous production model.

Do not deploy merely because the new model has a higher overall mAP.

Compare:

```text
critical recall
false rejection
per-class recall
area accuracy
latency
memory
```

---

# 118. Shadow Testing

Before replacing the production model:

```text
Production model → actual decision
New model → observe only
```

The new model should not actuate the line.

Compare outputs.

This can reveal unexpected production behavior.

---

# 119. Canary Deployment

If multiple inspection stations exist:

```text
Station 01 → new model
Station 02–N → existing model
```

Compare:

- defect rates
- false rejects
- latency
- stability

Only after validation should the model be rolled out broadly.

---

# 120. Rollback

Every model deployment must have a rollback mechanism.

Example:

```text
ACTIVE
FS-SEG-1.1.0

PREVIOUS
FS-SEG-1.0.0
```

If a model fails:

```text
disable 1.1.0
restore 1.0.0
```

---

# 121. AI Deployment Package

Recommended production package:

```text
fabriscan-ai/
│
├── model.onnx
├── metadata.json
├── checksum.sha256
├── preprocessing.json
├── class-map.json
├── thresholds.json
└── version.txt
```

---

# 122. Example Class Map

```json
{
  "0": "crazing",
  "1": "inclusion",
  "2": "patches",
  "3": "pitted_surface",
  "4": "rolled_in_scale",
  "5": "scratches"
}
```

This prevents class-index ambiguity.

---

# 123. AI Engine Internal Modules

Recommended implementation:

```text
ai/
│
├── camera/
├── preprocessing/
├── inference/
├── postprocessing/
├── segmentation/
├── quantification/
├── severity/
├── tracking/
├── calibration/
├── runtime/
├── diagnostics/
└── types/
```

---

# 124. Preprocessing Module

Responsibilities:

```text
validateFrame()
letterbox()
convertColor()
normalize()
toCHW()
createTensor()
```

---

# 125. Inference Module

Responsibilities:

```text
loadModel()
initializeRuntime()
warmup()
infer()
dispose()
```

---

# 126. Postprocessing Module

Responsibilities:

```text
decodeBoxes()
decodeClasses()
decodeConfidence()
decodeMasks()
applyConfidenceFilter()
applyNMS()
```

---

# 127. Segmentation Module

Responsibilities:

```text
reconstructMask()
thresholdMask()
removePadding()
resizeMask()
extractContour()
```

---

# 128. Quantification Module

Responsibilities:

```text
countMaskPixels()
calculateAreaMm2()
calculateCentroid()
calculateBoundingBox()
calculateAspectRatio()
```

---

# 129. Severity Module

Responsibilities:

```text
classifySeverity()
isCritical()
shouldReject()
```

This module should contain deterministic business rules rather than neural-network logic.

---

# 130. Calibration Module

Responsibilities:

```text
loadCalibration()
validateCalibration()
calculatePixelsPerMm()
convertPixelAreaToMm2()
```

---

# 131. Runtime Module

Responsibilities:

```text
detectCapabilities()
selectBackend()
initializeWorkers()
monitorLatency()
monitorMemory()
```

---

# 132. Diagnostics Module

Responsibilities:

```text
getFPS()
getInferenceLatency()
getMemoryUsage()
getRuntimeStatus()
getModelStatus()
```

---

# 133. AI/CV Architecture

Final conceptual architecture:

```text
                  CAMERA
                    │
                    ▼
             FRAME ACQUISITION
                    │
                    ▼
             IMAGE QUALITY GATE
                    │
                    ▼
              PREPROCESSING
          ┌─────────┴─────────┐
          │                   │
      Letterbox            Normalize
          │                   │
          └─────────┬─────────┘
                    ▼
             1×3×640×640
                    │
                    ▼
            YOLOv8-Seg INT8
                    │
             ONNX Runtime Web
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
       BOXES              MASK DATA
          │                   │
          └─────────┬─────────┘
                    ▼
               NMS + MASK
              RECONSTRUCTION
                    │
                    ▼
             PIXEL MASK
                    │
                    ▼
              QUANTIFICATION
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
       Area mm²             Geometry
          │
          ▼
       SEVERITY
          │
          ▼
    DECISION ENGINE
          │
    ┌─────┴─────┐
    ▼           ▼
  PASS        REJECT
    │           │
    ▼           ▼
Analytics    Actuation
```

---

# 134. Most Important Engineering Principle

The neural network is only one component.

The actual FabriScan intelligence pipeline is:

```text
GOOD IMAGE
+
GOOD CALIBRATION
+
GOOD MODEL
+
GOOD POSTPROCESSING
+
GOOD MEASUREMENT
+
GOOD DECISION RULES
=
RELIABLE INSPECTION
```

A highly accurate model cannot compensate for:

- poor lighting
- bad camera placement
- incorrect calibration
- broken preprocessing
- incorrect mask scaling
- incorrect NMS
- incorrect area conversion
- incorrect severity boundaries

---

# 135. AI Engine Definition of Done

The AI/CV subsystem should only be considered production-ready when all of the following are demonstrated:

### Model

- six defect classes work
- segmentation masks are valid
- model is exported to ONNX
- INT8 model works
- model hash is tracked
- model version is tracked

### Accuracy

- mAP target achieved
- structural-crack recall target achieved
- false-rejection target achieved
- per-class metrics documented
- critical false negatives investigated

### Computer Vision

- letterbox is correct
- coordinate restoration is correct
- masks are correctly reconstructed
- NMS is correct
- area calculation is correct
- calibration is validated

### Runtime

- WASM SIMD works
- multithreaded runtime works where supported
- WebGPU fallback/alternative is tested
- model warm-up works
- inference ≤35 ms on target benchmark hardware

### Reliability

- invalid frame detected
- camera freeze detected
- low FPS detected
- inference timeout detected
- model loading failure handled
- memory growth monitored
- unknown state is never silently treated as PASS

### Integration

- inspection result reaches frontend
- rejection decision reaches actuation layer
- model/version metadata is logged
- inspection event is traceable

---

# 136. Final AI/ML Philosophy

FabriScan should not be designed as:

> **“We trained a YOLO model.”**

It should be engineered as:

> **“We built a deterministic, measurable, traceable edge computer-vision pipeline in which a neural network is one component of the inspection system.”**

The complete chain is:

```text
IMAGE
 ↓
PREPROCESS
 ↓
AI INFERENCE
 ↓
SEGMENTATION
 ↓
POSTPROCESS
 ↓
PHYSICAL MEASUREMENT
 ↓
SEVERITY RULE
 ↓
INSPECTION DECISION
 ↓
ACTUATION
 ↓
AUDIT
```

That distinction is fundamental to making FabriScan an engineering system rather than merely an AI demonstration.
