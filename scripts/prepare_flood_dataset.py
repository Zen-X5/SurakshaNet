"""
Prepare flood detection dataset from gf_floodnet_3 paired images/masks.
Converts TIF masks to YOLO bounding box format, splits into train/val.

Uses tifffile for complex multi-channel TIFFs.

Run from E:\SurakshaNet:
  python scripts\prepare_flood_dataset.py
"""

import os
import shutil
import random
import cv2
import numpy as np
from pathlib import Path
import yaml
import tifffile

# Paths
IMG_DIR = Path('E:/floodnet_small/gf_floodnet_3/images')
ANN_DIR = Path('E:/floodnet_small/gf_floodnet_3/annotations')
FLOODNET1_DIR = Path('E:/floodnet_small/floodnet1')
FLOODNET2_DIR = Path('E:/floodnet_small/floodnet2')

OUTPUT_DIR = Path('E:/SurakshaNet/datasets/floodnet_yolo')
IMG_ALL_DIR = OUTPUT_DIR / 'images' / 'all'
LBL_ALL_DIR = OUTPUT_DIR / 'labels' / 'all'

# Create directories
for d in [IMG_ALL_DIR, LBL_ALL_DIR]:
    d.mkdir(parents=True, exist_ok=True)

print("[1/4] Clearing old data...")
for f in IMG_ALL_DIR.glob('*'):
    f.unlink()
for f in LBL_ALL_DIR.glob('*'):
    f.unlink()

print("[2/4] Converting gf_floodnet_3 masks to YOLO format...")
mask_count = 0
for img_tif in sorted(IMG_DIR.glob('*.tif')):
    name = img_tif.stem
    mask_tif = ANN_DIR / (name + '.tif')
    
    if not mask_tif.exists():
        continue
    
    try:
        # Read image with tifffile (handles complex multi-channel TIFFs)
        img_array = tifffile.imread(str(img_tif))
        
        # Convert uint16 to uint8 if needed
        if img_array.dtype != np.uint8:
            img_array = (img_array / img_array.max() * 255).astype(np.uint8)
        
        # Handle multi-channel images
        if len(img_array.shape) == 3:
            if img_array.shape[2] >= 5:
                img_array = img_array[:, :, :3]  # Take first 3 channels -> BGR
            elif img_array.shape[2] == 4:  # RGBA
                img_array = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
            elif img_array.shape[2] == 3:  # Already 3 channels
                pass
        elif len(img_array.shape) == 2:  # Grayscale
            img_array = cv2.cvtColor(img_array, cv2.COLOR_GRAY2BGR)
        
        # Read mask with tifffile
        mask = tifffile.imread(str(mask_tif))
        
        # Convert to grayscale if needed
        if len(mask.shape) > 2:
            mask = mask[:, :, 0]  # Take first channel
        
        # Convert to uint8 binary
        if mask.dtype != np.uint8:
            mask = (mask > 0).astype(np.uint8) * 255
        
    except Exception as e:
        print(f"  Skipping {name}: {str(e)[:60]}")
        continue
    
    # Find contours (flood regions)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Extract bounding boxes
    h, w = mask.shape
    bboxes = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        # Skip tiny boxes
        if bw < 5 or bh < 5:
            continue
        # Normalize to [0, 1]
        cx = (x + bw / 2) / w
        cy = (y + bh / 2) / h
        nw = bw / w
        nh = bh / h
        bboxes.append((0, cx, cy, nw, nh))  # class 0 = flood
    
    # Save image (convert to JPG for compatibility)
    jpg_name = name + '.jpg'
    jpg_path = IMG_ALL_DIR / jpg_name
    cv2.imwrite(str(jpg_path), img_array, [cv2.IMWRITE_JPEG_QUALITY, 90])
    
    # Save labels
    lbl_path = LBL_ALL_DIR / (name + '.txt')
    with open(lbl_path, 'w') as f:
        for cls, cx, cy, nw, nh in bboxes:
            f.write(f'{cls} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}\n')
    
    mask_count += 1
    if mask_count % 2000 == 0:
        print(f"  Processed {mask_count} pairs...")

print(f"  Done: {mask_count} paired images + labels")

print("[3/4] Copying floodnet1 and floodnet2 images...")
other_count = 0
for src_dir in [FLOODNET1_DIR, FLOODNET2_DIR]:
    for img_file in src_dir.rglob('*'):
        if img_file.suffix.lower() in ['.jpg', '.jpeg', '.png']:
            dst = IMG_ALL_DIR / img_file.name
            if not dst.exists():
                shutil.copy(img_file, dst)
                # Create empty label (no flood detected)
                lbl_path = LBL_ALL_DIR / (img_file.stem + '.txt')
                lbl_path.write_text('')
                other_count += 1

print(f"  Added {other_count} negative images")

print("[4/4] Creating train/val split (70/30)...")
all_imgs = list(IMG_ALL_DIR.glob('*'))
random.seed(42)
random.shuffle(all_imgs)

split = int(len(all_imgs) * 0.7)
train_imgs = all_imgs[:split]
val_imgs = all_imgs[split:]

# Create train/val structure
for subset, imgs in [('train', train_imgs), ('val', val_imgs)]:
    img_dir = OUTPUT_DIR / 'images' / subset
    lbl_dir = OUTPUT_DIR / 'labels' / subset
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)
    
    for img_file in imgs:
        name = img_file.stem
        # Copy image
        shutil.copy(img_file, img_dir / img_file.name)
        # Copy label
        lbl_src = LBL_ALL_DIR / (name + '.txt')
        if lbl_src.exists():
            shutil.copy(lbl_src, lbl_dir / lbl_src.name)

print(f"  Train: {len(train_imgs)}, Val: {len(val_imgs)}")

# Create data.yaml
data_yaml = {
    'path': str(OUTPUT_DIR),
    'train': 'images/train',
    'val': 'images/val',
    'nc': 1,
    'names': ['flood']
}

yaml_path = OUTPUT_DIR / 'data.yaml'
with open(yaml_path, 'w') as f:
    yaml.dump(data_yaml, f, default_flow_style=False)

print(f"\nDataset ready at {OUTPUT_DIR}")
print(f"  Total images: {len(all_imgs)}")
print(f"  Config: {yaml_path}")
print(f"\nNext: Upload to Google Drive and train on Colab!")
