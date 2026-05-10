Dataset `flood_final` — usage

Preparation
1. Export the `flood_final` dataset from Roboflow as a ZIP (YOLOv5/YOLOv8 format) or download locally.
2. Place the ZIP or extracted folder somewhere accessible.
3. Run the conversion script to normalize layout:

```bash
python scripts/convert_roboflow_to_yolo.py --src path/to/flood_final.zip --out datasets/flood_final
```

This creates:
- `datasets/flood_final/images/train` and `images/valid`
- `datasets/flood_final/labels/train` and `labels/valid`
- `datasets/flood_final/data.yaml`

Training
Install dependencies (recommended in a venv):

```bash
python -m pip install -U pip
pip install ultralytics
```

Run training (example using GPU 0):

```bash
python ai-engine/train_flood.py --data datasets/flood_final/data.yaml --weights yolov8n.pt --epochs 50 --imgsz 640 --batch 16 --device 0
```

If you don't have a GPU, set `--device cpu` (training will be much slower).

Notes
- Start with `yolov8n.pt` for quick experiments; move to `yolov8l.pt` or `yolov8x.pt` if you have a strong GPU and large dataset.
- After training, the weights are saved under `runs/detect/<name>/weights/best.pt` by default. Rename or copy it into the repo root as `best_flood.pt` if you want the Flask service to load it.
