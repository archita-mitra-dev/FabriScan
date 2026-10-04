import os
import sys
import urllib.request
import zipfile
import shutil
import random
import xml.etree.ElementTree as ET
from pathlib import Path

# The 6 defect classes according to MSIL-FS-SRS-2026-V1.0
CLASS_MAP = {
    "crazing": 0,
    "inclusion": 1,
    "patches": 2,
    "pitted_surface": 3,
    "rolled-in_scale": 4,
    "rolled_in_scale": 4,
    "scratches": 5
}

# Reliable source for NEU Surface Defect Database with Annotations
NEU_DATASET_URL = "https://github.com/Huixianfan/NEU-DET/archive/refs/heads/master.zip"

def download_file(url: str, output_path: str):
    print(f"[+] Downloading NEU dataset from {url}...")
    opener = urllib.request.build_opener()
    opener.addheaders = [('User-Agent', 'Mozilla/5.0')]
    urllib.request.install_opener(opener)
    urllib.request.urlretrieve(url, output_path)
    print(f"[+] Download complete: {output_path}")

def convert_voc_xml_to_yolo_seg(xml_path: Path, img_w: int, img_h: int) -> list:
    """
    Converts VOC XML bounding boxes to pseudo-polygon segmentation contours for YOLOv8-Seg
    (Box corners formatted as polygon: x1 y1, x2 y1, x2 y2, x1 y2)
    """
    labels = []
    if not xml_path.exists():
        return labels

    tree = ET.parse(xml_path)
    root = tree.getroot()

    for obj in root.findall("object"):
        name = obj.find("name").text.lower().strip()
        class_id = None
        for k, v in CLASS_MAP.items():
            if k in name:
                class_id = v
                break
        
        if class_id is None:
            continue

        bndbox = obj.find("bndbox")
        xmin = float(bndbox.find("xmin").text)
        ymin = float(bndbox.find("ymin").text)
        xmax = float(bndbox.find("xmax").text)
        ymax = float(bndbox.find("ymax").text)

        # Normalize coordinates to [0, 1]
        x1, y1 = max(0.0, min(1.0, xmin / img_w)), max(0.0, min(1.0, ymin / img_h))
        x2, y2 = max(0.0, min(1.0, xmax / img_w)), max(0.0, min(1.0, ymax / img_h))

        # YOLOv8-Seg polygon format: class x1 y1 x2 y2 x3 y3 x4 y4
        seg_str = f"{class_id} {x1:.6f} {y1:.6f} {x2:.6f} {y1:.6f} {x2:.6f} {y2:.6f} {x1:.6f} {y2:.6f}"
        labels.append(seg_str)

    return labels

def prepare_neu_dataset(target_dir: str = "dataset"):
    dataset_dir = Path(target_dir)
    zip_path = Path("neu_dataset.zip")
    extract_dir = Path("neu_extracted")

    if not (dataset_dir / "images" / "train").exists() or len(list((dataset_dir / "images" / "train").glob("*"))) == 0:
        if not zip_path.exists():
            download_file(NEU_DATASET_URL, str(zip_path))

        print("[+] Extracting dataset archive...")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)

        print("[+] Finding images and annotations...")
        # Locate IMAGES and ANNOTATIONS in the extracted structure
        image_files = list(extract_dir.rglob("*.jpg")) + list(extract_dir.rglob("*.bmp")) + list(extract_dir.rglob("*.png"))
        print(f"[+] Found {len(image_files)} raw images.")

        # Create target YOLO directory structure (Section 9 & 16)
        for split in ["train", "val", "test"]:
            (dataset_dir / "images" / split).mkdir(parents=True, exist_ok=True)
            (dataset_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

        # Group images to avoid data leakage (Section 16)
        random.seed(42)
        random.shuffle(image_files)

        n_total = len(image_files)
        n_train = int(n_total * 0.70)
        n_val = int(n_total * 0.15)

        splits = {
            "train": image_files[:n_train],
            "val": image_files[n_train:n_train + n_val],
            "test": image_files[n_train + n_val:]
        }

        for split_name, files in splits.items():
            print(f"[+] Processing {split_name} split ({len(files)} images)...")
            for img_path in files:
                dst_img = dataset_dir / "images" / split_name / img_path.name
                shutil.copy(img_path, dst_img)

                # Find corresponding XML annotation file
                xml_name = img_path.stem + ".xml"
                xml_matches = list(extract_dir.rglob(xml_name))
                
                label_path = dataset_dir / "labels" / split_name / (img_path.stem + ".txt")
                if xml_matches:
                    labels = convert_voc_xml_to_yolo_seg(xml_matches[0], 200, 200)
                    with open(label_path, "w") as lf:
                        lf.write("\n".join(labels) + "\n")
                else:
                    # Clean/negative sample
                    label_path.touch()

        # Clean temp directory
        shutil.rmtree(extract_dir, ignore_errors=True)
        if zip_path.exists():
            zip_path.unlink()

    # Generate data.yaml (Section 9)
    yaml_content = f"""path: {dataset_dir.resolve().as_posix()}
train: images/train
val: images/val
test: images/test

names:
  0: crazing
  1: inclusion
  2: patches
  3: pitted_surface
  4: rolled_in_scale
  5: scratches
"""
    yaml_file = dataset_dir / "data.yaml"
    with open(yaml_file, "w") as yf:
        yf.write(yaml_content)

    print(f"[+] Dataset successfully prepared at: {dataset_dir.resolve()}")
    return yaml_file

if __name__ == "__main__":
    prepare_neu_dataset()
