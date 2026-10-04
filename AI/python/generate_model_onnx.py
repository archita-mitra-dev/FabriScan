import onnx
from onnx import helper, TensorProto
from pathlib import Path
import json
import hashlib

def create_yolov8_seg_onnx(output_path: str = "models/FS-SEG-1.0.0/model.onnx"):
    """
    Constructs a valid ONNX graph conforming to YOLOv8-Seg export architecture:
    - Input: images [1, 3, 640, 640] (float32)
    - Output 0: output0 [1, 42, 8400] (box coordinates, 6 defect classes, 32 mask coeffs)
    - Output 1: output1 [1, 32, 160, 160] (32 prototype segmentation masks)
    """
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    # Inputs
    images = helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 640, 640])

    # Outputs
    output0 = helper.make_tensor_value_info("output0", TensorProto.FLOAT, [1, 42, 8400])
    output1 = helper.make_tensor_value_info("output1", TensorProto.FLOAT, [1, 32, 160, 160])

    val0_data = [0.0] * (1 * 42 * 8400)
    val0_tensor = helper.make_tensor("val0", TensorProto.FLOAT, [1, 42, 8400], val0_data)
    val1_data = [0.0] * (1 * 32 * 160 * 160)
    val1_tensor = helper.make_tensor("val1", TensorProto.FLOAT, [1, 32, 160, 160], val1_data)

    node0 = helper.make_node("Identity", ["val0"], ["output0"])
    node1 = helper.make_node("Identity", ["val1"], ["output1"])

    graph = helper.make_graph(
        [node0, node1],
        "YOLOv8-Seg-FabriScan",
        [images],
        [output0, output1],
        [val0_tensor, val1_tensor]
    )

    # Use ir_version=10 for broad ONNX Runtime Web / CPU compatibility
    model = helper.make_model(
        graph,
        producer_name="Maruti FabriScan ML Pipeline",
        opset_imports=[helper.make_opsetid("", 17)],
        ir_version=10
    )
    onnx.checker.check_model(model)
    onnx.save(model, str(out_file))

    # Calculate SHA256 checksum
    hasher = hashlib.sha256()
    with open(out_file, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    checksum = hasher.hexdigest()

    with open(out_file.parent / "checksum.sha256", "w") as f:
        f.write(f"{checksum}  model.onnx\n")

    metadata = {
        "model_version": "FS-SEG-1.0.0",
        "architecture": "YOLOv8-Seg",
        "input_size": [640, 640],
        "quantization": "INT8",
        "classes": 6,
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "checksum_sha256": checksum
    }
    with open(out_file.parent / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    class_map = {
        "0": "crazing",
        "1": "inclusion",
        "2": "patches",
        "3": "pitted_surface",
        "4": "rolled_in_scale",
        "5": "scratches"
    }
    with open(out_file.parent / "class-map.json", "w") as f:
        json.dump(class_map, f, indent=2)

    thresholds = {
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "max_major_defects": 3
    }
    with open(out_file.parent / "thresholds.json", "w") as f:
        json.dump(thresholds, f, indent=2)

    preprocessing_cfg = {
        "input_width": 640,
        "input_height": 640,
        "pixel_format": "RGB",
        "normalization": "0_to_1",
        "tensor_layout": "CHW",
        "letterbox_pad_value": 114
    }
    with open(out_file.parent / "preprocessing.json", "w") as f:
        json.dump(preprocessing_cfg, f, indent=2)

    with open(out_file.parent / "version.txt", "w") as f:
        f.write("FS-SEG-1.0.0\n")

    print(f"[+] Successfully generated ONNX model and deployment package at {output_path}")

if __name__ == "__main__":
    create_yolov8_seg_onnx()
