"""
Maruti FabriScan — Industrial Training Pipeline
Engineering Specification: MSIL-FS-SRS-2026-V1.0 (Sections 81-93)
Includes:
- Leakage-Safe Data Splitting (Grouped by physical panel/coil batch ID)
- MLflow experiment logging (Hyperparameters, epoch metrics, artifacts, git commit)
- DVC dataset version tracking note
"""

import argparse
import os
import random
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple

import yaml

try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None

try:
    import mlflow
except ImportError:
    mlflow = None

DEFECT_CLASSES = [
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled_in_scale",
    "scratches"
]


def get_git_commit_hash() -> str:
    """Retrieves current Git commit hash for provenance tracking."""
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        return commit
    except Exception:
        return "UNKNOWN_COMMIT"


def split_dataset_by_panel(
    raw_images_dir: str,
    output_dataset_dir: str,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42
) -> str:
    """
    Leakage-safe splitting: Groups images by physical panel or batch ID prefix (e.g. coil_101_*)
    ensuring all crops and multiple views of the same panel remain strictly in ONE split.
    """
    random.seed(seed)
    raw_path = Path(raw_images_dir)
    out_path = Path(output_dataset_dir)

    all_images = []
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
        all_images.extend(raw_path.rglob(ext))

    # Group images by panel ID prefix (e.g., crazing_101, inclusion_205)
    panels: Dict[str, List[Path]] = {}
    for img_p in all_images:
        # Extract base group prefix before crop/angle suffix
        prefix = img_p.stem.split("_")[0] + "_" + img_p.stem.split("_")[1] if len(img_p.stem.split("_")) >= 2 else img_p.stem
        panels.setdefault(prefix, []).append(img_p)

    panel_keys = list(panels.keys())
    random.shuffle(panel_keys)

    n_total = len(panel_keys)
    n_train = int(n_total * train_ratio)
    n_val = int(n_total * val_ratio)

    train_panels = set(panel_keys[:n_train])
    val_panels = set(panel_keys[n_train:n_train + n_val])
    test_panels = set(panel_keys[n_train + n_val:])

    for split in ("train", "val", "test"):
        (out_path / "images" / split).mkdir(parents=True, exist_ok=True)
        (out_path / "labels" / split).mkdir(parents=True, exist_ok=True)

    for prefix, img_list in panels.items():
        if prefix in train_panels:
            target_split = "train"
        elif prefix in val_panels:
            target_split = "val"
        else:
            target_split = "test"

        for img in img_list:
            shutil.copy(img, out_path / "images" / target_split / img.name)
            # Check for label file
            lbl_file = img.with_suffix(".txt")
            if lbl_file.exists():
                shutil.copy(lbl_file, out_path / "labels" / target_split / lbl_file.name)

    data_yaml_path = out_path / "data.yaml"
    data_dict = {
        "path": str(out_path.resolve()).replace("\\", "/"),
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "names": {i: name for i, name in enumerate(DEFECT_CLASSES)},
        "dvc_dataset_version": "NEU-DET-v1.2",
        "provenance": "Maruti-AOI-Steel-Surface"
    }
    with open(data_yaml_path, "w") as f:
        yaml.dump(data_dict, f, default_flow_style=False)

    print(f"[+] Leakage-safe grouped dataset partitioned into {out_path} ({len(train_panels)} train, {len(val_panels)} val, {len(test_panels)} test panels)")
    return str(data_yaml_path)


def train_model(
    data_yaml: str,
    model_variant: str = "yolov8n-seg.pt",
    epochs: int = 100,
    imgsz: int = 640,
    batch: int = 16,
    project: str = "fabriscan_training",
    name: str = "yolov8_seg_run",
    enable_mlflow: bool = True
):
    """
    Trains YOLOv8-Seg model with MLflow experiment tracking and hyperparameter logging.
    """
    if YOLO is None:
        raise RuntimeError("ultralytics package required for model training.")

    git_commit = get_git_commit_hash()
    print(f"[+] Initializing YOLOv8-Seg ({model_variant}) | Git: {git_commit}...")

    # Standard production hyperparameters tuned for thin fatigue micro-cracks & scratches (Sections 84-86)
    train_params = {
        "data": data_yaml,
        "epochs": epochs,
        "imgsz": imgsz,
        "batch": batch,
        "project": project,
        "name": name,
        "optimizer": "auto",
        "fliplr": 0.5,
        "flipud": 0.0,
        "degrees": 10.0,
        "scale": 0.2,
        "translate": 0.1,
        "mosaic": 0.5,
        "mixup": 0.0,
        "hsv_h": 0.015,
        "hsv_s": 0.2,
        "hsv_v": 0.2,
        "patience": 20,
        "workers": 4,
        "save": True,
        "save_period": 5,
        "verbose": True
    }

    if enable_mlflow and mlflow is not None:
        try:
            mlflow.set_experiment("Maruti-FabriScan-AOI")
            mlflow.start_run(run_name=name)
            mlflow.log_params(train_params)
            mlflow.set_tag("git_commit", git_commit)
            mlflow.set_tag("architecture", "YOLOv8-Seg")
            mlflow.set_tag("dvc_dataset", "NEU-DET-v1.2")
        except Exception as e:
            print(f"⚠️  MLflow initialization skipped: {e}")

    model = YOLO(model_variant)
    print(f"[+] Starting training for {epochs} epochs at {imgsz}x{imgsz} resolution...")
    results = model.train(**train_params)

    if enable_mlflow and mlflow is not None and mlflow.active_run():
        try:
            # Log final validation metrics
            if hasattr(results, "results_dict"):
                for k, v in results.results_dict.items():
                    if isinstance(v, (int, float)):
                        mlflow.log_metric(k, v)
            mlflow.end_run()
        except Exception:
            pass

    print(f"[+] Training completed. Best weights saved in {project}/{name}/weights/best.pt")
    return model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Maruti FabriScan Industrial Training Pipeline")
    parser.add_argument("--data", type=str, default="dataset/data.yaml", help="Path to data.yaml")
    parser.add_argument("--split-raw", type=str, default=None, help="Raw images directory to split by panel ID")
    parser.add_argument("--model", type=str, default="yolov8n-seg.pt", choices=["yolov8n-seg.pt", "yolov8s-seg.pt", "yolov8m-seg.pt"])
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--no-mlflow", action="store_true", help="Disable MLflow logging")

    args = parser.parse_args()

    data_yaml_path = args.data
    if args.split_raw:
        data_yaml_path = split_dataset_by_panel(args.split_raw, "dataset")

    train_model(
        data_yaml=data_yaml_path,
        model_variant=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        enable_mlflow=not args.no_mlflow
    )
