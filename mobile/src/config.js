/**
 * Configuration de l'API backend.
 *
 * - Émulateur Android : mettre BACKEND_IP = "10.0.2.2"
 * - Simulateur iOS : mettre BACKEND_IP = "127.0.0.1"
 * - Appareil physique / Web : IP du PC (ipconfig → IPv4, même WiFi)
 */
// À MODIFIER selon votre setup (émulateur: 10.0.2.2 | simulateur iOS: 127.0.0.1 | physique: IP du PC)
const BACKEND_IP = "10.17.71.217";

const getApiBaseUrl = () => {
  return `http://${BACKEND_IP}:8000`;
};

export const API_BASE_URL = getApiBaseUrl();

/** Clé API SNCF (Navitia) pour les trajets officiels */
export const SNCF_API_KEY = "bb8c6b16-007a-489c-997f-ede803bccd1b";
