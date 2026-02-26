import * as FileSystem from "expo-file-system/legacy";
import { API_BASE_URL } from "../config";

const CSV_TIMEOUT_MS = 120000; // 2 min - CamemBERT peut être lent sur plusieurs lignes

/**
 * Lit le fichier CSV et envoie son contenu au backend pour analyse.
 * Utilise JSON au lieu de FormData (évite "Network request failed" sur Android).
 * Chaque ligne est parsée et retourne :
 * - {depart} - {arrivée}
 * - {depart} - {etapes} - {arrivée}
 * - Invalide
 */
export async function analyzeCsvFile(fileUri) {
  const content = await FileSystem.readAsStringAsync(fileUri);

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), CSV_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_BASE_URL}/analyze_csv_text`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(errText || `Erreur API: ${res.status}`);
    }

    return res.json();
  } catch (err) {
    clearTimeout(timeoutId);
    if (err.name === "AbortError") {
      throw new Error("Délai dépassé. Le fichier est peut-être trop long.");
    }
    throw err;
  }
}
