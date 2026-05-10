import os
import sys
from ultralytics import YOLO
import cv2
import numpy as np
# Apply PyTorch safe-load patch for PyTorch 2.6+ (weights_only) and allowlist ultralytics DetectionModel
try:
    import torch
    _orig_load = getattr(torch, 'load', None)
    if _orig_load is not None:
        def _patched_load(*args, **kwargs):
            kwargs.setdefault('weights_only', False)
            return _orig_load(*args, **kwargs)
        torch.load = _patched_load
    # allowlist DetectionModel for safe loading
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

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TEST_IMAGE = os.path.join(ROOT, 'test.jpg')
CCTV_MODEL = os.path.join(ROOT, 'best.pt')
FLOOD_MODEL = os.path.join(ROOT, 'best2.pt')

def run_model(model_path, img_path, conf=0.25):
    print(f"\nTesting model: {model_path} on {img_path} (conf={conf})")
    if not os.path.exists(model_path):
        print(f" Model not found: {model_path}")
        return
    if not os.path.exists(img_path):
        print(f" Test image not found: {img_path}")
        return

    model = YOLO(model_path)
    img = cv2.imread(img_path)
    if img is None:
        print("Failed to read test image")
        return

    results = model.predict(source=img, conf=conf, verbose=False)
    if len(results) == 0:
        print(" No results returned by model")
        return

    res = results[0]
    print(f" Raw boxes: {len(res.boxes)}")
    for i, box in enumerate(res.boxes):
        cls = int(box.cls[0]) if hasattr(box, 'cls') else None
        confs = float(box.conf[0]) if hasattr(box, 'conf') else None
        xyxy = [float(x) for x in box.xyxy[0]] if hasattr(box, 'xyxy') else None
        xywh = [float(x) for x in box.xywh[0]] if hasattr(box, 'xywh') else None
        print(f"  [{i}] class={cls} conf={confs:.4f} xyxy={xyxy} xywh={xywh}")

if __name__ == '__main__':
    print("Running quick model checks...")
    run_model(CCTV_MODEL, TEST_IMAGE, conf=0.25)
    run_model(FLOOD_MODEL, TEST_IMAGE, conf=0.25)
    print("Done.")
