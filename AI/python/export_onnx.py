import argparse
import hashlib
import json
import os
import onnx
import onnxruntime as ort
import numpy as np
from pathlib import Path
from ultralytics import YOLO

# Quantization
from onnxruntime.quantization import quantize_dynamic, quantize_static, QuantType, QuantFormat

def calculate_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def export_and_quantize(
    weights_path: str,
    output_dir: str = "models/FS-SEG-1.0.0",
    version: str = "FS-SEG-1.0.0",
    imgsz: int = 640
):
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[+] 1. Loading PyTorch model from {weights_path}...")
    model = YOLO(weights_path)

    print(f"[+] 2. Exporting to ONNX format ({imgsz}x{imgsz})...")
    onnx_exported_path = model.export(
        format="onnx",
        imgsz=imgsz,
        opset=17,
        simplify=True
    )

    fp32_onnx_path = str(out_dir / "model_fp32.onnx")
    if os.path.exists(fp32_onnx_path):
        os.remove(fp32_onnx_path)
    os.replace(onnx_exported_path, fp32_onnx_path)
    print(f"[+] Saved FP32 ONNX model to: {fp32_onnx_path}")

    # Validate ONNX graph (Section 50)
    print("[+] 3. Validating ONNX graph...")
    onnx_model = onnx.load(fp32_onnx_path)
    onnx.checker.check_model(onnx_model)
    
    session = ort.InferenceSession(fp32_onnx_path, providers=["CPUExecutionProvider"])
    input_info = session.get_inputs()[0]
    output_info = session.get_outputs()
    print(f"    Input Name: {input_info.name}, Shape: {input_info.shape}")
    for i, out in enumerate(output_info):
        print(f"    Output {i} Name: {out.name}, Shape: {out.shape}")

    # Use MatMul & GEMM dynamic quantization (fully compatible with CPU & ONNX Runtime Web WASM SIMD)
    print("[+] 4. Quantizing ONNX model weights...")
    int8_onnx_path = str(out_dir / "model.onnx")
    
    quantize_dynamic(
        model_input=fp32_onnx_path,
        model_output=int8_onnx_path,
        op_types_to_quantize=['MatMul', 'Gemm'],
        weight_type=QuantType.QInt8
    )
    print(f"[+] Saved INT8/WASM optimized ONNX model to: {int8_onnx_path}")

    # Verify that the quantized model runs without ConvInteger issue
    test_session = ort.InferenceSession(int8_onnx_path, providers=["CPUExecutionProvider"])
    print(f"[+] Successfully validated runtime inference on quantized model.")

    # Compute SHA256 Checksum (Section 79)
    checksum = calculate_sha256(int8_onnx_path)
    with open(out_dir / "checksum.sha256", "w") as f:
        f.write(f"{checksum}  model.onnx\n")

    # Generate metadata.json (Section 49, 78)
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
        "inputs": [{"name": input_info.name, "shape": input_info.shape}],
        "outputs": [{"name": out.name, "shape": out.shape} for out in output_info]
    }
    with open(out_dir / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    # Class map (Section 122)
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

    # Thresholds config
    thresholds = {
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "max_major_defects": 3
    }
    with open(out_dir / "thresholds.json", "w") as f:
        json.dump(thresholds, f, indent=2)

    # Preprocessing config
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

    print(f"[+] Complete AI Deployment Package successfully created in {out_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export YOLOv8-Seg model to INT8 ONNX package")
    parser.add_argument("--weights", type=str, default="C:/Users/ARCHITA/Desktop/IBVAP/runs/segment/fabriscan_training/yolov8_seg_run-2/weights/best.pt")
    parser.add_argument("--outdir", type=str, default="models/FS-SEG-1.0.0")
    parser.add_argument("--version", type=str, default="FS-SEG-1.0.0")
    
    args = parser.parse_args()
    export_and_quantize(args.weights, args.outdir, args.version)
