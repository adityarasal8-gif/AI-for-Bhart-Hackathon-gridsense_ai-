import { initializeApp, getApps } from 'firebase/app';
import { getAuth } from 'firebase/auth';
import { getFirestore, connectFirestoreEmulator } from 'firebase/firestore';

// ─── Firebase Config ─────────────────────────────────────────────────────────
// Fill in your Firebase project values in .env.local (see .env.example)
const firebaseConfig = {
  apiKey:            import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain:        import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId:         import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket:     import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId:             import.meta.env.VITE_FIREBASE_APP_ID,
};

// Check if all required config values are present
const isConfigValid = Object.values(firebaseConfig).every(value => value && String(value).trim() !== '');

// Avoid re-initialising during hot-reload
const app = isConfigValid && getApps().length === 0 ? initializeApp(firebaseConfig) : getApps()[0];

export const auth = isConfigValid ? getAuth(app) : null;

// Initialize Firestore with safer handling and optional emulator support
let _db = null as ReturnType<typeof getFirestore> | null;
if (isConfigValid) {
  try {
    _db = getFirestore(app);

    // Optional: connect to local emulator during development
    const useEmulator = import.meta.env.VITE_FIREBASE_USE_EMULATOR === 'true' || !!import.meta.env.VITE_FIREBASE_EMULATOR_HOST;
    if (useEmulator && _db) {
      const host = import.meta.env.VITE_FIREBASE_EMULATOR_HOST || 'localhost';
      const port = Number(import.meta.env.VITE_FIREBASE_EMULATOR_PORT || 8080);
      try {
        connectFirestoreEmulator(_db, host, port);
        // eslint-disable-next-line no-console
        console.info(`Connected Firestore emulator at ${host}:${port}`);
      } catch (emErr) {
        // eslint-disable-next-line no-console
        console.warn('Failed to connect Firestore emulator', emErr);
      }
    }
  } catch (err) {
    // eslint-disable-next-line no-console
    console.warn('Firestore initialization failed', err);
    _db = null;
  }
}

export const db = _db;
export default app;
