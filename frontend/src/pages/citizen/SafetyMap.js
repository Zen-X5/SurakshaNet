import { useEffect, useState } from 'react';
import { CitizenLayout } from '@/components/CitizenLayout';
import { MapContainer, TileLayer, Marker, Popup, Circle } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { api } from '@/lib/api';
import { toast } from 'sonner';
import { Shield, AlertTriangle, Camera, CloudLightning, Brain } from 'lucide-react';
import { format } from 'date-fns';

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

const createCustomIcon = (color) => {
  return L.divIcon({
    className: 'custom-marker',
    html: `<div style="background: ${color}; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; border: 2px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.3);"></div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
};

const SafetyMap = () => {
  const [incidents, setIncidents] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [userLocation, setUserLocation] = useState(null);
  const [mapMode, setMapMode] = useState('LIVE');
  
  const defaultCenter = [26.1445, 91.7362];

  useEffect(() => {
    fetchIncidents();
    getUserLocation();
    const interval = setInterval(fetchIncidents, 5000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (mapMode === 'PREDICTIVE' && predictions.length === 0) {
      fetchPredictions();
    }
  }, [mapMode, predictions.length]);

  const getUserLocation = () => {
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          setUserLocation({
            lat: position.coords.latitude,
            lng: position.coords.longitude
          });
        },
        (error) => {
          console.error('Error getting location:', error);
        }
      );
    }
  };

  const fetchIncidents = async () => {
    try {
      const data = await api.getIncidents({ limit: 100 });
      setIncidents(data.filter(i => i.status !== 'RESOLVED'));
      setLoading(false);
    } catch (error) {
      console.error('Error fetching incidents:', error);
      toast.error('Failed to load map data');
    }
  };

  const fetchPredictions = async () => {
    try {
      const data = await api.getPredictions();
      setPredictions(data);
    } catch (error) {
      console.error('Error fetching predictions:', error);
      toast.error('Failed to load AI predictions');
      setPredictions(MOCK_PREDICTIONS);
    }
  };

  const getMarkerColor = (incident) => {
    if (incident.type === 'CCTV') return '#DC2626';
    if (incident.type === 'SOS') return '#D97706';
    if (incident.type === 'DISASTER') return '#2563EB';
    if (incident.type === 'FLOOD') return '#0ea5e9';
    if (incident.type === 'LANDSLIDE') return '#a16207';
    return '#059669';
  };

  const MOCK_PREDICTIONS = [
    {
      id: 'pred-1',
      type: 'FLOOD',
      severity: 'HIGH',
      description: 'High probability of flooding due to predicted 150mm rainfall.',
      location: { lat: 26.1445, lng: 91.7362, address: 'Guwahati Lowlands' },
      timestamp: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
      confidence: 85
    },
    {
      id: 'pred-2',
      type: 'LANDSLIDE',
      severity: 'CRITICAL',
      description: 'Soil saturation indicates extreme landslide risk in next 12 hours.',
      location: { lat: 26.1600, lng: 91.7000, address: 'Kamakshya Hill Area' },
      timestamp: new Date(Date.now() + 12 * 60 * 60 * 1000).toISOString(),
      confidence: 92
    }
  ];

  const mapCenter = userLocation || defaultCenter;
  const displayData = mapMode === 'LIVE' ? incidents : predictions;

  return (
    <CitizenLayout>
      <div className="h-[calc(100vh-140px)] flex flex-col" data-testid="safety-map-page">
        <div className="p-4 bg-white border-b border-[#CBD5E1]">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Shield className="w-6 h-6 text-[#059669]" />
              <div>
                <h2 className="font-bold text-[#0F172A]">Safety Map</h2>
                <p className="text-xs text-[#64748B]">
                  {mapMode === 'LIVE' ? 'Live incident tracking' : 'AI Disaster Predictions'}
                </p>
              </div>
            </div>
            <div className="text-right">
              <p className="text-xs text-[#64748B]">{mapMode === 'LIVE' ? 'Active Alerts' : 'Predicted Alerts'}</p>
              <p className="text-lg font-bold text-[#DC2626]">{displayData.length}</p>
            </div>
          </div>
          
          <div className="flex bg-[#F1F5F9] p-1 rounded-lg border border-[#CBD5E1]">
            <button
              onClick={() => setMapMode('LIVE')}
              className={`flex-1 py-1.5 rounded-md text-xs font-medium transition-colors ${
                mapMode === 'LIVE' 
                  ? 'bg-white text-[#0F172A] shadow-sm' 
                  : 'text-[#64748B] hover:text-[#0F172A]'
              }`}
            >
              🔴 Live Reports
            </button>
            <button
              onClick={() => setMapMode('PREDICTIVE')}
              className={`flex-1 py-1.5 rounded-md text-xs font-medium transition-colors flex items-center justify-center gap-1 ${
                mapMode === 'PREDICTIVE' 
                  ? 'bg-white text-[#8B5CF6] shadow-sm' 
                  : 'text-[#64748B] hover:text-[#8B5CF6]'
              }`}
            >
              <Brain size={14} />
              AI Predictions
            </button>
          </div>
            {mapMode === 'PREDICTIVE' && predictions.length > 0 && (
              <p className="mt-3 text-xs text-[#64748B] leading-5">
                {predictions[0]?.historical_context || predictions[0]?.vulnerability_explanation || 'RAG flood intelligence is loaded from Assam historical context, drainage risk, and upstream rainfall signals.'}
              </p>
            )}
        </div>

        <div className="flex-1 relative">
          {loading ? (
            <div className="flex items-center justify-center h-full bg-[#F1F5F9]">
              <p className="text-[#64748B]">Loading map...</p>
            </div>
          ) : (
            <MapContainer
              center={mapCenter}
              zoom={13}
              style={{ height: '100%', width: '100%' }}
            >
              <TileLayer
                attribution='&copy; OpenStreetMap'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              
              {userLocation && (
                <Marker
                  position={[userLocation.lat, userLocation.lng]}
                  icon={createCustomIcon('#059669')}
                >
                  <Popup>
                    <div className="p-2">
                      <p className="font-bold text-green-600">Your Location</p>
                    </div>
                  </Popup>
                </Marker>
              )}
              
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
                    <div className="p-2" style={{ minWidth: '200px' }}>
                      <div className="flex items-center gap-2 mb-2">
                        <span className="px-2 py-1 rounded text-xs font-bold" style={{
                          background: getMarkerColor(incident) + '33',
                          color: getMarkerColor(incident)
                        }}>
                          {incident.type}
                        </span>
                      </div>
                      <h3 className="font-bold mb-1">{incident.description}</h3>
                      <p className="text-xs text-gray-600 mb-1">
                        {incident.location.address}
                      </p>
                      <p className="text-xs text-gray-500">
                        {mapMode === 'PREDICTIVE' ? 'Predicted: ' : ''}
                        {format(new Date(incident.timestamp), 'dd MMM, HH:mm')}
                      </p>
                    </div>
                  </Popup>
                  
                  {incident.severity === 'CRITICAL' && (
                    <Circle
                      center={[incident.location.lat, incident.location.lng]}
                      radius={150}
                      pathOptions={{
                        fillColor: getMarkerColor(incident),
                        fillOpacity: 0.1,
                        color: getMarkerColor(incident),
                        weight: 1,
                        opacity: 0.4
                      }}
                    />
                  )}
                </Marker>
              ))}
            </MapContainer>
          )}
        </div>

        <div className="p-3 bg-white border-t border-[#CBD5E1]">
          <div className="flex items-center justify-around text-xs">
            <div className="flex items-center gap-1">
              <div className="w-3 h-3 bg-[#059669] rounded-full"></div>
              <span className="text-[#64748B]">You</span>
            </div>
            {mapMode === 'LIVE' ? (
              <>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-[#DC2626] rounded-full"></div>
                  <span className="text-[#64748B]">CCTV</span>
                </div>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-[#D97706] rounded-full"></div>
                  <span className="text-[#64748B]">SOS</span>
                </div>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-[#2563EB] rounded-full"></div>
                  <span className="text-[#64748B]">Disaster</span>
                </div>
              </>
            ) : (
              <>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-[#0ea5e9] rounded-full"></div>
                  <span className="text-[#64748B]">Flood</span>
                </div>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-[#a16207] rounded-full"></div>
                  <span className="text-[#64748B]">Landslide</span>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </CitizenLayout>
  );
};

export default SafetyMap;
