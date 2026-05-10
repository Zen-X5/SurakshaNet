import os
from ultralytics import YOLO

MODEL = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'best2.pt'))
print('Model path:', MODEL)
try:
    model = YOLO(MODEL)
    print('names:', getattr(model, 'names', None))
    try:
        # model.model is the internal DetectionModel
        print('internal names:', getattr(model.model, 'names', None))
    except Exception as e:
        print('could not access internal model.names:', e)
    try:
        print('nc:', getattr(model, 'nc', None))
    except:
        pass
except Exception as e:
    print('Error loading model:', e)
