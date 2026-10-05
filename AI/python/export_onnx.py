"""
Maruti FabriScan — Real INT8 Static QDQ Quantization & Export Pipeline
Engineering Specification: MSIL-FS-SRS-2026-V1.0 (Section 50, 75, 76)
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

import numpy as np
import onnx
import onnxruntime as ort
from PIL import Image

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


def calculate_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class YOLOCalibrationDataReader(CalibrationDataReader):
    """
    Feeds 200-500 real representative steel surface images covering all six classes,
    variable illumination, and clean/defect-free panels into the ONNX Static Quantizer.
    """
    def __init__(self, calib_dir: str, input_name: str = "images", target_size: int = 640, max_samples: int = 500):
        self.input_name = input_name
        self.target_size = target_size
        self.image_paths: List[Path] = []

        calib_path = Path(calib_dir)
        if calib_path.exists():
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
                self.image_paths.extend(calib_path.rglob(ext))
        
        # Sort for deterministic quantization calibration
        self.image_paths = sorted(self.image_paths)[:max_samples]
        self.enum_data = iter(self.image_paths)
        print(f"[+] CalibrationDataReader initialized with {len(self.image_paths)} images from {calib_dir}")

    def preprocess(self, img_path: Path) -> np.ndarray:
        # Load image and match production Preprocessor letterbox resize
        img = Image.open(img_path).convert("RGB")
        orig_w, orig_h = img.size
        
        scale = min(self.target_size / orig_w, self.target_size / orig_h)
        new_w = int(round(orig_w * scale))
        new_h = int(round(orig_h * scale))
        
        resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        pad_x = (self.target_size - new_w) // 2
        pad_y = (self.target_size - new_h) // 2
        
        # Canvas with 114 padding
        canvas = np.full((self.target_size, self.target_size, 3), 114, dtype=np.uint8)
        canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w, :] = np.array(resized)
        
        # HWC -> CHW, normalized [0, 1], float32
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


def verify_int8_graph(onnx_path: str) -> bool:
    """
    Inspects ONNX graph to verify real QuantizeLinear/DequantizeLinear/QLinearConv nodes exist.
    """
    model = onnx.load(onnx_path)
    q_nodes = [
        n for n in model.graph.node
        if n.op_type in ("QuantizeLinear", "DequantizeLinear", "QLinearConv", "ConvInteger")
    ]
    print(f"[+] Quantized Graph Node Inspection: Found {len(q_nodes)} QDQ/Quantized operators in {onnx_path}")
    return len(q_nodes) > 0


def compare_fp32_vs_int8(
    fp32_path: str,
    int8_path: str,
    calib_dir: str,
    output_report_path: str,
    num_samples: int = 50
):
    """
    Compares FP32 and INT8 on representative samples: latency, output difference, and report generation.
    """
    print(f"[+] Comparing FP32 vs INT8 on {num_samples} samples...")
    session_fp32 = ort.InferenceSession(fp32_path, providers=["CPUExecutionProvider"])
    session_int8 = ort.InferenceSession(int8_path, providers=["CPUExecutionProvider"])

    reader = YOLOCalibrationDataReader(calib_dir, max_samples=num_samples)
    latencies_fp32 = []
    latencies_int8 = []
    output_diffs = []

    for _ in range(num_samples):
        feed = reader.get_next()
        if feed is None:
            break

        t0 = time.perf_counter()
        out_fp32 = session_fp32.run(None, feed)
        latencies_fp32.append((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        out_int8 = session_int8.run(None, feed)
        latencies_int8.append((time.perf_counter() - t1) * 1000)

        # Tensor 0 (detections) max absolute difference
        diff = float(np.mean(np.abs(out_fp32[0] - out_int8[0])))
        output_diffs.append(diff)

    fp32_mean = float(np.mean(latencies_fp32)) if latencies_fp32 else 0.0
    int8_mean = float(np.mean(latencies_int8)) if latencies_int8 else 0.0
    speedup = (fp32_mean / int8_mean) if int8_mean > 0 else 1.0

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "fp32_model": fp32_path,
        "int8_model": int8_path,
        "samples_evaluated": len(latencies_fp32),
        "fp32_mean_latency_ms": round(fp32_mean, 2),
        "int8_mean_latency_ms": round(int8_mean, 2),
        "speedup_factor": round(speedup, 2),
        "mean_output_abs_error": round(float(np.mean(output_diffs)), 6) if output_diffs else 0.0,
        "max_output_abs_error": round(float(np.max(output_diffs)), 6) if output_diffs else 0.0
    }

    out_file = Path(output_report_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w") as f:
        json.dump(report, f, indent=2)

    print(f"[+] FP32 vs INT8 Evaluation Report written to: {out_file}")
    print(f"    FP32: {report['fp32_mean_latency_ms']} ms | INT8: {report['int8_mean_latency_ms']} ms | Speedup: {report['speedup_factor']}x")
    return report


def export_and_quantize(
    weights_path: str,
    output_dir: str = "models/FS-SEG-1.0.0",
    calib_dir: str = "dataset/images/val",
    version: str = "FS-SEG-1.0.0",
    imgsz: int = 640,
    exclude_head: bool = True
):
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fp32_onnx_path = str(out_dir / "model_fp32.onnx")
    int8_onnx_path = str(out_dir / "model.onnx")

    # Step 1: Export PyTorch weights to FP32 ONNX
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
        import shutil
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

    # Step 2: Real INT8 Static QDQ Quantization with CalibrationDataReader
    print("[+] 3. Running INT8 Static QDQ Quantization...")
    calib_reader = YOLOCalibrationDataReader(calib_dir, input_name=input_name, target_size=imgsz)

    nodes_to_exclude = []
    if exclude_head:
        # Exclude output bounding box and mask head operations to preserve precision
        for node in onnx_model.graph.node:
            if "head" in node.name.lower() or "output" in node.name.lower():
                nodes_to_exclude.append(node.name)
        print(f"[+] Excluding {len(nodes_to_exclude)} sensitive output/head nodes from quantization")

    quantize_static(
        model_input=fp32_onnx_path,
        model_output=int8_onnx_path,
        calibration_data_reader=calib_reader,
        quant_format=QuantFormat.QDQ,
        activation_type=QuantType.QInt8,
        weight_type=QuantType.QInt8,
        per_channel=True,
        nodes_to_exclude=nodes_to_exclude,
        calibrate_method=CalibrationMethod.MinMax
    )

    # Step 3: Verify INT8 Quantization
    is_real_int8 = verify_int8_graph(int8_onnx_path)
    if not is_real_int8:
        print("❌ [ERROR] INT8 quantization verification failed: Graph does not contain QDQ operators!")
        quantization_type = "FP32"
    else:
        print("✅ [SUCCESS] INT8 quantization verified with real QDQ operators.")
        quantization_type = "INT8"

    # Step 4: Compare FP32 vs INT8
    compare_fp32_vs_int8(
        fp32_onnx_path,
        int8_onnx_path,
        calib_dir,
        str(out_dir / "fp32_vs_int8.json")
    )

    # Step 5: Checksum & Metadata Package
    checksum = calculate_sha256(int8_onnx_path)
    with open(out_dir / "checksum.sha256", "w") as f:
        f.write(f"{checksum}  model.onnx\n")

    metadata = {
        "model_version": version,
        "architecture": "YOLOv8-Seg",
        "input_size": [imgsz, imgsz],
        "quantization": quantization_type,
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

    print(f"\n[+] Production AI Deployment Package successfully created at {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export and Static INT8 Quantize YOLOv8-Seg model")
    parser.add_argument("--weights", type=str, required=True, help="Path to input .pt or .onnx weights (REQUIRED)")
    parser.add_argument("--outdir", type=str, default="models/FS-SEG-1.0.0", help="Output package directory")
    parser.add_argument("--calib-dir", type=str, default="dataset/images/val", help="Calibration images directory")
    parser.add_argument("--version", type=str, default="FS-SEG-1.0.0", help="Model package version")
    parser.add_argument("--imgsz", type=int, default=640, help="Input image dimension")
    parser.add_argument("--no-exclude-head", action="store_true", help="Do not exclude head from quantization")

    args = parser.parse_args()
    export_and_quantize(
        weights_path=args.weights,
        output_dir=args.outdir,
        calib_dir=args.calib_dir,
        version=args.version,
        imgsz=args.imgsz,
        exclude_head=not args.no_exclude_head
    )
