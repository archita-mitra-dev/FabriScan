import argparse
import os
import yaml
from pathlib import Path

# Spec: Python 3.10+, PyTorch, Ultralytics YOLOv8-Seg, Albumentations, ONNX
from ultralytics import YOLO

DEFECT_CLASSES = [
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled_in_scale",
    "scratches"
]

def create_data_yaml(dataset_dir: str, output_yaml: str = "data.yaml"):
    """
    Creates standard YOLOv8-seg dataset configuration file (Section 9)
    """
    dataset_path = Path(dataset_dir).resolve()
    data_dict = {
        "path": str(dataset_path),
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "names": {i: name for i, name in enumerate(DEFECT_CLASSES)}
    }
    with open(output_yaml, "w") as f:
        yaml.dump(data_dict, f, default_flow_style=False)
    print(f"[+] Created dataset configuration: {output_yaml}")
    return output_yaml

def train_model(
    data_yaml: str,
    model_variant: str = "yolov8n-seg.pt",
    epochs: int = 100,
    imgsz: int = 640,
    batch: int = 16,
    project: str = "fabriscan_training",
    name: str = "yolov8_seg_run"
):
    """
    Trains YOLOv8-Seg model on defect segmentation dataset (Section 83)
    Special hyperparameters tuned for thin defects like crazing & scratches (Section 85, 86)
    """
    print(f"[+] Initializing YOLOv8-Seg ({model_variant})...")
    model = YOLO(model_variant)

    print(f"[+] Starting training for {epochs} epochs at {imgsz}x{imgsz} resolution...")
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=project,
        name=name,
        optimizer="auto",
        # Augmentation hyperparameters preserving fine cracks & scratches (Section 84-86)
        fliplr=0.5,
        flipud=0.0,
        degrees=10.0,
        scale=0.2,
        translate=0.1,
        mosaic=0.5,
        mixup=0.0,
        hsv_h=0.015,
        hsv_s=0.2,
        hsv_v=0.2,
        # Early stopping & workers
        patience=20,
        workers=4,
        save=True,
        save_period=5,
        verbose=True
    )
    print("[+] Training completed.")
    return model

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Maruti FabriScan YOLOv8-Seg Training Pipeline")
    parser.add_argument("--data", type=str, default="dataset/data.yaml", help="Path to data.yaml")
    parser.add_argument("--model", type=str, default="yolov8n-seg.pt", choices=["yolov8n-seg.pt", "yolov8s-seg.pt", "yolov8m-seg.pt"])
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    
    args = parser.parse_args()
    if not os.path.exists(args.data) and os.path.exists("dataset"):
        create_data_yaml("dataset", args.data)

    train_model(args.data, args.model, args.epochs, args.imgsz, args.batch)
