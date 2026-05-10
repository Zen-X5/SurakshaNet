import React, { useState, useRef } from 'react';
import './FloodDetectionUpload.css';

const FloodDetectionUpload = () => {
    const [selectedImage, setSelectedImage] = useState(null);
    const [imagePreview, setImagePreview] = useState(null);
    const [loading, setLoading] = useState(false);
    const [detectionResult, setDetectionResult] = useState(null);
    const [error, setError] = useState(null);
    const fileInputRef = useRef(null);

    const handleImageSelect = (e) => {
        const file = e.target.files[0];
        if (file) {
            // Validate file type
            if (!['image/jpeg', 'image/png', 'image/jpg'].includes(file.type)) {
                setError('Please select a valid image (JPG/PNG)');
                return;
            }

            // Validate file size (max 50MB)
            if (file.size > 50 * 1024 * 1024) {
                setError('Image size must be less than 50MB');
                return;
            }

            setSelectedImage(file);
            setError(null);

            // Create preview
            const reader = new FileReader();
            reader.onloadend = () => {
                setImagePreview(reader.result);
            };
            reader.readAsDataURL(file);
        }
    };

    const handleDetect = async () => {
        if (!selectedImage) {
            setError('Please select an image first');
            return;
        }

        setLoading(true);
        setError(null);

        try {
            const formData = new FormData();
            formData.append('image', selectedImage);

            const response = await fetch('/api/flood-detection/detect', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (data.success) {
                setDetectionResult(data);
            } else {
                setError(data.error || 'Detection failed');
            }
        } catch (err) {
            setError(`Error: ${err.message}`);
        } finally {
            setLoading(false);
        }
    };

    const handleClear = () => {
        setSelectedImage(null);
        setImagePreview(null);
        setDetectionResult(null);
        setError(null);
        if (fileInputRef.current) {
            fileInputRef.current.value = '';
        }
    };

    const drawDetections = () => {
        if (!imagePreview || !detectionResult || detectionResult.detections.length === 0) {
            return imagePreview;
        }

        return (
            <div className="detection-canvas-container">
                <img src={imagePreview} alt="Detection" className="detection-image" />
                <svg className="detection-overlay" viewBox={`0 0 ${detectionResult.image_size.width} ${detectionResult.image_size.height}`}>
                    {detectionResult.detections.map((det, idx) => {
                        const x1 = det.x - det.width / 2;
                        const y1 = det.y - det.height / 2;
                        return (
                            <g key={idx}>
                                <rect
                                    x={x1}
                                    y={y1}
                                    width={det.width}
                                    height={det.height}
                                    fill="none"
                                    stroke="#00ff00"
                                    strokeWidth="3"
                                />
                                <text
                                    x={x1}
                                    y={y1 - 10}
                                    fontSize="16"
                                    fill="#00ff00"
                                    fontWeight="bold"
                                >
                                    Flood {(det.confidence * 100).toFixed(1)}%
                                </text>
                            </g>
                        );
                    })}
                </svg>
            </div>
        );
    };

    return (
        <div className="flood-detection-upload">
            <div className="upload-container">
                <h2>🌊 Flood Detection Tool</h2>
                <p className="subtitle">Upload an image to detect floods in real-time</p>

                {/* Upload Section */}
                <div className="upload-section">
                    <div
                        className={`upload-box ${selectedImage ? 'has-image' : ''}`}
                        onClick={() => fileInputRef.current?.click()}
                    >
                        {!selectedImage ? (
                            <div className="upload-placeholder">
                                <div className="upload-icon">📸</div>
                                <p>Click to upload or drag & drop</p>
                                <p className="upload-hint">JPG, PNG (max 50MB)</p>
                            </div>
                        ) : (
                            <div className="image-preview-small">{selectedImage.name}</div>
                        )}
                    </div>
                    <input
                        ref={fileInputRef}
                        type="file"
                        accept="image/*"
                        onChange={handleImageSelect}
                        hidden
                    />
                </div>

                {/* Error Message */}
                {error && <div className="error-message">❌ {error}</div>}

                {/* Image Preview */}
                {imagePreview && !detectionResult && (
                    <div className="preview-section">
                        <img src={imagePreview} alt="Preview" className="preview-image" />
                    </div>
                )}

                {/* Detection Buttons */}
                <div className="button-group">
                    <button
                        className="btn btn-primary"
                        onClick={handleDetect}
                        disabled={!selectedImage || loading}
                    >
                        {loading ? 'Detecting...' : '🔍 Detect Flood'}
                    </button>
                    {selectedImage && (
                        <button className="btn btn-secondary" onClick={handleClear}>
                            Clear
                        </button>
                    )}
                </div>

                {/* Detection Result */}
                {detectionResult && (
                    <div className="result-section">
                        <div className={`result-header ${detectionResult.flood_detected ? 'detected' : 'clear'}`}>
                            {detectionResult.flood_detected ? '⚠️ FLOOD DETECTED' : '✅ NO FLOOD'}
                        </div>

                        {/* Visualization */}
                        <div className="visualization">
                            {drawDetections()}
                        </div>

                        {/* Statistics */}
                        <div className="stats-grid">
                            <div className="stat-card">
                                <div className="stat-label">Detections Found</div>
                                <div className="stat-value">{detectionResult.num_detections}</div>
                            </div>
                            <div className="stat-card">
                                <div className="stat-label">Confidence Threshold</div>
                                <div className="stat-value">{(detectionResult.confidence_threshold * 100).toFixed(0)}%</div>
                            </div>
                            <div className="stat-card">
                                <div className="stat-label">Image Size</div>
                                <div className="stat-value">{detectionResult.image_size.width}x{detectionResult.image_size.height}</div>
                            </div>
                            <div className="stat-card">
                                <div className="stat-label">Timestamp</div>
                                <div className="stat-value">{new Date(detectionResult.timestamp).toLocaleTimeString()}</div>
                            </div>
                        </div>

                        {/* Detections Table */}
                        {detectionResult.detections.length > 0 && (
                            <div className="detections-table">
                                <h3>Detection Details</h3>
                                <table>
                                    <thead>
                                        <tr>
                                            <th>#</th>
                                            <th>Confidence</th>
                                            <th>Position (X, Y)</th>
                                            <th>Size (W, H)</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {detectionResult.detections.map((det, idx) => (
                                            <tr key={idx}>
                                                <td>{idx + 1}</td>
                                                <td>
                                                    <span className="confidence-badge">
                                                        {(det.confidence * 100).toFixed(1)}%
                                                    </span>
                                                </td>
                                                <td>{det.x.toFixed(0)}, {det.y.toFixed(0)}</td>
                                                <td>{det.width.toFixed(0)}, {det.height.toFixed(0)}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}

                        {/* Action Buttons */}
                        <div className="action-buttons">
                            <button className="btn btn-warning">⚡ Report Incident</button>
                            <button className="btn btn-info">📍 Map Location</button>
                            <button className="btn btn-secondary" onClick={handleClear}>
                                Try Another Image
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};

export default FloodDetectionUpload;
