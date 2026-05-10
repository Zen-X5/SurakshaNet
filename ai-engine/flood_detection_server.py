"""
Flood Detection HTTP Server
FastAPI/Flask wrapper to expose flood detection as REST API
Integrates with Node.js backend
"""

from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import os
from pathlib import Path
import logging
from flood_detection import FloodDetector
import traceback

# Initialize Flask app
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize flood detector
try:
    detector = FloodDetector(
        model_path='../../best2.pt',
        # Lower the threshold to improve recall on edge cases; adjust if too noisy
        confidence_threshold=0.45
    )
    logger.info("✓ Flood detection model loaded successfully")
except Exception as e:
    logger.error(f"✗ Failed to load flood detection model: {e}")
    detector = None

# Upload folder
UPLOAD_FOLDER = Path(__file__).parent.parent.parent / 'uploads' / 'flood-detection'
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
app.config['UPLOAD_FOLDER'] = str(UPLOAD_FOLDER)

ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'model_loaded': detector is not None,
        'service': 'flood-detection'
    })


@app.route('/api/flood-detection/detect', methods=['POST'])
def detect():
    """
    Detect floods in uploaded image
    
    Multipart form with 'image' field
    
    Returns:
    {
        'success': bool,
        'detections': [...],
        'flood_detected': bool,
        'num_detections': int,
        'image_size': {...},
        'confidence_threshold': float,
        'timestamp': str
    }
    """
    try:
        if not detector:
            return jsonify({
                'success': False,
                'error': 'Model not loaded'
            }), 500

        # Check file
        if 'image' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No image file provided'
            }), 400

        file = request.files['image']
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No selected file'
            }), 400

        if not allowed_file(file.filename):
            return jsonify({
                'success': False,
                'error': 'Only JPG/PNG images allowed'
            }), 400

        # Save file temporarily
        filename = secure_filename(file.filename)
        timestamp = __import__('time').time()
        temp_filename = f"flood-{timestamp}-{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], temp_filename)
        file.save(filepath)

        # Run detection
        result = detector.detect_from_image(filepath)

        logger.info(f"✓ Flood detection completed: {result['num_detections']} detections")

        return jsonify(result)

    except Exception as e:
        logger.error(f"✗ Error in detect: {str(e)}\n{traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/api/flood-detection/detect-base64', methods=['POST'])
def detect_base64():
    """
    Detect floods in base64 encoded image
    
    Request body:
    { "image": "data:image/jpeg;base64,..." or just the base64 string }
    
    Returns: Same as /detect endpoint
    """
    try:
        if not detector:
            return jsonify({
                'success': False,
                'error': 'Model not loaded'
            }), 500

        data = request.get_json()
        if not data or 'image' not in data:
            return jsonify({
                'success': False,
                'error': 'No image data provided'
            }), 400

        image_data = data['image']

        # Handle data URL format
        if image_data.startswith('data:image'):
            image_data = image_data.split(',')[1]

        # Run detection
        result = detector.detect_from_base64(image_data)

        logger.info(f"✓ Flood detection completed: {result['num_detections']} detections")

        return jsonify(result)

    except Exception as e:
        logger.error(f"✗ Error in detect_base64: {str(e)}\n{traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/api/flood-detection/model-info', methods=['GET'])
def model_info():
    """Get model information and performance metrics"""
    try:
        if not detector:
            return jsonify({
                'success': False,
                'error': 'Model not loaded'
            }), 500

        info = detector.get_model_info()
        return jsonify({
            'success': True,
            'data': info
        })

    except Exception as e:
        logger.error(f"✗ Error in model_info: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/flood-detection/stats', methods=['GET'])
def stats():
    """Get service statistics"""
    return jsonify({
        'service': 'Flood Detection',
        'model': 'YOLOv8n',
        'version': '1.0.0',
        'status': 'operational',
        'upload_folder': str(UPLOAD_FOLDER),
        'max_file_size_mb': 50
    })


@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({
        'success': False,
        'error': 'File too large (max 50MB)'
    }), 413


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


if __name__ == '__main__':
    logger.info("🚀 Starting Flood Detection HTTP Server...")
    logger.info(f"📁 Upload folder: {UPLOAD_FOLDER}")
    logger.info(f"🔗 Available at: http://localhost:5001")
    
    # Run server
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=False,
        threaded=True
    )
