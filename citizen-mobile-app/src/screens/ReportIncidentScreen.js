import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  Alert,
  ActivityIndicator,
} from 'react-native';
import Icon from 'react-native-vector-icons/MaterialCommunityIcons';
import DocumentPicker from 'react-native-document-picker';
import api from '../services/api';
import { getCurrentLocation, requestLocationPermission } from '../utils/location';

const ReportIncidentScreen = ({ navigation }) => {
  const [loading, setLoading] = useState(false);
  const [videoFile, setVideoFile] = useState(null);
  const [videoFileName, setVideoFileName] = useState('');
  const [floodImage, setFloodImage] = useState(null);
  const [floodImageName, setFloodImageName] = useState('');
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    severity: 'MEDIUM',
    type: 'SOS',
  });

  const handleVideoSelect = async () => {
    try {
      const result = await DocumentPicker.pick({
        type: [DocumentPicker.types.video],
      });
      const picked = Array.isArray(result) ? result[0] : result;

      if (!picked?.uri) {
        Alert.alert('Error', 'Selected file is invalid. Please pick another video.');
        return;
      }

      setVideoFile(picked);
      setVideoFileName(picked.name || 'Selected video');
      Alert.alert('Success', `Video selected: ${picked.name || 'Unnamed video'}`);
    } catch (err) {
      if (!DocumentPicker.isCancel(err)) {
        console.error('Video selection error:', err);
        Alert.alert('Error', 'Failed to select video');
      }
    }
  };

  const clearVideoSelection = () => {
    setVideoFile(null);
    setVideoFileName('');
  };

  const handleFloodImageSelect = async () => {
    try {
      const result = await DocumentPicker.pick({
        type: [DocumentPicker.types.images],
      });
      const picked = Array.isArray(result) ? result[0] : result;

      if (!picked?.uri) {
        Alert.alert('Error', 'Selected image is invalid. Please pick another image.');
        return;
      }

      setFloodImage(picked);
      setFloodImageName(picked.name || 'Selected image');
      Alert.alert('Success', `Image selected: ${picked.name || 'Unnamed image'}`);
    } catch (err) {
      if (!DocumentPicker.isCancel(err)) {
        console.error('Image selection error:', err);
        Alert.alert('Error', 'Failed to select image');
      }
    }
  };

  const clearFloodImageSelection = () => {
    setFloodImage(null);
    setFloodImageName('');
  };

  const handleSubmit = async () => {
    if (!formData.name.trim() || !formData.description.trim()) {
      Alert.alert('Error', 'Please fill in all required fields');
      return;
    }

    // CCTV requires video
    if (formData.type === 'CCTV' && !videoFile) {
      Alert.alert('Error', 'Please select a video for CCTV incident');
      return;
    }

    // FLOOD requires image
    if (formData.type === 'FLOOD' && !floodImage) {
      Alert.alert('Error', 'Please select an image for flood detection');
      return;
    }

    setLoading(true);

    try {
      if (formData.type === 'CCTV') {
        // For CCTV, location is optional - try to get it but don't fail if timeout
        let location = null;
        try {
          const hasPermission = await requestLocationPermission();
          if (hasPermission) {
            location = await getCurrentLocation();
          }
        } catch (locErr) {
          console.warn('Location unavailable, proceeding without it:', locErr);
          // Continue without location
        }

        // Handle CCTV video upload
        const formDataToSend = new FormData();
        formDataToSend.append('video', {
          uri: videoFile.uri,
          type: videoFile.type || 'application/octet-stream',
          name: videoFile.name || `cctv_${Date.now()}.mp4`,
        });

        if (location) {
          formDataToSend.append('location', JSON.stringify({
            lat: location.lat,
            lng: location.lng,
            address: `Lat: ${location.lat.toFixed(4)}, Lng: ${location.lng.toFixed(4)}`,
          }));
        } else {
          formDataToSend.append('location', JSON.stringify({
            lat: 0,
            lng: 0,
            address: 'Location unavailable',
          }));
        }

        formDataToSend.append('description', formData.description);
        formDataToSend.append('reportedBy', formData.name);
        formDataToSend.append('severity', formData.severity);

        await api.post('/cctv/analyze', formDataToSend);

        Alert.alert('Success', 'CCTV footage submitted for analysis!', [
          { text: 'OK', onPress: () => navigation.navigate('Home') },
        ]);
        setFormData({ name: '', description: '', severity: 'MEDIUM', type: 'SOS' });
        clearVideoSelection();
      } else if (formData.type === 'FLOOD') {
        let location = null;
        try {
          const hasPermission = await requestLocationPermission();
          if (hasPermission) {
            location = await getCurrentLocation();
          }
        } catch (locErr) {
          console.warn('Flood location unavailable, proceeding with fallback:', locErr);
        }

        const floodData = new FormData();
        floodData.append('image', {
          uri: floodImage.uri,
          type: floodImage.type || 'image/jpeg',
          name: floodImage.name || `flood_${Date.now()}.jpg`,
        });
        floodData.append('description', formData.description);
        floodData.append('reportedBy', formData.name);
        floodData.append('severity', formData.severity);

        if (location) {
          floodData.append('location', JSON.stringify({
            lat: location.lat,
            lng: location.lng,
            address: `Lat: ${location.lat.toFixed(4)}, Lng: ${location.lng.toFixed(4)}`,
          }));
        }

        const result = await api.post('/flood-detection/detect-and-report', floodData);

        if (result?.flood_detected) {
          Alert.alert('Flood Detected', 'Flood image matched and incident reported to dashboard!', [
            { text: 'OK', onPress: () => navigation.navigate('Home') },
          ]);
        } else {
          Alert.alert('No Flood Detected', 'Image processed but no flood pattern was detected.');
        }

        setFormData({ name: '', description: '', severity: 'MEDIUM', type: 'SOS' });
        clearFloodImageSelection();
      } else {
        // Handle SOS/Disaster incident - location required
        const hasPermission = await requestLocationPermission();
        if (!hasPermission) {
          Alert.alert('Permission Denied', 'Location permission is required');
          setLoading(false);
          return;
        }

        const location = await getCurrentLocation();

        const incidentData = {
          type: formData.type,
          location: {
            lat: location.lat,
            lng: location.lng,
            address: `Lat: ${location.lat.toFixed(4)}, Lng: ${location.lng.toFixed(4)}`,
          },
          description: formData.description,
          severity: formData.severity,
          reportedBy: formData.name,
        };

        await api.createSOSIncident(incidentData);
        Alert.alert('Success', 'Incident reported successfully!', [
          { text: 'OK', onPress: () => navigation.navigate('Home') },
        ]);
        setFormData({ name: '', description: '', severity: 'MEDIUM', type: 'SOS' });
      }
    } catch (error) {
      console.error('Error reporting incident:', error);
      const errorMsg = error?.response?.data?.error || error?.message || 'Unknown error';
      Alert.alert('Error', `Failed to report incident: ${errorMsg}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Icon name="file-document" size={48} color="#2563EB" />
        <Text style={styles.headerTitle}>Report Incident</Text>
        <Text style={styles.headerSubtitle}>Help us keep the community safe</Text>
      </View>

      <View style={styles.form}>
        <Text style={styles.label}>Your Name *</Text>
        <TextInput
          style={styles.input}
          placeholder="Enter your name"
          value={formData.name}
          onChangeText={(text) => setFormData({ ...formData, name: text })}
        />

        <Text style={styles.label}>Incident Type *</Text>
        <View style={styles.typeContainer}>
          {['SOS', 'DISASTER', 'CCTV', 'FLOOD'].map((type) => (
            <TouchableOpacity
              key={type}
              style={[
                styles.typeButton,
                formData.type === type && styles.typeButtonActive,
              ]}
              onPress={() => setFormData({ ...formData, type })}
            >
              <Text
                style={[
                  styles.typeText,
                  formData.type === type && styles.typeTextActive,
                ]}
              >
                {type === 'SOS'
                  ? 'Emergency / SOS'
                  : type === 'CCTV'
                    ? 'CCTV Footage'
                    : type === 'FLOOD'
                      ? 'Flood Image Report'
                      : 'Natural Disaster'}
              </Text>
            </TouchableOpacity>
          ))}
        </View>

        <Text style={styles.label}>Description *</Text>
        <TextInput
          style={[styles.input, styles.textArea]}
          placeholder="Describe what happened in detail..."
          value={formData.description}
          onChangeText={(text) => setFormData({ ...formData, description: text })}
          multiline
          numberOfLines={6}
        />

        {formData.type === 'CCTV' && (
          <View style={styles.videoSection}>
            <Text style={styles.label}>Video Upload *</Text>
            {videoFile ? (
              <View style={styles.videoSelectedBox}>
                <Icon name="video" size={24} color="#059669" />
                <View style={styles.videoInfoContent}>
                  <Text style={styles.videoFileName}>{videoFileName}</Text>
                  <Text style={styles.videoFileInfo}>Ready to upload</Text>
                </View>
                <TouchableOpacity onPress={clearVideoSelection}>
                  <Icon name="close" size={24} color="#EF4444" />
                </TouchableOpacity>
              </View>
            ) : (
              <TouchableOpacity
                style={styles.videoUploadButton}
                onPress={handleVideoSelect}
              >
                <Icon name="video-plus" size={32} color="#2563EB" />
                <Text style={styles.videoUploadText}>Select Video File</Text>
                <Text style={styles.videoUploadSubtext}>Max 500MB</Text>
              </TouchableOpacity>
            )}
          </View>
        )}

        {formData.type === 'FLOOD' && (
          <View style={styles.videoSection}>
            <Text style={styles.label}>Flood Image Upload *</Text>
            {floodImage ? (
              <View style={styles.videoSelectedBox}>
                <Icon name="image" size={24} color="#059669" />
                <View style={styles.videoInfoContent}>
                  <Text style={styles.videoFileName}>{floodImageName}</Text>
                  <Text style={styles.videoFileInfo}>Ready to detect and report</Text>
                </View>
                <TouchableOpacity onPress={clearFloodImageSelection}>
                  <Icon name="close" size={24} color="#EF4444" />
                </TouchableOpacity>
              </View>
            ) : (
              <TouchableOpacity
                style={styles.videoUploadButton}
                onPress={handleFloodImageSelect}
              >
                <Icon name="image-plus" size={32} color="#2563EB" />
                <Text style={styles.videoUploadText}>Select Flood Image</Text>
                <Text style={styles.videoUploadSubtext}>Use files like flood1.jpg / flood2.png</Text>
              </TouchableOpacity>
            )}
          </View>
        )}

        <Text style={styles.label}>Severity Level *</Text>
        <View style={styles.severityContainer}>
          {[
            { value: 'LOW', label: 'Low' },
            { value: 'MEDIUM', label: 'Medium' },
            { value: 'HIGH', label: 'High' },
            { value: 'CRITICAL', label: 'Critical' },
          ].map((item) => (
            <TouchableOpacity
              key={item.value}
              style={[
                styles.severityButton,
                formData.severity === item.value && styles.severityButtonActive,
              ]}
              onPress={() => setFormData({ ...formData, severity: item.value })}
            >
              <Text
                style={[
                  styles.severityText,
                  formData.severity === item.value && styles.severityTextActive,
                ]}
              >
                {item.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>

        <View style={styles.infoBox}>
          <Icon name="map-marker" size={24} color="#2563EB" />
          <View style={styles.infoContent}>
            <Text style={styles.infoTitle}>Location Auto-Capture</Text>
            <Text style={styles.infoText}>
              Your current location will be automatically attached to the report
            </Text>
          </View>
        </View>

        <TouchableOpacity
          style={styles.submitButton}
          onPress={handleSubmit}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.submitButtonText}>Submit Report</Text>
          )}
        </TouchableOpacity>

        <View style={styles.warningBox}>
          <Icon name="alert" size={24} color="#DC2626" />
          <View style={styles.infoContent}>
            <Text style={styles.warningTitle}>For Immediate Emergencies</Text>
            <Text style={styles.warningText}>
              If you're in immediate danger, please call emergency services or use the SOS button
            </Text>
          </View>
        </View>
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0F172A', // Slate-900 Main background
  },
  header: {
    alignItems: 'center',
    paddingVertical: 32,
    paddingHorizontal: 20,
    backgroundColor: '#1E293B', // Slate-800 Header Area
  },
  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: '#F1F5F9', // Slate-100 Text
    marginTop: 12,
  },
  headerSubtitle: {
    fontSize: 14,
    color: '#94A3B8', // Slate-400 Text
    marginTop: 8,
  },
  form: {
    padding: 20,
  },
  label: {
    fontSize: 14,
    fontWeight: '600',
    color: '#F1F5F9', // Slate-100 Text
    marginBottom: 8,
    marginTop: 16,
  },
  input: {
    borderWidth: 1,
    borderColor: '#334155', // Slate-700 Border
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    color: '#F1F5F9', // Slate-100 Text
    backgroundColor: '#1E293B', // Slate-800 Card
  },
  textArea: {
    height: 120,
    textAlignVertical: 'top',
  },
  typeContainer: {
    gap: 8,
  },
  typeButton: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#334155', // Slate-700
    backgroundColor: '#1E293B', // Slate-800
  },
  typeButtonActive: {
    backgroundColor: '#2563EB', // Blue-600
    borderColor: '#2563EB',
  },
  typeText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#94A3B8', // Slate-400
  },
  typeTextActive: {
    color: '#FFFFFF',
  },
  severityContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  severityButton: {
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#334155', // Slate-700
    backgroundColor: '#1E293B', // Slate-800
  },
  severityButtonActive: {
    backgroundColor: '#DC2626', // Red-600
    borderColor: '#DC2626',
  },
  severityText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#94A3B8', // Slate-400
  },
  severityTextActive: {
    color: '#FFFFFF',
  },
  videoSection: {
    marginTop: 16,
  },
  videoUploadButton: {
    borderWidth: 2,
    borderColor: '#2563EB',
    borderStyle: 'dashed',
    borderRadius: 8,
    padding: 24,
    alignItems: 'center',
    backgroundColor: '#1E3A8A',
    gap: 8,
  },
  videoUploadText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#2563EB',
  },
  videoUploadSubtext: {
    fontSize: 12,
    color: '#60A5FA',
  },
  videoSelectedBox: {
    flexDirection: 'row',
    backgroundColor: '#1E293B',
    borderWidth: 1,
    borderColor: '#059669',
    borderRadius: 8,
    padding: 12,
    alignItems: 'center',
    gap: 12,
  },
  videoInfoContent: {
    flex: 1,
  },
  videoFileName: {
    fontSize: 14,
    fontWeight: '600',
    color: '#F1F5F9',
    marginBottom: 4,
  },
  videoFileInfo: {
    fontSize: 12,
    color: '#059669',
  },
  infoBox: {
    flexDirection: 'row',
    backgroundColor: '#172554', // Blue-950 Dark Info Box
    borderWidth: 1,
    borderColor: '#1E3A8A', // Blue-900 border
    borderRadius: 8,
    padding: 16,
    marginTop: 24,
    gap: 12,
  },
  infoContent: {
    flex: 1,
  },
  infoTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#93C5FD', // Blue-300 Light Header
    marginBottom: 4,
  },
  infoText: {
    fontSize: 12,
    color: '#60A5FA', // Blue-400 Info Text
  },
  submitButton: {
    backgroundColor: '#059669', // Emerald/Gov theme active green
    borderRadius: 8,
    paddingVertical: 16,
    alignItems: 'center',
    marginTop: 24,
  },
  submitButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  warningBox: {
    flexDirection: 'row',
    backgroundColor: '#450A0A', // Red-950 Dark Red Warning Box
    borderWidth: 1,
    borderColor: '#7F1D1D', // Red-900 border
    borderRadius: 8,
    padding: 16,
    marginTop: 16,
    gap: 12,
  },
  warningTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#FCA5A5', // Red-300 Light Header
    marginBottom: 4,
  },
  warningText: {
    fontSize: 12,
    color: '#F87171', // Red-400 Text
  },
});

export default ReportIncidentScreen;
