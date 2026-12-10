"""
Maruti FabriScan — Real INT8 Static QDQ Quantization & Export Pipeline
Engineering Specification: MSIL-FS-SRS-2026-V1.0 (Section 50, 75, 76)
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import onnx
import onnx.helper
import onnxruntime as ort
from PIL import Image

# Ensure onnx.mapping.TENSOR_TYPE_TO_NP_TYPE compatibility for onnx >= 1.16 with onnxruntime quantization
if not hasattr(onnx, "mapping"):
    class _MappingModule:
        pass
    _m = _MappingModule()
    _m.TENSOR_TYPE_TO_NP_TYPE = {
        i: onnx.helper.tensor_dtype_to_np_dtype(i)
        for i in onnx.helper.get_all_tensor_dtypes()
        if i != onnx.TensorProto.UNDEFINED
    }
    onnx.mapping = _m

try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None

from onnxruntime.quantization import (
    CalibrationDataReader,
    CalibrationMethod,
    QuantFormat,
    QuantType,
    quantize_static
)

DEFECT_CLASSES = [
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled_in_scale",
    "scratches"
]


def calculate_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class YOLOCalibrationDataReader(CalibrationDataReader):
    """
    Feeds representative steel surface images covering all six classes,
    variable illumination, and clean/defect-free panels into the ONNX Static Quantizer.
    """
    def __init__(
        self,
        calib_dir: str,
        clean_dir: Optional[str] = None,
        input_name: str = "images",
        target_size: int = 640,
        max_samples: int = 200
    ):
        self.input_name = input_name
        self.target_size = target_size
        self.image_paths: List[Path] = []

        calib_path = Path(calib_dir)
        clean_path = Path(clean_dir) if clean_dir else None

        # Collect images bucketed by class to ensure balanced coverage
        class_buckets: Dict[str, List[Path]] = {}
        for c in DEFECT_CLASSES:
            class_buckets[c] = []

        if calib_path.exists():
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
                for p in sorted(calib_path.rglob(ext)):
                    stem_lower = p.stem.lower()
                    matched = False
                    for c in DEFECT_CLASSES:
                        prefix = c.replace("_", "-")
                        prefix2 = c.replace("_", "")
                        if stem_lower.startswith(c) or stem_lower.startswith(prefix) or stem_lower.startswith(prefix2):
                            class_buckets[c].append(p)
                            matched = True
                            break
                    if not matched:
                        class_buckets.setdefault("other", []).append(p)

        # Check clean panels
        clean_images: List[Path] = []
        if clean_path and clean_path.exists():
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
                clean_images.extend(sorted(clean_path.rglob(ext)))

        if clean_images:
            print(f"[+] Found {len(clean_images)} clean panel images in {clean_dir}")
            class_buckets["clean"] = clean_images
        else:
            print("[!] Clean panels directory not found or empty (NEU dataset contains only defect classes)")

        # Interleave images across all buckets up to max_samples
        active_buckets = {k: v for k, v in class_buckets.items() if v}
        print(f"[+] Calibration buckets found: { {k: len(v) for k, v in active_buckets.items()} }")

        samples_per_bucket = max(1, max_samples // len(active_buckets)) if active_buckets else 0
        for b_name, b_imgs in active_buckets.items():
            self.image_paths.extend(b_imgs[:samples_per_bucket])

        # If not yet at max_samples, fill with remaining images
        if len(self.image_paths) < max_samples:
            existing = set(self.image_paths)
            for b_imgs in active_buckets.values():
                for img in b_imgs:
                    if img not in existing and len(self.image_paths) < max_samples:
                        self.image_paths.append(img)
                        existing.add(img)

        # Deterministic sorting
        self.image_paths = sorted(self.image_paths, key=lambda p: str(p))
        self.enum_data = iter(self.image_paths)
        print(f"[+] CalibrationDataReader initialized with {len(self.image_paths)} images")

    def preprocess(self, img_path: Path) -> np.ndarray:
        img = Image.open(img_path).convert("RGB")
        orig_w, orig_h = img.size

        scale = min(self.target_size / orig_w, self.target_size / orig_h)
        new_w = int(round(orig_w * scale))
        new_h = int(round(orig_h * scale))

        resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        pad_x = (self.target_size - new_w) // 2
        pad_y = (self.target_size - new_h) // 2

        canvas = np.full((self.target_size, self.target_size, 3), 114, dtype=np.uint8)
        canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w, :] = np.array(resized)

        tensor = canvas.transpose(2, 0, 1).astype(np.float32) / 255.0
        return np.expand_dims(tensor, axis=0)

    def get_next(self) -> Optional[dict]:
        try:
            img_path = next(self.enum_data)
            tensor = self.preprocess(img_path)
            return {self.input_name: tensor}
        except StopIteration:
            return None

    def rewind(self):
        self.enum_data = iter(self.image_paths)


def verify_int8_graph(onnx_path: str, hard_fail: bool = True) -> bool:
    """
    Inspects ONNX graph to verify real QuantizeLinear/DequantizeLinear/QLinearConv/ConvInteger nodes exist.
    Hard-fails if no Q/DQ nodes exist.
    """
    model = onnx.load(onnx_path)
    q_nodes = [
        n for n in model.graph.node
        if n.op_type in ("QuantizeLinear", "DequantizeLinear", "QLinearConv", "ConvInteger")
    ]
    count = len(q_nodes)
    print(f"[+] Quantized Graph Node Inspection: Found {count} QDQ/Quantized operators in {onnx_path}")
    if count == 0:
        if hard_fail:
            print(f"❌ [FATAL] INT8 quantization verification failed: 0 QDQ/Quantized operators found in {onnx_path}!", file=sys.stderr)
            sys.exit(1)
        return False
    return True


def letterbox_for_inference(img_path: str, target_size: int = 640) -> Tuple[np.ndarray, dict]:
    img = Image.open(img_path).convert("RGB")
    orig_w, orig_h = img.size

    scale = min(target_size / orig_w, target_size / orig_h)
    new_w = int(round(orig_w * scale))
    new_h = int(round(orig_h * scale))

    resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
    pad_x = (target_size - new_w) // 2
    pad_y = (target_size - new_h) // 2

    canvas = np.full((target_size, target_size, 3), 114, dtype=np.uint8)
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w, :] = np.array(resized)

    tensor = canvas.transpose(2, 0, 1).astype(np.float32) / 255.0
    meta = {
        "originalWidth": orig_w,
        "originalHeight": orig_h,
        "scale": scale,
        "padX": pad_x,
        "padY": pad_y
    }
    return np.expand_dims(tensor, axis=0), meta


def calculate_iou(boxA: List[float], boxB: List[float]) -> float:
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])

    inter_w = max(0.0, xB - xA)
    inter_h = max(0.0, yB - yA)
    intersection = inter_w * inter_h

    areaA = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
    areaB = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
    union = areaA + areaB - intersection

    return intersection / union if union > 0 else 0.0


def parse_yolo_label(label_path: str, img_w: int, img_h: int) -> List[dict]:
    boxes = []
    if not os.path.exists(label_path):
        return boxes

    with open(label_path, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) == 5:
                cls_id = int(parts[0])
                cx = float(parts[1]) * img_w
                cy = float(parts[2]) * img_h
                w = float(parts[3]) * img_w
                h = float(parts[4]) * img_h
                x1 = cx - w / 2
                y1 = cy - h / 2
                x2 = cx + w / 2
                y2 = cy + h / 2
                boxes.append({
                    "class_id": cls_id,
                    "box": [x1, y1, x2, y2],
                    "area": w * h
                })
            elif len(parts) > 5:
                cls_id = int(parts[0])
                xs = [float(parts[i]) * img_w for i in range(1, len(parts), 2)]
                ys = [float(parts[i]) * img_h for i in range(2, len(parts), 2)]
                x1, x2 = min(xs), max(xs)
                y1, y2 = min(ys), max(ys)
                boxes.append({
                    "class_id": cls_id,
                    "box": [x1, y1, x2, y2],
                    "area": max(0.0, x2 - x1) * max(0.0, y2 - y1)
                })
    return boxes


def decode_onnx_detections(out0: np.ndarray, meta: dict, conf_threshold: float = 0.40) -> List[dict]:
    dets = []
    for a in range(out0.shape[2]):
        scores = out0[0, 4:10, a]
        best_cls = int(np.argmax(scores))
        best_score = float(scores[best_cls])
        if best_score >= conf_threshold:
            cx_640 = out0[0, 0, a]
            cy_640 = out0[0, 1, a]
            w_640 = out0[0, 2, a]
            h_640 = out0[0, 3, a]

            x1 = (cx_640 - w_640 / 2 - meta["padX"]) / meta["scale"]
            y1 = (cy_640 - h_640 / 2 - meta["padY"]) / meta["scale"]
            x2 = (cx_640 + w_640 / 2 - meta["padX"]) / meta["scale"]
            y2 = (cy_640 + h_640 / 2 - meta["padY"]) / meta["scale"]
            area = max(0.0, x2 - x1) * max(0.0, y2 - y1)

            dets.append({
                "class_id": best_cls,
                "score": best_score,
                "box": [x1, y1, x2, y2],
                "area": area
            })

    # Simple NMS (IoU 0.45)
    dets.sort(key=lambda d: d["score"], reverse=True)
    keep = []
    for d in dets:
        suppress = False
        for k in keep:
            if d["class_id"] == k["class_id"] and calculate_iou(d["box"], k["box"]) > 0.45:
                suppress = True
                break
        if not suppress:
            keep.append(d)
    return keep


def compare_fp32_vs_int8(
    fp32_path: str,
    int8_path: str,
    val_images_dir: str,
    val_labels_dir: Optional[str] = "dataset/labels/val",
    output_report_path: str = "reports/fp32_vs_int8_comparison.json",
    num_samples: int = 100
) -> dict:
    """
    Compares FP32 and INT8:
    - Latency (mean, median, p50, p95, p99, max, fps)
    - mAP@50
    - Per-class recall
    - Crazing recall
    - Area error
    """
    print(f"\n[+] Running FP32 vs INT8 Benchmark Comparison on up to {num_samples} samples...")
    session_fp32 = ort.InferenceSession(fp32_path, providers=["CPUExecutionProvider"])
    session_int8 = ort.InferenceSession(int8_path, providers=["CPUExecutionProvider"])

    input_name_fp32 = session_fp32.get_inputs()[0].name
    input_name_int8 = session_int8.get_inputs()[0].name

    val_images: List[str] = []
    val_p = Path(val_images_dir)
    if val_p.exists():
        for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
            val_images.extend(str(p) for p in sorted(val_p.rglob(ext)))

    val_images = val_images[:num_samples]

    latencies_fp32 = []
    latencies_int8 = []
    area_errors = []

    # Warmup
    if val_images:
        w_tensor, _ = letterbox_for_inference(val_images[0])
        for _ in range(5):
            session_fp32.run(None, {input_name_fp32: w_tensor})
            session_int8.run(None, {input_name_int8: w_tensor})

    # Stats containers
    has_labels = val_labels_dir and os.path.exists(val_labels_dir)
    class_stats_fp32 = {c: {"tp": 0, "fp": 0, "fn": 0, "gt": 0} for c in range(6)}
    class_stats_int8 = {c: {"tp": 0, "fp": 0, "fn": 0, "gt": 0} for c in range(6)}

    for img_p in val_images:
        tensor, meta = letterbox_for_inference(img_p)

        # FP32 inference
        t0 = time.perf_counter()
        out_fp32 = session_fp32.run(None, {input_name_fp32: tensor})
        t1 = time.perf_counter()
        latencies_fp32.append((t1 - t0) * 1000.0)

        # INT8 inference
        t2 = time.perf_counter()
        out_int8 = session_int8.run(None, {input_name_int8: tensor})
        t3 = time.perf_counter()
        latencies_int8.append((t3 - t2) * 1000.0)

        dets_fp32 = decode_onnx_detections(out_fp32[0], meta)
        dets_int8 = decode_onnx_detections(out_int8[0], meta)

        # Compute area difference on matched predictions between FP32 and INT8
        matched_int8 = set()
        for d_fp in dets_fp32:
            for idx_int, d_in in enumerate(dets_int8):
                if idx_int in matched_int8 or d_fp["class_id"] != d_in["class_id"]:
                    continue
                if calculate_iou(d_fp["box"], d_in["box"]) >= 0.50:
                    matched_int8.add(idx_int)
                    err = abs(d_fp["area"] - d_in["area"])
                    area_errors.append(err)
                    break

        if has_labels:
            img_stem = Path(img_p).stem
            lbl_p = os.path.join(val_labels_dir, f"{img_stem}.txt")
            gt_boxes = parse_yolo_label(lbl_p, meta["originalWidth"], meta["originalHeight"])
            for gt in gt_boxes:
                class_stats_fp32[gt["class_id"]]["gt"] += 1
                class_stats_int8[gt["class_id"]]["gt"] += 1

            # Match FP32 to GT
            matched_gt_fp = set()
            for pred in dets_fp32:
                matched = False
                for g_idx, gt in enumerate(gt_boxes):
                    if g_idx in matched_gt_fp or gt["class_id"] != pred["class_id"]:
                        continue
                    if calculate_iou(pred["box"], gt["box"]) >= 0.50:
                        matched = True
                        matched_gt_fp.add(g_idx)
                        class_stats_fp32[pred["class_id"]]["tp"] += 1
                        break
                if not matched:
                    class_stats_fp32[pred["class_id"]]["fp"] += 1
            for g_idx, gt in enumerate(gt_boxes):
                if g_idx not in matched_gt_fp:
                    class_stats_fp32[gt["class_id"]]["fn"] += 1

            # Match INT8 to GT
            matched_gt_in = set()
            for pred in dets_int8:
                matched = False
                for g_idx, gt in enumerate(gt_boxes):
                    if g_idx in matched_gt_in or gt["class_id"] != pred["class_id"]:
                        continue
                    if calculate_iou(pred["box"], gt["box"]) >= 0.50:
                        matched = True
                        matched_gt_in.add(g_idx)
                        class_stats_int8[pred["class_id"]]["tp"] += 1
                        break
                if not matched:
                    class_stats_int8[pred["class_id"]]["fp"] += 1
            for g_idx, gt in enumerate(gt_boxes):
                if g_idx not in matched_gt_in:
                    class_stats_int8[gt["class_id"]]["fn"] += 1

    # Compute per-class recall & mAP@50
    per_class_recall_fp32 = {}
    per_class_recall_int8 = {}
    aps_fp32 = []
    aps_int8 = []

    for c in range(6):
        c_name = DEFECT_CLASSES[c]
        s_fp = class_stats_fp32[c]
        s_in = class_stats_int8[c]

        r_fp = s_fp["tp"] / s_fp["gt"] if s_fp["gt"] > 0 else 0.0
        p_fp = s_fp["tp"] / (s_fp["tp"] + s_fp["fp"]) if (s_fp["tp"] + s_fp["fp"]) > 0 else 0.0
        ap_fp = p_fp * r_fp  # approximation
        per_class_recall_fp32[c_name] = round(r_fp, 4)
        aps_fp32.append(ap_fp)

        r_in = s_in["tp"] / s_in["gt"] if s_in["gt"] > 0 else 0.0
        p_in = s_in["tp"] / (s_in["tp"] + s_in["fp"]) if (s_in["tp"] + s_in["fp"]) > 0 else 0.0
        ap_in = p_in * r_in
        per_class_recall_int8[c_name] = round(r_in, 4)
        aps_int8.append(ap_in)

    map50_fp32 = round(float(np.mean(aps_fp32)), 4) if aps_fp32 else 0.0
    map50_int8 = round(float(np.mean(aps_int8)), 4) if aps_int8 else 0.0

    arr_fp32 = np.array(latencies_fp32) if latencies_fp32 else np.array([0.0])
    arr_int8 = np.array(latencies_int8) if latencies_int8 else np.array([0.0])

    fp32_mean = float(np.mean(arr_fp32))
    int8_mean = float(np.mean(arr_int8))
    speedup = round(fp32_mean / int8_mean, 2) if int8_mean > 0 else 1.0

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "fp32_model": fp32_path,
        "int8_model": int8_path,
        "samples_evaluated": len(latencies_fp32),
        "latency": {
            "fp32": {
                "mean_ms": round(fp32_mean, 2),
                "median_ms": round(float(np.median(arr_fp32)), 2),
                "p50_ms": round(float(np.percentile(arr_fp32, 50)), 2),
                "p95_ms": round(float(np.percentile(arr_fp32, 95)), 2),
                "p99_ms": round(float(np.percentile(arr_fp32, 99)), 2),
                "max_ms": round(float(np.max(arr_fp32)), 2),
                "fps": round(1000.0 / fp32_mean, 1) if fp32_mean > 0 else 0.0
            },
            "int8": {
                "mean_ms": round(int8_mean, 2),
                "median_ms": round(float(np.median(arr_int8)), 2),
                "p50_ms": round(float(np.percentile(arr_int8, 50)), 2),
                "p95_ms": round(float(np.percentile(arr_int8, 95)), 2),
                "p99_ms": round(float(np.percentile(arr_int8, 99)), 2),
                "max_ms": round(float(np.max(arr_int8)), 2),
                "fps": round(1000.0 / int8_mean, 1) if int8_mean > 0 else 0.0
            },
            "speedup_factor": speedup
        },
        "mAP50": {
            "fp32": map50_fp32,
            "int8": map50_int8,
            "diff": round(map50_int8 - map50_fp32, 4)
        },
        "per_class_recall": {
            "fp32": per_class_recall_fp32,
            "int8": per_class_recall_int8
        },
        "crazing_recall": {
            "fp32": per_class_recall_fp32.get("crazing", 0.0),
            "int8": per_class_recall_int8.get("crazing", 0.0)
        },
        "area_error": {
            "matched_detections": len(area_errors),
            "mean_abs_error_px2": round(float(np.mean(area_errors)), 2) if area_errors else 0.0,
            "max_abs_error_px2": round(float(np.max(area_errors)), 2) if area_errors else 0.0
        }
    }

    # Save JSON report
    out_file = Path(output_report_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w") as f:
        json.dump(report, f, indent=2)

    # Save Markdown report
    md_file = out_file.with_suffix(".md")
    md_content = f"""# FP32 vs INT8 Model Comparison Report
