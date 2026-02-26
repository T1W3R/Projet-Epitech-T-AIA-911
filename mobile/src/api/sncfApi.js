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
 * Évite Lyon → Paris Gare de Lyon (préfère Lyon Part-Dieu).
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

  // Disambiguation: "lyon" seul = ville de Lyon, pas Paris Gare de Lyon
  const qNorm = (query || "").toLowerCase().trim();
  const excludeParisGareDeLyon =
    qNorm === "lyon"
      ? (p) => {
          const n = (p.name || p.label || "").toLowerCase();
          return n.includes("paris") && n.includes("lyon");
        }
      : () => false;

  const filtered = candidates.filter((p) => !excludeParisGareDeLyon(p));
  const toSearch = filtered.length ? filtered : candidates;

  // Préférer Lyon Part-Dieu quand on cherche "lyon"
  const lyonPartDieu =
    qNorm === "lyon"
      ? toSearch.find((p) => {
          const n = (p.name || p.label || "").toLowerCase();
          return n.includes("part-dieu") && n.includes("lyon");
        })
      : null;

  // Sinon préférer le lieu qui matche le terme comme mot entier
  const exactMatch = toSearch.find((p) => placeMatchesQuery(p, query));
  const stopArea = lyonPartDieu || exactMatch || toSearch[0] || candidates[0] || places[0];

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
 * Fusionne plusieurs résultats de trajets en un seul (pour trajets avec étapes).
 */
function mergeChainedJourneys(legResults, departureName, arrivalName) {
  const mergedPath = [];
  const mergedSegments = [];
  const mergedJourneysOptions = [];

  for (let i = 0; i < legResults.length; i++) {
    const leg = legResults[i];
    if (!leg || !leg.path || leg.path.length === 0) return null;

    // Path: pour les legs suivants, sauter la 1ère station (jonction = dernière du leg précédent)
    const startIdx = i > 0 ? 1 : 0;
    for (let j = startIdx; j < leg.path.length; j++) {
      const p = leg.path[j];
      mergedPath.push(p);
    }

    // Segments
    if (leg.segments) {
      mergedSegments.push(...leg.segments);
    }

    // Options: on garde celles du premier leg (heure de départ)
    if (i === 0 && leg.journeysOptions?.length) {
      mergedJourneysOptions.push(...leg.journeysOptions.slice(0, 8));
    }
  }

  // Durée totale = somme de tous les legs
  const totalMins = legResults.reduce((s, l) => s + (l.total_duration || 0), 0);
  const th = Math.floor(totalMins / 60);
  const tm = totalMins % 60;
  const totalDurationFormatted = `${String(th).padStart(2, "0")}:${String(
    tm,
  ).padStart(2, "0")}`;

  // Mettre à jour duration_formatted dans les options (durée totale du trajet)
  const finalOptions = mergedJourneysOptions.map((opt) => ({
    ...opt,
    duration_formatted: totalDurationFormatted,
  }));

  return {
    success: true,
    departure: mergedPath[0]?.station_name || departureName,
    arrival: mergedPath[mergedPath.length - 1]?.station_name || arrivalName,
    departure_station: mergedPath[0]?.station_name || departureName,
    arrival_station:
      mergedPath[mergedPath.length - 1]?.station_name || arrivalName,
    total_duration: totalMins,
    total_duration_formatted: totalDurationFormatted,
    number_of_stops: mergedPath.length,
    path: mergedPath,
    segments: mergedSegments,
    journeysOptions: finalOptions,
  };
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

  const parseResponse = await fetch(`${API_BASE_URL}/parse_trip`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(parseBody),
  });

  if (!parseResponse.ok) {
    throw new Error(`Erreur API: ${parseResponse.status}`);
  }

  const parseData = await parseResponse.json();
  const { departure, arrival, via = [] } = parseData;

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

  // 2. Construire les legs (départ → étape1, étape1 → étape2, étape2 → arrivée)
  const viaList = Array.isArray(via) ? via : [];
  const waypoints = [departure, ...viaList, arrival];

  // 3. Rechercher les IDs de tous les lieux
  const placeIds = {};
  try {
    for (const wp of waypoints) {
      if (!placeIds[wp]) {
        const id = await searchPlace(wp);
        if (!id) {
          return {
            success: false,
            error: `La gare « ${wp} » n'est pas reconnue dans notre réseau.`,
            parsed: { departure, arrival, via: viaList },
          };
        }
        placeIds[wp] = id;
      }
    }
  } catch (err) {
    return {
      success: false,
      error: `Erreur recherche SNCF: ${err.message}`,
      parsed: { departure, arrival, via: viaList },
    };
  }

  let datetime = null;
  if (date) {
    const d = date.replace(/-/g, "");
    datetime = `${d}T120000`;
  }

  // 4. Requêtes SNCF en chaîne : dep→via1, via1→via2, ..., viaN→arr
  const legResults = [];
  for (let i = 0; i < waypoints.length - 1; i++) {
    const fromName = waypoints[i];
    const toName = waypoints[i + 1];
    const fromId = placeIds[fromName];
    const toId = placeIds[toName];

    try {
      const sncfData = await fetchSncfJourneys(fromId, toId, datetime);
      const legResult = transformSncfJourneyToPath(sncfData, fromName, toName);
      if (!legResult) {
        return {
          success: false,
          error: `Aucun trajet entre « ${fromName} » et « ${toName} ».`,
          parsed: { departure, arrival, via: viaList },
        };
      }
      legResults.push(legResult);
    } catch (err) {
      return {
        success: false,
        error: `Erreur trajet ${fromName} → ${toName}: ${err.message}`,
        parsed: { departure, arrival, via: viaList },
      };
    }
  }

  // 5. Fusionner les résultats ou utiliser le seul leg
  let result;
  if (legResults.length === 1) {
    result = legResults[0];
  } else {
    result = mergeChainedJourneys(legResults, departure, arrival);
    if (!result) {
      return {
        success: false,
        error: "Impossible de fusionner les trajets.",
        parsed: { departure, arrival, via: viaList },
      };
    }
  }

  result.parsed_sentence = {
    departure_extracted: departure,
    arrival_extracted: arrival,
    via: Array.isArray(via) ? via : [],
  };
  result.via = Array.isArray(via) ? via : [];

  return result;
}
