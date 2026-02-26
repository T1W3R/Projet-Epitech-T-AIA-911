import { API_BASE_URL, SNCF_API_KEY } from "../config";

const SNCF_BASE = "https://api.sncf.com/v1";
const SNCF_COVERAGE = "sncf";

function sncfFetch(path, params = {}) {
  const search = new URLSearchParams(params).toString();
  const url = `${SNCF_BASE}${path}${search ? `?${search}` : ""}`;
  const credentials = btoa(`${SNCF_API_KEY}:`);
  return fetch(url, {
    headers: {
      Authorization: `Basic ${credentials}`,
    },
  });
}

/**
 * Vérifie si le nom du lieu contient le terme recherché comme mot entier.
 * Évite Lille -> Lillers, Paris -> Parisis, etc.
 */
function placeMatchesQuery(place, query) {
  const name = (place.name || place.label || "").toLowerCase();
  const q = (query || "").toLowerCase().trim();
  if (!q) return false;
  // Limites de mot: "lille" matche "Lille" ou "Lille Flandres" mais pas "Lillers"
  const escaped = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const regex = new RegExp("\\b" + escaped + "\\b", "i");
  return regex.test(name);
}

/**
 * Recherche un lieu (gare) via l'API SNCF.
 * Retourne l'ID du premier stop_area trouvé.
 * Préfère les correspondances exactes (ex: Lille vs Lillers).
 */
async function searchPlace(query) {
  const res = await sncfFetch(`/coverage/${SNCF_COVERAGE}/places`, {
    q: query,
  });
  if (!res.ok) throw new Error(`SNCF places: ${res.status}`);
  const data = await res.json();
  const places = data.places || [];

  const candidates = [
    ...places.filter((p) => p.embedded_type === "stop_area"),
    ...places.filter((p) => p.embedded_type === "stop_point"),
    ...places.filter((p) => p.embedded_type === "administrative_region"),
  ];

  // Préférer le lieu qui matche le terme recherché comme mot entier (Lille vs Lillers)
  const exactMatch = candidates.find((p) => placeMatchesQuery(p, query));
  const stopArea = exactMatch || candidates[0] || places[0];

  if (!stopArea) return null;
  return stopArea.id;
}

/**
 * Calcule les trajets entre deux lieux via l'API SNCF officielle.
 */
async function fetchSncfJourneys(fromId, toId, datetime = null) {
  const params = { from: fromId, to: toId };
  if (datetime) {
    params.datetime = datetime;
    params.datetime_represents = "departure";
  }
  const res = await sncfFetch(`/coverage/${SNCF_COVERAGE}/journeys`, params);
  if (!res.ok) throw new Error(`SNCF journeys: ${res.status}`);
  return res.json();
}

/**
 * Formate une date Navitia (YYYYMMDDTHHMMSS) en heure HH:MM.
 */
function formatNavitiaTime(datetimeStr) {
  if (!datetimeStr || datetimeStr.length < 12) return "??:??";
  const h = datetimeStr.substring(9, 11);
  const m = datetimeStr.substring(11, 13);
  return `${h}:${m}`;
}

/**
 * Transforme la réponse Navitia/SNCF en format compatible avec JourneyMap.
 */
