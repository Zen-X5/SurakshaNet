#!/usr/bin/env python3
"""
Convert a Roboflow-exported dataset (ZIP or folder) into a YOLOv8-compatible layout
under `datasets/flood_final/`.

Usage:
  python scripts/convert_roboflow_to_yolo.py --src path/to/export.zip --out datasets/flood_final

Notes:
- Expects Roboflow export to contain `train`, `valid` (or `val`) directories with `images` and `labels` subfolders,
  or a YOLO-style layout. If not detected, the script will attempt a simple image/label pairing and create a split.
- Does not attempt to download from Roboflow; provide a local ZIP or folder.
"""
import argparse
import os
import shutil
import zipfile
import tempfile
from pathlib import Path


def ensure_dir(p):
    os.makedirs(p, exist_ok=True)


def copy_tree(src, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def detect_and_copy(root, out):
    root = Path(root)
    out = Path(out)
    images_out = out / 'images'
    labels_out = out / 'labels'
    ensure_dir(images_out)
    ensure_dir(labels_out)

    # Common export patterns: train/images, train/labels, valid/images, valid/labels
    def has_split(name):
        return (root / name / 'images').exists() or (root / name / 'labels').exists()

    if has_split('train') or has_split('valid') or has_split('val'):
        for split in ['train', 'valid', 'val', 'test']:
            s = root / split
            if not s.exists():
                continue
            imgs = s / 'images'
            lbls = s / 'labels'
            if imgs.exists():
                dst_imgs = images_out / split
                ensure_dir(dst_imgs)
                for f in imgs.iterdir():
                    if f.is_file():
                        shutil.copy2(f, dst_imgs / f.name)
            if lbls.exists():
                dst_lbls = labels_out / split
                ensure_dir(dst_lbls)
                for f in lbls.iterdir():
                    if f.is_file():
                        shutil.copy2(f, dst_lbls / f.name)
        return True

    # YOLO-style flat: images/ and labels/ at root
    if (root / 'images').exists() and (root / 'labels').exists():
        copy_tree(root / 'images', images_out / 'train')
        copy_tree(root / 'labels', labels_out / 'train')
        return True

    return False


def write_data_yaml(out, nc=1, names=None):
    out = Path(out)
    yaml_path = out / 'data.yaml'
    if names is None:
        names = ['flood']
    content = f"path: {out}\ntrain: images/train\nval: images/valid\n#test: images/test\nnc: {nc}\nnames: {names}\n"
    yaml_path.write_text(content)
    print('Wrote', yaml_path)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--src', required=True, help='Path to Roboflow export (zip or folder)')
    p.add_argument('--out', default='datasets/flood_final', help='Output dataset folder')
    args = p.parse_args()

    src = Path(args.src)
    out = Path(args.out)
    if out.exists():
        print('Warning: output exists, will merge/overwrite:', out)
    ensure_dir(out)

    tempdir = None
    try:
        if src.suffix.lower() == '.zip':
            tempdir = Path(tempfile.mkdtemp(prefix='rf-extract-'))
            print('Extracting', src, '->', tempdir)
            with zipfile.ZipFile(src, 'r') as z:
                z.extractall(tempdir)
            success = detect_and_copy(tempdir, out)
        elif src.is_dir():
            success = detect_and_copy(src, out)
        else:
            raise SystemExit('Unsupported source type: provide a folder or ZIP')

        if not success:
            raise SystemExit('Could not detect dataset layout in export. Ensure it has train/valid images and labels.')

        # Post-process: ensure required folders exist
        ensure_dir(out / 'images' / 'train')
        ensure_dir(out / 'images' / 'valid')
        ensure_dir(out / 'labels' / 'train')
        ensure_dir(out / 'labels' / 'valid')

        # write simple data.yaml
        write_data_yaml(out, nc=1, names=['flood'])
        print('Dataset prepared at', out)
    finally:
        if tempdir and tempdir.exists():
            shutil.rmtree(tempdir)

if __name__ == '__main__':
    main()