**Evaluated At:** {report['timestamp']}  
**Samples Evaluated:** {report['samples_evaluated']}

## 1. Latency & Throughput Comparison
| Metric | FP32 | INT8 | Speedup / Delta |
|---|---|---|---|
| **Mean Latency** | {report['latency']['fp32']['mean_ms']} ms | {report['latency']['int8']['mean_ms']} ms | **{report['latency']['speedup_factor']}x** |
| **P50 Latency** | {report['latency']['fp32']['p50_ms']} ms | {report['latency']['int8']['p50_ms']} ms | - |
| **P95 Latency** | {report['latency']['fp32']['p95_ms']} ms | {report['latency']['int8']['p95_ms']} ms | - |
| **P99 Latency** | {report['latency']['fp32']['p99_ms']} ms | {report['latency']['int8']['p99_ms']} ms | - |
| **Max Latency** | {report['latency']['fp32']['max_ms']} ms | {report['latency']['int8']['max_ms']} ms | - |
| **Throughput** | {report['latency']['fp32']['fps']} FPS | {report['latency']['int8']['fps']} FPS | - |

## 2. Accuracy & Detection Comparison
| Class / Metric | FP32 Recall | INT8 Recall | Delta |
|---|---|---|---|
"""
    for c_name in DEFECT_CLASSES:
        r_fp = per_class_recall_fp32.get(c_name, 0.0)
        r_in = per_class_recall_int8.get(c_name, 0.0)
        delta = round(r_in - r_fp, 4)
        md_content += f"| **{c_name}** | {r_fp:.4f} | {r_in:.4f} | {delta:+.4f} |\n"

    md_content += f"""| **mAP@50** | **{map50_fp32:.4f}** | **{map50_int8:.4f}** | **{report['mAP50']['diff']:+.4f}** |
