import os
import cv2
import numpy as np
import base64
import pathlib
from ultralytics import YOLO

# Patch for Windows to load Colab/Linux trained PyTorch models
temp = pathlib.PosixPath
pathlib.PosixPath = pathlib.WindowsPath

class CCTVAccidentAgent:
    def __init__(self):
        # Model is now in the same directory as this file
        self.model_path = os.path.abspath(os.path.join(os.path.dirname(__file__), 'best.pt'))
        self.model = None
        self.load_model()

    def load_model(self):
        # Try primary location first, then fall back to repo root paths
        candidate_paths = [self.model_path,
                           os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'best.pt')),
                           os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'best2.pt'))]

        found_path = None
        for p in candidate_paths:
            if p and os.path.exists(p):
                found_path = p
                break

        if found_path:
            try:
                print(f"[CCTV Agent] Loading YOLOv8 model from {found_path}...")
                self.model = YOLO(found_path)
                print("[CCTV Agent] Model loaded successfully.")
            except Exception as e:
                print(f"[CCTV Agent] ERROR LOADING MODEL: {str(e)}")
        else:
            print(f"[CCTV Agent] WARNING: Model file not found at any candidate path. Tried: {candidate_paths}")

    def draw_boxes(self, image: np.ndarray, detections) -> np.ndarray:
        """Draw bounding boxes and labels on the image"""
        img_copy = image.copy()
        
        for det in detections:
            x1, y1, x2, y2 = map(int, det.xyxy[0])
            conf = float(det.conf[0])
            class_id = int(det.cls[0])
            label = self.model.names[class_id]
            
            # Draw red box for accident
            color = (0, 0, 255) # BGR
            cv2.rectangle(img_copy, (x1, y1), (x2, y2), color, 2)
            
            # Add label
            text = f"{label} {conf:.2f}"
            cv2.putText(img_copy, text, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
        return img_copy

    async def detect(self, image_bytes: bytes):
        if not self.model:
            print("[CCTV Agent] Error: Model not loaded")
            return {"error": "Model not loaded"}

        try:
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if img is None:
                print("[CCTV Agent] Error: Invalid image format")
                return {"error": "Invalid image format"}

            # Run inference (baseline conf used for initial filtering)
            baseline_conf = 0.30
            results = self.model.predict(source=img, conf=baseline_conf, save=False)
            
            detections = []
            has_accident = False
            
            if len(results) > 0 and len(results[0].boxes) > 0:
                result = results[0]
                print(f"[CCTV Agent] YOLO found {len(result.boxes)} object(s). Analyzing...")
                
                for box in result.boxes:
                    class_id = int(box.cls[0])
                    class_name = self.model.names[class_id]
                    conf = float(box.conf[0])
                    print(f" -> Detected: [{class_name}] conf: {conf:.4f}")
                    
                    # Critical threshold for accident decision (lowered to reduce false negatives)
                    critical_conf = 0.45
                    if conf >= critical_conf:
                        has_accident = True
                        x1, y1, x2, y2 = map(float, box.xyxy[0])
                        detections.append({
                            "class": class_name,
                            "confidence": conf,
                            "box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
                        })
                
                if has_accident:
                    print(f"[CCTV Agent] ALERT: Accident detected with {len(detections)} objects!")
                    annotated_img = self.draw_boxes(img, result.boxes)
                    _, buffer = cv2.imencode('.jpg', annotated_img)
                    b64_img = base64.b64encode(buffer).decode('utf-8')
                    data_uri = f"data:image/jpeg;base64,{b64_img}"
                    
                    return {
                        "detected": True,
                        "detections": detections,
                        "annotated_frame": data_uri
                    }
            
            print("[CCTV Agent] No accidents detected above 0.60 threshold.")
            return {"detected": False, "detections": []}
            
        except Exception as e:
            print(f"[CCTV Agent] Exception during detection: {str(e)}")
            return {"error": str(e)}

    def get_status(self):
        return {
            "model_loaded": self.model is not None,
            "model_path": self.model_path
        }
