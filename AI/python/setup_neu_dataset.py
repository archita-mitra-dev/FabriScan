import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

CLASS_MAP = {
    "crazing": 0,
    "inclusion": 1,
    "patches": 2,
    "pitted_surface": 3,
    "pitted-surface": 3,
    "pittedsurface": 3,
    "rolled-in_scale": 4,
    "rolled_in_scale": 4,
    "rolledin_scale": 4,
    "rolledinscale": 4,
    "scratches": 5
}

def parse_xml_to_yolo_seg(xml_file: Path, img_w: int, img_h: int) -> list:
    labels = []
    if not xml_file.exists():
        return labels

    tree = ET.parse(xml_file)
    root = tree.getroot()

    for obj in root.findall("object"):
        name_node = obj.find("name")
        if name_node is None or not name_node.text:
            continue
        name = name_node.text.lower().strip()
        
        class_id = None
        for k, v in CLASS_MAP.items():
            if k in name:
                class_id = v
                break
        
        if class_id is None:
            continue

        bndbox = obj.find("bndbox")
        if bndbox is None:
            continue

        xmin = float(bndbox.find("xmin").text)
        ymin = float(bndbox.find("ymin").text)
        xmax = float(bndbox.find("xmax").text)
        ymax = float(bndbox.find("ymax").text)

        # Normalize to [0, 1]
        x1 = max(0.0, min(1.0, xmin / img_w))
        y1 = max(0.0, min(1.0, ymin / img_h))
        x2 = max(0.0, min(1.0, xmax / img_w))
        y2 = max(0.0, min(1.0, ymax / img_h))

        # Format polygon contour (4 vertices) for YOLOv8-seg
        seg_line = f"{class_id} {x1:.6f} {y1:.6f} {x2:.6f} {y1:.6f} {x2:.6f} {y2:.6f} {x1:.6f} {y2:.6f}"
        labels.append(seg_line)

    return labels

def setup_yolo_dataset(
    neu_root: str = "models/NEU-DET",
    out_dir: str = "dataset"
):
    neu_path = Path(neu_root).resolve()
    target_path = Path(out_dir).resolve()
    target_path.mkdir(parents=True, exist_ok=True)

    splits = {
        "train": neu_path / "train",
        "val": neu_path / "validation"
    }

    for split_name, split_dir in splits.items():
        img_src_dir = split_dir / "images"
        ann_src_dir = split_dir / "annotations"

        img_dst_dir = target_path / "images" / split_name
        lbl_dst_dir = target_path / "labels" / split_name

        img_dst_dir.mkdir(parents=True, exist_ok=True)
        lbl_dst_dir.mkdir(parents=True, exist_ok=True)

        # Recursively search for all image files inside class subfolders
        images = list(img_src_dir.rglob("*.jpg")) + list(img_src_dir.rglob("*.bmp")) + list(img_src_dir.rglob("*.png"))
        print(f"[+] Processing {split_name} split: found {len(images)} images across all defect subfolders...")

        for img_file in images:
            # Copy image to flat destination folder
            dst_img = img_dst_dir / img_file.name
            shutil.copy(img_file, dst_img)

            # Get image dimensions
            with Image.open(img_file) as im:
                w, h = im.size

            # Find matching XML annotation (by stem name)
            xml_file = ann_src_dir / (img_file.stem + ".xml")
            if not xml_file.exists():
                # search in subfolders of annotations if any
                matches = list(ann_src_dir.rglob(img_file.stem + ".xml"))
                if matches:
                    xml_file = matches[0]

            label_file = lbl_dst_dir / (img_file.stem + ".txt")

            if xml_file.exists():
                labels = parse_xml_to_yolo_seg(xml_file, w, h)
                with open(label_file, "w") as lf:
                    lf.write("\n".join(labels) + "\n")
            else:
                label_file.touch()

    # Create test split (mirror val for evaluation)
    test_img_dir = target_path / "images" / "test"
    test_lbl_dir = target_path / "labels" / "test"
    test_img_dir.mkdir(parents=True, exist_ok=True)
    test_lbl_dir.mkdir(parents=True, exist_ok=True)
    for f in (target_path / "images" / "val").glob("*.*"):
        shutil.copy(f, test_img_dir / f.name)
    for f in (target_path / "labels" / "val").glob("*.txt"):
        shutil.copy(f, test_lbl_dir / f.name)

    # Generate data.yaml
    yaml_content = f"""path: {target_path.as_posix()}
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
    yaml_path = target_path / "data.yaml"
    with open(yaml_path, "w") as yf:
        yf.write(yaml_content)

    print(f"[+] Dataset successfully structured at: {target_path.as_posix()}")
    print(f"[+] data.yaml created: {yaml_path.as_posix()}")
    return str(yaml_path)

if __name__ == "__main__":
    setup_yolo_dataset()
