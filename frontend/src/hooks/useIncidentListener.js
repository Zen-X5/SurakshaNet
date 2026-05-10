import { useEffect, useRef } from 'react';
import { useNotification } from '../contexts/NotificationContext';

export const useIncidentListener = (enabled = true) => {
  const { addNotification } = useNotification();
  const lastIncidentIdRef = useRef(null);

  useEffect(() => {
    if (!enabled) return;

    const pollIncidents = async () => {
      try {
        // Poll for recent incidents (last 10 seconds)
        const response = await fetch('/api/incidents?limit=5&sort=-createdAt');
        const data = await response.json();

        if (data.success && data.incidents && data.incidents.length > 0) {
          const latestIncident = data.incidents[0];
          const now = new Date();
          const incidentTime = new Date(latestIncident.createdAt);
          const timeDiff = now - incidentTime;

          // If incident created in last 5 seconds and we haven't seen it before
          if (timeDiff < 5000 && latestIncident._id !== lastIncidentIdRef.current) {
            lastIncidentIdRef.current = latestIncident._id;

            // Show popup based on incident type
            const message = `🚨 ${latestIncident.type} INCIDENT DETECTED at ${latestIncident.location?.address || 'Unknown location'}`;
            addNotification(message, 'incident', 2000); // 2 second popup
          }
        }
      } catch (err) {
        console.error('Polling error:', err);
      }
    };

    // Poll every 2 seconds
    const interval = setInterval(pollIncidents, 2000);

    return () => clearInterval(interval);
  }, [enabled, addNotification]);
};
