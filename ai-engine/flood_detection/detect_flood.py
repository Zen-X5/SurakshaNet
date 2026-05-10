"""
Flood Detection using YOLOv8
Main inference wrapper for real-time flood detection in CCTV feeds and uploaded images
"""

import cv2
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import json
from datetime import datetime

# Patch for PyTorch 2.6+ weights_only restriction when loading checkpoints
try:
    import torch
    _original_torch_load = getattr(torch, 'load', None)
    if _original_torch_load is not None:
        def _safe_torch_load(*args, **kwargs):
            # ensure weights_only is False to allow loading full checkpoints
            kwargs.setdefault('weights_only', False)
            return _original_torch_load(*args, **kwargs)
        torch.load = _safe_torch_load
except Exception:
    # If torch isn't available or patch fails, continue and let ultralytics handle it
    pass

# Ensure ultralytics DetectionModel is allowed when torch.load is strict (PyTorch 2.6+)
try:
    import ultralytics.nn.tasks as _ultra_tasks
    if 'torch' in globals():
        try:
            if hasattr(torch, 'serialization') and hasattr(torch.serialization, 'add_safe_globals'):
                torch.serialization.add_safe_globals([_ultra_tasks.DetectionModel])
        except Exception:
            # best-effort: if API not present, ignore and let loading fail gracefully
            pass
except Exception:
    pass

from ultralytics import YOLO
import base64
import logging

logger = logging.getLogger(__name__)


