import { useEffect, useState, useRef } from 'react';
import { GovLayout } from '@/components/GovLayout';
import { MapContainer, TileLayer, Marker, Popup, Circle } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { api } from '@/lib/api';
import { toast } from 'sonner';
import { AlertTriangle, Camera, CloudLightning, Brain } from 'lucide-react';
import { format } from 'date-fns';

// Fix for default marker icons in React-Leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Custom marker icons
const createCustomIcon = (color) => {
  return L.divIcon({
    className: 'custom-marker',
    html: `<div style="background: ${color}; width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; border: 3px solid white; box-shadow: 0 4px 12px rgba(0,0,0,0.3);"><svg width="18" height="18" viewBox="0 0 24 24" fill="white" stroke="white" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg></div>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
  });
};

const LiveMap = () => {
  const [incidents, setIncidents] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [mapMode, setMapMode] = useState('LIVE');
  const mapRef = useRef();
  
  const defaultCenter = [26.1445, 91.7362];

  useEffect(() => {
    fetchIncidents();
    const interval = setInterval(fetchIncidents, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchIncidents = async () => {
    try {
      const data = await api.getIncidents({ limit: 100 });
      setIncidents(data.filter(i => i.status !== 'RESOLVED'));
      setLoading(false);
    } catch (error) {
      console.error('Error fetching incidents:', error);
      toast.error('Failed to load incidents');
    }
  };

  useEffect(() => {
    if (mapMode === 'PREDICTIVE' && predictions.length === 0) {
      fetchPredictions();
    }
  }, [mapMode]);

  const fetchPredictions = async () => {
    try {
      toast.loading("Retrieving RAG flood intelligence...", { id: 'ai-pred' });
      const data = await api.getPredictions();
      setPredictions(data);
      toast.success("RAG Flood Intelligence Ready", { id: 'ai-pred' });
    } catch (error) {
      console.error('Error fetching predictions:', error);
      toast.error("Failed to load flood intelligence", { id: 'ai-pred' });
    }
  };

  const getMarkerColor = (incident) => {
    if (incident.type === 'CCTV') return '#DC2626';
    if (incident.type === 'SOS') return '#D97706';
    if (incident.type === 'DISASTER') return '#2563EB';
    if (incident.type === 'FLOOD') return '#0ea5e9'; // Light Blue
    if (incident.type === 'LANDSLIDE') return '#a16207'; // Brown
    return '#059669';
  };

  const displayData = mapMode === 'LIVE' ? incidents : predictions;

  return (
    <GovLayout>
      <div className="h-full flex flex-col" data-testid="live-map-page">
        <div className="p-6 border-b border-[#334155]">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-3xl font-bold text-white">
                {mapMode === 'LIVE' ? 'LIVE MAP' : 'AI PREDICTIONS'}
              </h1>
              <p className="text-[#94A3B8] mt-1">
                {mapMode === 'LIVE' 
                  ? 'Real-time Incident Location Tracking' 
                  : 'AI-Powered Disaster Forecasting System'}
              </p>
            </div>
            <div className="flex bg-[#1E293B] p-1 rounded-lg border border-[#334155]">
              <button
                onClick={() => setMapMode('LIVE')}
                className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                  mapMode === 'LIVE' 
                    ? 'bg-[#3B82F6] text-white' 
                    : 'text-[#94A3B8] hover:text-white'
                }`}
              >
                🔴 Live Reports
              </button>
              <button
                onClick={() => setMapMode('PREDICTIVE')}
                className={`px-4 py-2 rounded-md text-sm font-medium transition-colors flex items-center gap-2 ${
                  mapMode === 'PREDICTIVE' 
                    ? 'bg-[#8B5CF6] text-white' 
                    : 'text-[#94A3B8] hover:text-white'
                }`}
              >
                <Brain size={16} />
                AI Predictions
              </button>
            </div>
          </div>

          <div className="flex items-center justify-end">
            <div className="flex items-center gap-4">
              {mapMode === 'LIVE' ? (
                <>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 bg-[#DC2626] rounded-full"></div>
                    <span className="text-[#94A3B8] text-sm">CCTV</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 bg-[#D97706] rounded-full"></div>
                    <span className="text-[#94A3B8] text-sm">SOS</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 bg-[#2563EB] rounded-full"></div>
                    <span className="text-[#94A3B8] text-sm">Disaster</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 bg-[#0ea5e9] rounded-full"></div>
                    <span className="text-[#94A3B8] text-sm">Flood Risk</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 bg-[#a16207] rounded-full"></div>
                    <span className="text-[#94A3B8] text-sm">Landslide Risk</span>
                  </div>
                </>
              )}
              <div className="px-3 py-1 bg-[#1E293B] border border-[#334155] rounded-lg mono text-sm text-white">
                {displayData.length} {mapMode === 'LIVE' ? 'Active' : 'Predicted'}
              </div>
            </div>
          </div>
        </div>

        <div className="flex-1 relative" data-testid="map-container">
          {loading ? (
            <div className="flex items-center justify-center h-full bg-[#1E293B]">
              <p className="text-[#94A3B8]">Loading map...</p>
            </div>
          ) : (
            <MapContainer
              center={defaultCenter}
              zoom={13}
              style={{ height: '100%', width: '100%' }}
              ref={mapRef}
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              
              {displayData
                .filter((incident) =>
                  Number.isFinite(Number(incident.location?.lat)) &&
                  Number.isFinite(Number(incident.location?.lng))
                )
                .map((incident) => (
                <Marker
                  key={incident.id}
                  position={[incident.location.lat, incident.location.lng]}
                  icon={createCustomIcon(getMarkerColor(incident))}
                >
                  <Popup>
                    <div className="p-2" style={{ minWidth: '250px' }}>
                      <div className="flex items-center gap-2 mb-2">
                        <span className="px-2 py-1 rounded text-xs font-bold" style={{
                          background: getMarkerColor(incident) + '33',
                          color: getMarkerColor(incident)
                        }}>
                          {incident.type}
                        </span>
                        <span className="text-xs font-bold" style={{ color: getMarkerColor(incident) }}>
                          {incident.severity}
                        </span>
                      </div>
                      <h3 className="font-bold mb-1">{incident.description}</h3>
                      <p className="text-sm text-gray-600 mb-2">
                        {incident.location?.address || `${Number(incident.location.lat).toFixed(4)}, ${Number(incident.location.lng).toFixed(4)}`}
                      </p>
                      {mapMode === 'PREDICTIVE' && (
                        <div className="space-y-2 mb-2">
                          <p className="text-sm font-semibold" style={{ color: getMarkerColor(incident) }}>
                            Confidence: {incident.confidence_score ?? incident.confidence}%
                          </p>
                          {incident.historical_context && (
                            <p className="text-xs text-gray-600 leading-5">
                              {incident.historical_context}
                            </p>
                          )}
                          {incident.vulnerability_explanation && (
                            <p className="text-xs text-gray-600 leading-5">
                              Why vulnerable: {incident.vulnerability_explanation}
                            </p>
                          )}
                          {incident.runoff_analysis?.enabled && (
                            <p className="text-xs text-gray-500 leading-5">
                              Runoff: {incident.runoff_analysis.upstream_rainfall_24h_mm}mm upstream / {incident.runoff_analysis.runoff_pressure_score} score
                            </p>
                          )}
                          {Array.isArray(incident.retrieved_rag_evidence) && incident.retrieved_rag_evidence.length > 0 && (
                            <p className="text-xs text-gray-500 leading-5">
                              Evidence: {incident.retrieved_rag_evidence.slice(0, 2).map((item) => item.source).join(', ')}
                            </p>
                          )}
                        </div>
                      )}
                      <p className="text-xs text-gray-500">
                        {mapMode === 'PREDICTIVE' ? 'Predicted Time: ' : ''}
                        {format(new Date(incident.timestamp), 'dd MMM yyyy HH:mm:ss')}
                      </p>
                      <p className="text-xs text-gray-500 mt-1">ID: {incident.id.slice(0, 8)}</p>
                    </div>
                  </Popup>
                  
                  {incident.severity === 'CRITICAL' && (
                    <Circle
                      center={[incident.location.lat, incident.location.lng]}
                      radius={200}
                      pathOptions={{
                        fillColor: getMarkerColor(incident),
                        fillOpacity: 0.1,
                        color: getMarkerColor(incident),
                        weight: 2,
                        opacity: 0.5
                      }}
                    />
                  )}
                </Marker>
              ))}
            </MapContainer>
          )}
        </div>
      </div>
    </GovLayout>
  );
};

export default LiveMap;
