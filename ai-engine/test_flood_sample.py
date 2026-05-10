import os
from ultralytics import YOLO
import cv2
import numpy as np

# Patch torch safe load if needed
try:
    import torch
    _orig = getattr(torch, 'load', None)
    if _orig is not None:
        def _pl(*args, **kwargs):
            kwargs.setdefault('weights_only', False)
            return _orig(*args, **kwargs)
        torch.load = _pl
    try:
        import ultralytics.nn.tasks as _ut
        if hasattr(torch, 'serialization') and hasattr(torch.serialization, 'add_safe_globals'):
            try:
                torch.serialization.add_safe_globals([_ut.DetectionModel])
            except Exception:
                pass
    except Exception:
        pass
except Exception:
    pass

MODEL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'best2.pt'))
SAMPLE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'datasets', 'floodnet_yolo', 'images', 'val', '131.png'))
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), 'flood_test_out.jpg'))

print('Model:', MODEL)
print('Sample:', SAMPLE)

if not os.path.exists(MODEL):
    print('Model not found')
    exit(1)
if not os.path.exists(SAMPLE):
    print('Sample image not found')
    exit(1)

model = YOLO(MODEL)
img = cv2.imread(SAMPLE)
res = model.predict(source=img, conf=0.25, verbose=False)
print('Num results:', len(res))
if len(res)>0:
    r = res[0]
    print('Boxes:', len(r.boxes))
    for b in r.boxes:
        conf = float(b.conf[0])
        xyxy = [float(x) for x in b.xyxy[0]]
        print(' box conf=', conf, 'xyxy=', xyxy)
    # draw
    for b in r.boxes:
        x1,y1,x2,y2 = map(int, b.xyxy[0])
        cv2.rectangle(img, (x1,y1),(x2,y2),(0,255,0),2)
    cv2.imwrite(OUT, img)
    print('Wrote', OUT)
else:
    print('No boxes')