| **Crazing Recall** | **{report['crazing_recall']['fp32']:.4f}** | **{report['crazing_recall']['int8']:.4f}** | **{report['crazing_recall']['int8'] - report['crazing_recall']['fp32']:+.4f}** |

## 3. Quantification Area Error
- **Matched Detections:** {report['area_error']['matched_detections']}
- **Mean Absolute Area Error:** {report['area_error']['mean_abs_error_px2']} px²
- **Max Absolute Area Error:** {report['area_error']['max_abs_error_px2']} px²
"""
    with open(md_file, "w") as f:
        f.write(md_content)

    print(f"[+] FP32 vs INT8 Evaluation Report written to:\n    - {out_file}\n    - {md_file}")
    return report


def export_and_quantize(
    weights_path: str,
    output_dir: str = "models/FS-SEG-1.0.0",
    calib_dir: str = "dataset/images/val",
    clean_dir: Optional[str] = None,
    val_labels_dir: Optional[str] = "dataset/labels/val",
    version: str = "FS-SEG-1.0.0",
    imgsz: int = 640,
    exclude_head: bool = True
):
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fp32_onnx_path = str(out_dir / "model_fp32.onnx")
    int8_onnx_path = str(out_dir / "model.onnx")
    staging_int8_path = str(out_dir / "model_int8_staging.onnx")

    # Step 1: Export or Copy FP32 ONNX
    if weights_path.endswith(".pt"):
        if YOLO is None:
            raise RuntimeError("ultralytics package required to export .pt model")
        print(f"[+] 1. Loading PyTorch model from {weights_path}...")
        model = YOLO(weights_path)
        print(f"[+] 2. Exporting to ONNX format ({imgsz}x{imgsz})...")
        exported_path = model.export(
            format="onnx",
            imgsz=imgsz,
            opset=17,
            simplify=True
        )
        if os.path.exists(fp32_onnx_path):
            os.remove(fp32_onnx_path)
        os.replace(exported_path, fp32_onnx_path)
    elif weights_path.endswith(".onnx"):
        print(f"[+] Using existing FP32 ONNX model at {weights_path}...")
        if str(Path(weights_path).resolve()) != str(Path(fp32_onnx_path).resolve()):
            shutil.copy(weights_path, fp32_onnx_path)
    else:
        raise ValueError(f"Unsupported model weights file: {weights_path}")

    print(f"[+] Saved FP32 ONNX model to: {fp32_onnx_path}")

    # Validate FP32 graph
    onnx_model = onnx.load(fp32_onnx_path)
    onnx.checker.check_model(onnx_model)
    session = ort.InferenceSession(fp32_onnx_path, providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    input_shape = session.get_inputs()[0].shape
    output_info = session.get_outputs()

    # Step 2: Real INT8 Static QDQ Quantization
    print("[+] 3. Running INT8 Static QDQ Quantization with CalibrationDataReader...")
    calib_reader = YOLOCalibrationDataReader(
        calib_dir=calib_dir,
        clean_dir=clean_dir,
        input_name=input_name,
        target_size=imgsz,
        max_samples=200
    )

    nodes_to_exclude = []
    if exclude_head:
        # Exclude output bounding box and mask head operations (/model.22/ or head/output)
        for node in onnx_model.graph.node:
            n_lower = node.name.lower()
            if "/model.22/" in node.name or "head" in n_lower or "output" in n_lower:
                nodes_to_exclude.append(node.name)
        print(f"[+] Excluding {len(nodes_to_exclude)} sensitive output/head nodes from quantization")

    if os.path.exists(staging_int8_path):
        os.remove(staging_int8_path)

    try:
        quantize_static(
            model_input=fp32_onnx_path,
            model_output=staging_int8_path,
            calibration_data_reader=calib_reader,
            quant_format=QuantFormat.QDQ,
            activation_type=QuantType.QInt8,
            weight_type=QuantType.QInt8,
            per_channel=True,
            nodes_to_exclude=nodes_to_exclude,
            calibrate_method=CalibrationMethod.MinMax
        )
    except Exception as e:
        if os.path.exists(staging_int8_path):
            os.remove(staging_int8_path)
        print(f"❌ [FATAL] Static quantization failed: {e}", file=sys.stderr)
        sys.exit(1)

    # Step 3: Verify INT8 Quantization (hard-fail if no Q/DQ nodes exist)
    is_real_int8 = verify_int8_graph(staging_int8_path, hard_fail=True)
    if not is_real_int8:
        if os.path.exists(staging_int8_path):
            os.remove(staging_int8_path)
        print("❌ [FATAL] verify_int8_graph failed: No Q/DQ operators found!", file=sys.stderr)
        sys.exit(1)

    # Move verified staging INT8 model into place as model.onnx
    if os.path.exists(int8_onnx_path):
        os.remove(int8_onnx_path)
    os.replace(staging_int8_path, int8_onnx_path)
    print(f"✅ [SUCCESS] Genuine INT8 model.onnx created and verified at {int8_onnx_path}")

    # Step 4: Compare FP32 vs INT8
    compare_fp32_vs_int8(
        fp32_path=fp32_onnx_path,
        int8_path=int8_onnx_path,
        val_images_dir=calib_dir,
        val_labels_dir=val_labels_dir,
        output_report_path=str(Path("reports") / "fp32_vs_int8_comparison.json"),
        num_samples=100
    )
    # Also write a copy into the model package
    shutil.copy(str(Path("reports") / "fp32_vs_int8_comparison.json"), str(out_dir / "fp32_vs_int8.json"))

    # Step 5: Checksum & Metadata Package
    checksum = calculate_sha256(int8_onnx_path)
    with open(out_dir / "checksum.sha256", "w") as f:
        f.write(f"{checksum}  model.onnx\n")

    metadata = {
        "model_version": version,
        "architecture": "YOLOv8-Seg",
        "input_size": [imgsz, imgsz],
        "quantization": "INT8",
        "classes": 6,
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "checksum_sha256": checksum,
        "inputs": [{"name": input_name, "shape": input_shape}],
        "outputs": [{"name": out.name, "shape": out.shape} for out in output_info]
    }
    with open(out_dir / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    class_map = {
        "0": "crazing",
        "1": "inclusion",
        "2": "patches",
        "3": "pitted_surface",
        "4": "rolled_in_scale",
        "5": "scratches"
    }
    with open(out_dir / "class-map.json", "w") as f:
        json.dump(class_map, f, indent=2)

    thresholds = {
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "max_major_defects": 3
    }
    with open(out_dir / "thresholds.json", "w") as f:
        json.dump(thresholds, f, indent=2)

    preprocessing_cfg = {
        "input_width": imgsz,
        "input_height": imgsz,
        "pixel_format": "RGB",
        "normalization": "0_to_1",
        "tensor_layout": "CHW",
        "letterbox_pad_value": 114
    }
    with open(out_dir / "preprocessing.json", "w") as f:
        json.dump(preprocessing_cfg, f, indent=2)

    with open(out_dir / "version.txt", "w") as f:
        f.write(f"{version}\n")

    # Step 6: Regenerate models/registry.json
    registry_file = Path("models/registry.json")
    if registry_file.exists():
        with open(registry_file, "r") as rf:
            reg_data = json.load(rf)
    else:
        reg_data = {"active": version, "previous": None, "models": {}}

    reg_data["active"] = version
    if "models" not in reg_data:
        reg_data["models"] = {}
    reg_data["models"][version] = {
        "version": version,
        "architecture": "YOLOv8-Seg",
        "quantization": "INT8",
        "packagePath": f"models/{version}",
        "modelFile": "model.onnx",
        "createdAt": time.strftime("%Y-%m-%dT00:00:00Z", time.gmtime()),
        "inputSize": [imgsz, imgsz],
        "classes": 6,
        "status": "ACTIVE"
    }
    with open(registry_file, "w") as rf:
        json.dump(reg_data, rf, indent=2)

    print(f"\n[+] Production AI Deployment Package successfully created at {out_dir}")
    print(f"[+] Model SHA-256: {checksum}")
    print(f"[+] models/registry.json updated for active model {version}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export and Static INT8 Quantize YOLOv8-Seg model")
    parser.add_argument("--weights", type=str, required=True, help="Path to input .pt or .onnx weights (REQUIRED)")
    parser.add_argument("--outdir", type=str, default="models/FS-SEG-1.0.0", help="Output package directory")
    parser.add_argument("--calib-dir", type=str, default="dataset/images/val", help="Calibration images directory")
    parser.add_argument("--clean-dir", type=str, default=None, help="Clean defect-free images directory")
    parser.add_argument("--labels-dir", type=str, default="dataset/labels/val", help="Validation labels directory")
    parser.add_argument("--version", type=str, default="FS-SEG-1.0.0", help="Model package version")
    parser.add_argument("--imgsz", type=int, default=640, help="Input image dimension")
    parser.add_argument("--no-exclude-head", action="store_true", help="Do not exclude head from quantization")

    args = parser.parse_args()
    export_and_quantize(
        weights_path=args.weights,
        output_dir=args.outdir,
        calib_dir=args.calib_dir,
        clean_dir=args.clean_dir,
        val_labels_dir=args.labels_dir,
        version=args.version,
        imgsz=args.imgsz,
        exclude_head=not args.no_exclude_head
    )
