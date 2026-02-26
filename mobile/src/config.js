/**
 * Configuration de l'API backend.
 *
 * - Émulateur Android : 10.0.2.2 = localhost du PC
 * - Simulateur iOS : 127.0.0.1 ou localhost
 * - Appareil physique : IP de ton PC sur le WiFi (ipconfig → IPv4)
 */
import { Platform } from "react-native";

// À MODIFIER : IP de ton PC pour appareil physique (même WiFi que le téléphone)
const BACKEND_IP = "10.17.71.217";

const getApiBaseUrl = () => {
  if (__DEV__) {
    if (Platform.OS === "android") {
      return `http://10.0.2.2:8000`; // Émulateur Android : 10.0.2.2 = host
    }
    if (Platform.OS === "ios") {
      return "http://127.0.0.1:8000"; // Simulateur iOS
    }
    return `http://${BACKEND_IP}:8000`; // Web ou appareil physique
  }
  return `http://${BACKEND_IP}:8000`;
};

export const API_BASE_URL = getApiBaseUrl();

/** Clé API SNCF (Navitia) pour les trajets officiels */
export const SNCF_API_KEY = "bb8c6b16-007a-489c-997f-ede803bccd1b";
