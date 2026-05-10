import Geolocation from '@react-native-community/geolocation';
import { PermissionsAndroid, Platform } from 'react-native';

const EMULATOR_DEFAULT_LAT = 37.4219983;
const EMULATOR_DEFAULT_LNG = -122.084;
const DEFAULT_LOCATION_TOLERANCE = 0.0007;

const isLikelyEmulatorDefaultLocation = (lat, lng) => {
  return (
    Math.abs(lat - EMULATOR_DEFAULT_LAT) <= DEFAULT_LOCATION_TOLERANCE &&
    Math.abs(lng - EMULATOR_DEFAULT_LNG) <= DEFAULT_LOCATION_TOLERANCE
  );
};

export const requestLocationPermission = async () => {
  if (Platform.OS === 'android') {
    try {
      const granted = await PermissionsAndroid.request(
        PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
        {
          title: 'Location Permission',
          message: 'SurakshaNet needs access to your location for emergency reporting',
          buttonNeutral: 'Ask Me Later',
          buttonNegative: 'Cancel',
          buttonPositive: 'OK',
        },
      );
      return granted === PermissionsAndroid.RESULTS.GRANTED;
    } catch (err) {
      console.warn(err);
      return false;
    }
  }
  return true;
};

export const getCurrentLocation = () => {
  return new Promise((resolve, reject) => {
    // Strategy: try high-accuracy first, then coarse, then watchPosition.
    const tryHighAccuracy = () => {
      return new Promise((res, rej) => {
        Geolocation.getCurrentPosition(
          (position) => res(position),
          (err) => rej(err),
          { enableHighAccuracy: true, timeout: 30000, maximumAge: 0 }
        );
      });
    };

    const tryCoarse = () => {
      return new Promise((res, rej) => {
        Geolocation.getCurrentPosition(
          (position) => res(position),
          (err) => rej(err),
          { enableHighAccuracy: false, timeout: 15000, maximumAge: 10000 }
        );
      });
    };

    const tryWatch = () => {
      return new Promise((res, rej) => {
        const watchId = Geolocation.watchPosition(
          (position) => {
            Geolocation.clearWatch(watchId);
            res(position);
          },
          (err) => {
            Geolocation.clearWatch(watchId);
            rej(err);
          },
          { enableHighAccuracy: false, distanceFilter: 0, interval: 5000, fastestInterval: 2000 }
        );

        // Safety timeout for watch
        setTimeout(() => {
          try {
            Geolocation.clearWatch(watchId);
          } catch (e) {}
          rej(new Error('watchPosition timed out'));
        }, 20000);
      });
    };

    (async () => {
      try {
        let position;
        try {
          position = await tryHighAccuracy();
        } catch (e1) {
          console.warn('High-accuracy location failed:', e1.message || e1);
          try {
            position = await tryCoarse();
          } catch (e2) {
            console.warn('Coarse location failed:', e2.message || e2);
            position = await tryWatch();
          }
        }

        const lat = position.coords.latitude;
        const lng = position.coords.longitude;

        if (position.coords.mocked || isLikelyEmulatorDefaultLocation(lat, lng)) {
          if (__DEV__) {
            console.warn('Emulator/default location detected; using fallback coords in dev.');
            resolve({
              lat,
              lng,
              accuracy: position.coords.accuracy,
              mocked: !!position.coords.mocked,
            });
            return;
          }

          reject(new Error('Detected mocked/default emulator location. Set emulator GPS or use a real device.'));
          return;
        }

        resolve({ lat, lng, accuracy: position.coords.accuracy });
      } catch (err) {
        console.warn('All location strategies failed:', err.message || err);
        if (__DEV__) {
          // In dev, fall back to emulator default coords rather than failing
          console.warn('Falling back to emulator default coordinates in dev mode.');
          resolve({ lat: EMULATOR_DEFAULT_LAT, lng: EMULATOR_DEFAULT_LNG, accuracy: 999, mocked: true });
          return;
        }
        reject(err);
      }
    })();
  });
};
