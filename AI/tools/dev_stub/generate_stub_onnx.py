"""
WARNING: DEVELOPMENT / CI TESTING STUB ONLY.
DO NOT USE IN PRODUCTION OR PRODUCTION BENCHMARKING.
This script generates a dummy placeholder ONNX graph strictly in models/_stub/
and MUST NEVER overwrite models/FS-SEG-1.0.0.
"""
import onnx
from onnx import helper, TensorProto
from pathlib import Path
import json
import hashlib

def create_stub_onnx(output_path: str = "models/_stub/model.onnx"):
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    images = helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, 640, 640])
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
        "YOLOv8-Seg-FabriScan-Stub",
        [images],
        [output0, output1],
        [val0_tensor, val1_tensor]
    )

    model = helper.make_model(
        graph,
        producer_name="Maruti FabriScan Dev Stub",
        opset_imports=[helper.make_opsetid("", 17)],
        ir_version=10
    )
    onnx.checker.check_model(model)
    onnx.save(model, str(out_file))

    hasher = hashlib.sha256()
    with open(out_file, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    checksum = hasher.hexdigest()

    with open(out_file.parent / "checksum.sha256", "w") as f:
        f.write(f"{checksum}  model.onnx\n")

    metadata = {
        "model_version": "FS-SEG-STUB-0.0.1",
        "architecture": "YOLOv8-Seg-STUB",
        "input_size": [640, 640],
        "quantization": "STUB",
        "classes": 6,
        "confidence_threshold": 0.40,
        "iou_threshold": 0.45,
        "mask_threshold": 0.50,
        "checksum_sha256": checksum
    }
    with open(out_file.parent / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    print(f"⚠️  [DEV STUB] Created placeholder model stub at {out_file} (models/FS-SEG-1.0.0 untouched)")

if __name__ == "__main__":
    create_stub_onnx()
