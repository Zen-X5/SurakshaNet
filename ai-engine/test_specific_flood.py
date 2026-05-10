import os
from ultralytics import YOLO
import cv2

# patch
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
SAMPLE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'datasets', 'floodnet_yolo', 'images', 'val', 'Australia_010_10_14.png'))
print('Model:', MODEL)
print('Sample:', SAMPLE)

model = YOLO(MODEL)
img = cv2.imread(SAMPLE)
res = model.predict(source=img, conf=0.1, verbose=False)
print('Num results:', len(res))
if len(res)>0:
    r = res[0]
    print('Boxes:', len(r.boxes))
    for b in r.boxes:
        conf = float(b.conf[0])
        xyxy = [float(x) for x in b.xyxy[0]]
        print(' box conf=', conf, 'xyxy=', xyxy)
else:
    print('No boxes')
