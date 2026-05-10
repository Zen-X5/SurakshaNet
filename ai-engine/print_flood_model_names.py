from flood_detection.detect_flood import FloodDetector

print('Initializing FloodDetector...')
d = FloodDetector()
print('Model path:', d.model_path)
try:
    # ultralytics YOLO object stores names in .model.names or .names
    names = getattr(d.model, 'names', None) or getattr(d.model, 'model', None) and getattr(d.model.model, 'names', None)
    print('names attribute:', names)
    print('confidence threshold:', d.confidence_threshold)
except Exception as e:
    print('Error inspecting model:', e)