function transformSncfJourneyToPath(sncfData, departureName, arrivalName) {
  const journeys = sncfData.journeys || [];
  if (journeys.length === 0) return null;

  const journey = journeys[0];

  // Extraire les horaires de tous les trajets (max 8)
  const journeysOptions = journeys.slice(0, 8).map((j) => {
    const duration = j.duration || 0;
    const totalMins = Math.round(duration / 60);
    const h = Math.floor(totalMins / 60);
    const m = totalMins % 60;
    return {
      departure_time: formatNavitiaTime(j.departure_date_time),
      arrival_time: formatNavitiaTime(j.arrival_date_time),
      duration_formatted: `${String(h).padStart(2, "0")}:${String(m).padStart(
        2,
        "0",
      )}`,
    };
  });
  const path = [];
  const segments = [];
  const seen = new Set();

  for (const section of journey.sections || []) {
    if (section.type !== "public_transport") continue;

    const from =
      section.from?.stop_point || section.from?.stop_area || section.from;
    const to = section.to?.stop_point || section.to?.stop_area || section.to;
    const stopTimes = section.stop_date_times || [];

    for (let i = 0; i < stopTimes.length; i++) {
      const st = stopTimes[i];
      const stopPoint = st.stop_point || st;
      const id = stopPoint.id || stopPoint.name || `stop-${i}`;
      if (seen.has(id)) continue;
      seen.add(id);

      const coord = stopPoint.coord || stopPoint;
      const lat = coord?.lat ?? stopPoint.lat;
      const lon = coord?.lon ?? stopPoint.lon;
      const name = stopPoint.name || stopPoint.label || stopPoint.id || id;

      path.push({
        station_id: id,
        station_name: name,
        lat: lat != null ? String(lat) : null,
        lon: lon != null ? String(lon) : null,
      });
    }

    if (from && to) {
      const duration = section.duration || 0;
      const mins = Math.round(duration / 60);
      const h = Math.floor(mins / 60);
      const m = mins % 60;
      segments.push({
        from: from.name || from.label || "?",
        to: to.name || to.label || "?",
        duration: mins,
        duration_formatted: `${String(h).padStart(2, "0")}:${String(m).padStart(
          2,
          "0",
        )}`,
      });
    }
  }

  const duration = journey.duration || 0;
  const totalMins = Math.round(duration / 60);
  const th = Math.floor(totalMins / 60);
  const tm = totalMins % 60;
  const totalDurationFormatted = `${String(th).padStart(2, "0")}:${String(
    tm,
  ).padStart(2, "0")}`;

  const depName = path[0]?.station_name || departureName;
  const arrName = path[path.length - 1]?.station_name || arrivalName;

  return {
    success: true,
    departure: depName,
    arrival: arrName,
    departure_station: depName,
    arrival_station: arrName,
    total_duration: totalMins,
    total_duration_formatted: totalDurationFormatted,
    number_of_stops: path.length,
    path,
    segments,
    journeysOptions,
  };
}

/**
 * Parse une phrase via /parse_trip et récupère le trajet via l'API SNCF officielle.
 * Ex: "Je veux aller à Paris depuis Valenciennes"
 */
export async function findPathFromNaturalLanguage(
  sentence,
  date = null,
  userLat = null,
  userLon = null,
) {
  // 1. Parser la phrase avec /parse_trip (backend)
  const parseBody = { sentence };
  if (userLat != null) parseBody.user_lat = userLat;
  if (userLon != null) parseBody.user_lon = userLon;

  const parseResponse = await fetch(`http://10.17.71.217:8000/parse_trip`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(parseBody),
  });

  if (!parseResponse.ok) {
    throw new Error(`Erreur API: ${parseResponse.status}`);
  }

  const { departure, arrival } = await parseResponse.json();

  if (!departure || !arrival) {
    const errors = [
      "Je ne peux vous aider dans cette demande. Cette phrase ne m'aide pas à identifier votre trajet.",
      "Cette formulation ne me permet pas de trouver votre trajet. Pouvez-vous préciser départ et arrivée ?",
      "Je n'ai pas saisi votre demande. Pouvez-vous reformuler en indiquant gare de départ et d'arrivée ?",
    ];
    return {
      success: false,
      error: errors[Math.floor(Math.random() * errors.length)],
      parsed: { departure, arrival },
    };
  }

  // 2. Rechercher les lieux via l'API SNCF
  let fromId, toId;
  try {
    fromId = await searchPlace(departure);
    toId = await searchPlace(arrival);
  } catch (err) {
    return {
      success: false,
      error: `Erreur recherche SNCF: ${err.message}`,
      parsed: { departure, arrival },
    };
  }

  if (!fromId || !toId) {
    const errors = [
      `La gare « ${departure} » ou « ${arrival} » n'est pas reconnue dans notre réseau.`,
      `Je ne trouve pas ces gares dans notre base. Pouvez-vous vérifier l'orthographe de « ${departure} » et « ${arrival} » ?`,
    ];
    return {
      success: false,
      error: errors[Math.floor(Math.random() * errors.length)],
      parsed: { departure, arrival },
    };
  }

  // 3. Récupérer les trajets via l'API SNCF
  let datetime = null;
  if (date) {
    const d = date.replace(/-/g, "");
    datetime = `${d}T120000`;
  }

  let sncfData;
  try {
    sncfData = await fetchSncfJourneys(fromId, toId, datetime);
  } catch (err) {
    return {
      success: false,
      error: `Erreur trajets SNCF: ${err.message}`,
      parsed: { departure, arrival },
    };
  }

  const result = transformSncfJourneyToPath(sncfData, departure, arrival);
  if (!result) {
    const errors = [
      "Aucune correspondance n'est disponible entre ces gares.",
      "Je ne trouve aucun trajet pour cette relation.",
    ];
    return {
      success: false,
      error: errors[Math.floor(Math.random() * errors.length)],
      parsed: { departure, arrival },
    };
  }

  result.parsed_sentence = {
    departure_extracted: departure,
    arrival_extracted: arrival,
  };

  return result;
}
