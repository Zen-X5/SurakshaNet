import os
import cv2
import numpy as np
from ultralytics import YOLO

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MODEL = os.path.join(ROOT, 'best2.pt')
IMG = os.path.join(ROOT, '..', 'datasets', 'floodnet_yolo', 'images', 'val', '10166.png')

print('Model:', MODEL)
print('Image:', IMG)

if not os.path.exists(MODEL):
    print('Model not found:', MODEL)
    raise SystemExit(1)
if not os.path.exists(IMG):
    print('Image not found:', IMG)
    raise SystemExit(1)

# Run prediction
model = YOLO(MODEL)
results = model.predict(source=IMG, conf=0.2, verbose=False)
if len(results) == 0:
    print('No results')
else:
    r = results[0]
    print('Boxes:', len(r.boxes))
    for i, box in enumerate(r.boxes):
        conf = float(box.conf[0])
        xyxy = [float(x) for x in box.xyxy[0]]
        xywh = [float(x) for x in box.xywh[0]]
        cls = int(box.cls[0]) if hasattr(box, 'cls') else None
        print(f"[{i}] class={cls} conf={conf:.4f} xyxy={xyxy} xywh={xywh}")

print('Done')