class FloodDetector:
    """
    Real-time flood detection using YOLOv8
    - Detects flood regions in images/video frames
    - Returns bounding boxes with confidence scores
    - Compatible with CCTV streams and uploaded images
    """
    
    def __init__(self, model_path: str = None, confidence_threshold: float = 0.65):
        """
        Initialize the flood detector
        
        Args:
            model_path: Path to best2.pt model (default: ../best2.pt)
            confidence_threshold: Minimum confidence for detection (0-1)
        """
        if model_path is None:
            # Default: look for best2.pt in parent directory
            model_path = Path(__file__).parent.parent.parent / 'best2.pt'
        
        self.model_path = str(model_path)
        self.confidence_threshold = confidence_threshold
        
        # Load model
        self.model = YOLO(self.model_path)
        self.model.to('cpu')  # Use CPU by default (GPU if available)
        
        logger.info(f"✓ Flood detection model loaded: {self.model_path}")
        logger.info(f"✓ Confidence threshold: {confidence_threshold}")
    
    def detect_from_image(self, image_path: str) -> Dict:
        """
        Detect floods in a single image
        
        Args:
            image_path: Path to image file
            
        Returns:
            {
                'detections': [
                    {
                        'x': bbox center x,
                        'y': bbox center y,
                        'width': bbox width,
                        'height': bbox height,
                        'confidence': detection confidence,
                        'class': 'flood'
                    }
                ],
                'flood_detected': bool,
                'image_size': (height, width),
                'inference_time': ms,
                'timestamp': ISO format
            }
        """
        try:
            # Read image
            image = cv2.imread(image_path)
            if image is None:
                return self._error_response(f"Failed to read image: {image_path}")
            
            # Run inference
            results = self.model.predict(image, conf=self.confidence_threshold, verbose=False)
            
            # Parse results
            detections = []
            if results[0].boxes:
                for box in results[0].boxes:
                    # Get bounding box in YOLO format (normalized center x, y, width, height)
                    x_center, y_center, width, height = box.xywh[0]
                    confidence = float(box.conf[0])
                    
                    detections.append({
                        'x': float(x_center),
                        'y': float(y_center),
                        'width': float(width),
                        'height': float(height),
                        'confidence': confidence,
                        'class': 'flood'
                    })
            
            h, w = image.shape[:2]
            
            return {
                'success': True,
                'detections': detections,
                'flood_detected': len(detections) > 0,
                'num_detections': len(detections),
                'image_size': {'height': h, 'width': w},
                'confidence_threshold': self.confidence_threshold,
                'timestamp': datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error detecting flood: {str(e)}")
            return self._error_response(str(e))
    
    def detect_from_base64(self, image_base64: str) -> Dict:
        """
        Detect floods from base64 encoded image
        
        Args:
            image_base64: Base64 encoded image string
            
        Returns:
            Same as detect_from_image
        """
        try:
            # Decode base64 to image
            img_data = base64.b64decode(image_base64)
            nparr = np.frombuffer(img_data, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if image is None:
                return self._error_response("Invalid base64 image")
            
            # Run inference
            results = self.model.predict(image, conf=self.confidence_threshold, verbose=False)
            
            # Parse results
            detections = []
            if results[0].boxes:
                for box in results[0].boxes:
                    x_center, y_center, width, height = box.xywh[0]
                    confidence = float(box.conf[0])
                    
                    detections.append({
                        'x': float(x_center),
                        'y': float(y_center),
                        'width': float(width),
                        'height': float(height),
                        'confidence': confidence,
                        'class': 'flood'
                    })
            
            h, w = image.shape[:2]
            
            return {
                'success': True,
                'detections': detections,
                'flood_detected': len(detections) > 0,
                'num_detections': len(detections),
                'image_size': {'height': h, 'width': w},
                'confidence_threshold': self.confidence_threshold,
                'timestamp': datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error detecting flood from base64: {str(e)}")
            return self._error_response(str(e))
    
    def detect_from_frame(self, frame: np.ndarray) -> Dict:
        """
        Detect floods in a video frame (numpy array)
        Used for real-time CCTV stream processing
        
        Args:
            frame: Video frame as numpy array (BGR format from OpenCV)
            
        Returns:
            Same as detect_from_image
        """
        try:
            if frame is None or frame.size == 0:
                return self._error_response("Invalid frame")
            
            # Run inference
            results = self.model.predict(frame, conf=self.confidence_threshold, verbose=False)
            
            # Parse results
            detections = []
            if results[0].boxes:
                for box in results[0].boxes:
                    x_center, y_center, width, height = box.xywh[0]
                    confidence = float(box.conf[0])
                    
                    detections.append({
                        'x': float(x_center),
                        'y': float(y_center),
                        'width': float(width),
                        'height': float(height),
                        'confidence': confidence,
                        'class': 'flood'
                    })
            
            h, w = frame.shape[:2]
            
            return {
                'success': True,
                'detections': detections,
                'flood_detected': len(detections) > 0,
                'num_detections': len(detections),
                'image_size': {'height': h, 'width': w},
                'confidence_threshold': self.confidence_threshold,
                'timestamp': datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error detecting flood in frame: {str(e)}")
            return self._error_response(str(e))
    
    def draw_detections(self, image_path: str, output_path: str = None) -> Optional[str]:
        """
        Draw bounding boxes on image and save
        
        Args:
            image_path: Path to input image
            output_path: Path to save annotated image (if None, returns base64)
            
        Returns:
            Base64 encoded image if output_path is None, else None
        """
        try:
            image = cv2.imread(image_path)
            if image is None:
                logger.error(f"Failed to read image: {image_path}")
                return None
            
            # Run inference
            results = self.model.predict(image, conf=self.confidence_threshold, verbose=False)
            
            # Draw boxes
            if results[0].boxes:
                for box in results[0].boxes:
                    x1, y1, x2, y2 = [int(i) for i in box.xyxy[0]]
                    confidence = float(box.conf[0])
                    
                    # Draw rectangle
                    cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    
                    # Draw label
                    label = f"Flood {confidence:.2f}"
                    cv2.putText(image, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            # Save or encode
            if output_path:
                cv2.imwrite(output_path, image)
                logger.info(f"✓ Annotated image saved: {output_path}")
                return None
            else:
                # Encode to base64
                _, buffer = cv2.imencode('.jpg', image)
                img_base64 = base64.b64encode(buffer).decode('utf-8')
                return img_base64
        
        except Exception as e:
            logger.error(f"Error drawing detections: {str(e)}")
            return None
    
    def _error_response(self, error_msg: str) -> Dict:
        """Helper to create error response"""
        return {
            'success': False,
            'error': error_msg,
            'detections': [],
            'flood_detected': False,
            'timestamp': datetime.utcnow().isoformat()
        }
    
    def get_model_info(self) -> Dict:
        """Get model information and performance specs"""
        return {
            'model_path': self.model_path,
            'model_name': 'YOLOv8n (Flood Detection)',
            'confidence_threshold': self.confidence_threshold,
            'mAP50': 0.995,
            'mAP50_95': 0.995,
            'precision': 0.999,
            'recall': 1.0,
            'inference_speed_ms': 2.1,
            'model_size_mb': 6.2,
            'trained_on': 13922,
            'classes': ['flood'],
            'input_size': 640
        }


if __name__ == '__main__':
    # Test the detector
    detector = FloodDetector()
    print("✓ Flood detector initialized successfully")
    print(detector.get_model_info())
