from pymongo import MongoClient
import unicodedata
import re
import math
import random
import networkx as nx
from datetime import datetime, timedelta

client = MongoClient("mongodb://localhost:27017")
db = client["sncf"]

stops = db["stops"]
stop_times = db["stop_times"]
routes = db["routes"]
calendar_dates = db["calendar_dates"]
trips = db["trips"]

# Cache du graphe pour éviter de le reconstruire à chaque requête
_graph_cache = None
_graph_cache_date = None


def normalize_text(text: str) -> str:
    """Normalise un texte (minuscules, sans accents)"""
    if not text:
        return ""
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calcule la distance en km entre deux points GPS"""
    R = 6371  # Rayon de la Terre en km

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    return R * c


def get_nearest_station(lat: float, lon: float):
    """
    Trouve la gare la plus proche des coordonnées GPS données.
    Retourne la gare principale (location_type = 1) la plus proche.
    """
    try:
        # Récupérer toutes les gares principales (location_type = 1)
        all_stations = list(stops.find({
            "location_type": "1",
            "stop_lat": {"$exists": True},
            "stop_lon": {"$exists": True}
        }))

        if not all_stations:
            # Fallback: prendre tous les arrêts
            all_stations = list(stops.find({
                "stop_lat": {"$exists": True},
                "stop_lon": {"$exists": True}
            }))

        nearest = None
        min_distance = float('inf')

        for station in all_stations:
            try:
                station_lat = float(station.get("stop_lat", 0))
                station_lon = float(station.get("stop_lon", 0))

                distance = haversine_distance(lat, lon, station_lat, station_lon)

                if distance < min_distance:
                    min_distance = distance
                    nearest = station
            except (ValueError, TypeError):
                continue

        return nearest
    except Exception as e:
        print(f"Erreur get_nearest_station: {e}")
        return None


def _city_matches_station(city: str, stop_name: str) -> bool:
    """
    Vérifie si une ville correspond à un nom de gare.
    Utilise les limites de mot pour éviter Lille -> Lillers, Paris -> Parisis, etc.
    """
    if not city or not stop_name:
        return False
    # Match mot entier: "lille" matche "Lille" mais pas "Lillers"
    pattern = r"(?<!\w)" + re.escape(city) + r"(?!\w)"
    return bool(re.search(pattern, stop_name, re.IGNORECASE))


# Alias: "gare de lyon" = Paris Gare de Lyon (la gare parisienne), "lyon" seul = Lyon (ville)
# Important: "lyon" seul (ex: "à Lyon") = Lyon ville. "gare de lyon" = Paris.
STATION_ALIASES = {
    "gare de lyon": "Paris Gare de Lyon",
    "gare lyon": "Paris Gare de Lyon",
    "ville de lyon": "Lyon Part-Dieu",
    "lyon ville": "Lyon Part-Dieu",
    "lyon": "Lyon Part-Dieu",  # Lyon seul = ville de Lyon (évite confusion avec Paris Gare de Lyon)
}

# Villes avec plusieurs gares : préférer la gare principale (nom partiel à chercher)
CITY_PREFERRED_STATION = {
    "lyon": "Part-Dieu",  # Lyon Part-Dieu > Lyon Perrache, Lyon-Saint-Exupéry
    "paris": None,  # Pas de préférence unique pour Paris
}


def _resolve_station_query(query: str) -> str:
    """Résout les alias (gare de lyon, ville de lyon, etc.) vers le nom de gare cible."""
    normalized = normalize_text(query).strip()
    return STATION_ALIASES.get(normalized, query)


def _pick_preferred_station(matches: list, city_key: str):
    """
    Quand plusieurs gares matchent (ex: Lyon Part-Dieu, Lyon Perrache),
    retourne la gare préférée selon CITY_PREFERRED_STATION.
    """
    preferred = CITY_PREFERRED_STATION.get(city_key)
    if not preferred or not matches:
        return matches[0] if matches else None

    for s in matches:
        if preferred.lower() in normalize_text(s.get("stop_name", "")):
            return s
    return matches[0]


def get_nearest_station_from_city(city_name: str):
    """
    Trouve la gare la plus proche d'une ville donnée.
    Recherche par nom de ville dans les gares.
    Gère Lyon (ville vs gare de Lyon/Paris), Lille vs Lillers, etc.
    """
    try:
        # Résoudre les alias : "gare de lyon" -> Paris, "ville de lyon" -> Lyon Part-Dieu
        resolved = _resolve_station_query(city_name)
        normalized_city = normalize_text(resolved)

        # 1. Recherche exacte par nom de gare (pour les alias)
        if resolved != city_name:
            exact_regex = re.compile(r"^" + re.escape(normalized_city) + r"$", re.IGNORECASE)
            station = stops.find_one({
                "stop_name": {"$regex": exact_regex},
                "location_type": "1"
            })
            if station:
                return station
            # Fallback: recherche partielle
            for s in stops.find({"location_type": "1"}):
                if normalized_city in normalize_text(s.get("stop_name", "")):
                    return s

        # 2. Recherche avec limites de mot (évite Lille -> Lillers)
        word_boundary_regex = re.compile(
            r"(?<!\w)" + re.escape(normalized_city) + r"(?!\w)",
            re.IGNORECASE
        )

        all_matches = list(stops.find({
            "stop_name": word_boundary_regex,
            "location_type": "1"
        }))

        if all_matches:
            city_key = normalized_city.split()[0] if normalized_city else normalized_city
            return _pick_preferred_station(all_matches, city_key)

        # Sinon chercher dans tous les arrêts
        all_matches = list(stops.find({"stop_name": word_boundary_regex}))
        if all_matches:
            city_key = normalized_city.split()[0] if normalized_city else normalized_city
            return _pick_preferred_station(all_matches, city_key)

        # 3. Recherche manuelle avec limites de mot
        all_stations = list(stops.find({"location_type": "1"}))
        matches = [s for s in all_stations
                   if _city_matches_station(normalized_city, s.get("stop_name", ""))]
        if matches:
            city_key = normalized_city.split()[0] if normalized_city else normalized_city
            return _pick_preferred_station(matches, city_key)

        # 4. Dernière tentative: tous les stops
        all_stops = list(stops.find({}))
        matches = [s for s in all_stops
                   if _city_matches_station(normalized_city, s.get("stop_name", ""))]
        if matches:
            city_key = normalized_city.split()[0] if normalized_city else normalized_city
            return _pick_preferred_station(matches, city_key)

        return None
    except Exception as e:
        print(f"Erreur get_nearest_station_from_city: {e}")
        return None


def get_station_by_id(stop_id: str):
    """Récupère une gare par son ID"""
    try:
        return stops.find_one({"stop_id": stop_id})
    except Exception as e:
        print(f"Erreur get_station_by_id: {e}")
        return None


def get_trips_from_station(stop_id: str, date: str = None):
    """
    Récupère les trajets passant par une gare donnée.
    date au format YYYYMMDD
    """
    try:
        # Trouver les stop_times pour cette gare
        times = list(stop_times.find({"stop_id": stop_id}))

        trip_ids = [t["trip_id"] for t in times]

        if date:
            # Filtrer par date via calendar_dates
            valid_services = list(calendar_dates.find({
                "date": date,
                "exception_type": "1"
            }))
            valid_service_ids = [s["service_id"] for s in valid_services]

            valid_trips = list(trips.find({
                "trip_id": {"$in": trip_ids},
                "service_id": {"$in": valid_service_ids}
            }))
            return valid_trips

        return list(trips.find({"trip_id": {"$in": trip_ids}}))
    except Exception as e:
        print(f"Erreur get_trips_from_station: {e}")
        return []


# ============== FONCTIONS GRAPHE TRAJET (style Waze) ==============

def time_to_minutes(time_str: str) -> int:
    """Convertit une heure GTFS (HH:MM:SS) en minutes depuis minuit"""
    if not time_str:
        return 0
    try:
        parts = time_str.split(":")
        hours = int(parts[0])
        minutes = int(parts[1])
        # GTFS peut avoir des heures > 24 pour les trains de nuit
        return hours * 60 + minutes
    except (ValueError, IndexError):
        return 0


def minutes_to_time(minutes: int) -> str:
    """Convertit des minutes en format HH:MM"""
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours:02d}:{mins:02d}"


def get_parent_station(stop_id: str) -> str:
    """
    Récupère la gare principale (StopArea) d'un arrêt.
    Si l'arrêt est déjà une gare principale, retourne son ID.
    """
    try:
        stop = stops.find_one({"stop_id": stop_id})
        if not stop:
            return stop_id

        # Si c'est une gare principale (location_type = 1), retourner son ID
        if stop.get("location_type") == "1":
            return stop_id

        # Sinon retourner le parent_station
        parent = stop.get("parent_station")
        if parent:
            return parent

        return stop_id
    except Exception as e:
        print(f"Erreur get_parent_station: {e}")
        return stop_id


def get_valid_service_ids(date: str) -> set:
    """
    Récupère les service_id valides pour une date donnée.
    date au format YYYYMMDD
    """
    try:
        valid_services = calendar_dates.find({
            "date": date,
            "exception_type": "1"
        })
        return set(s["service_id"] for s in valid_services)
    except Exception as e:
        print(f"Erreur get_valid_service_ids: {e}")
        return set()


def build_train_graph(date: str = None):
    """
    Construit le graphe ferroviaire à partir des données GTFS.

    Noeuds: gares (stop_id des StopArea, location_type=1)
    Arêtes: connexions directes entre gares avec durée du trajet

    Le graphe est mis en cache pour éviter de le reconstruire.
    """
    global _graph_cache, _graph_cache_date

    # Utiliser le cache si disponible et même date
    if _graph_cache is not None and _graph_cache_date == date:
        return _graph_cache

    print(f"🚂 Construction du graphe ferroviaire pour la date {date}...")

    G = nx.DiGraph()

    try:
        # Récupérer les services valides pour la date
        valid_service_ids = None
        if date:
            valid_service_ids = get_valid_service_ids(date)
            if not valid_service_ids:
                print(f"⚠️ Aucun service trouvé pour la date {date}")

        # Récupérer tous les trips (filtrer par service_id si date fournie)
        if valid_service_ids:
            all_trips = list(trips.find({"service_id": {"$in": list(valid_service_ids)}}))
        else:
            all_trips = list(trips.find({}))

        print(f"📊 {len(all_trips)} trajets trouvés")

        trip_ids = [t["trip_id"] for t in all_trips]

        # Construire un dictionnaire trip_id -> route_id pour info
        trip_to_route = {t["trip_id"]: t.get("route_id", "") for t in all_trips}

        # Récupérer tous les stop_times pour ces trips, triés par trip et séquence
        all_stop_times = list(stop_times.find(
            {"trip_id": {"$in": trip_ids}}
        ).sort([("trip_id", 1), ("stop_sequence", 1)]))

        print(f"📊 {len(all_stop_times)} arrêts trouvés")

        # Grouper les stop_times par trip_id
        trip_stops = {}
        for st in all_stop_times:
            tid = st["trip_id"]
            if tid not in trip_stops:
                trip_stops[tid] = []
            trip_stops[tid].append(st)

        # Créer un cache des informations de gares
        station_info = {}
        all_stops_list = list(stops.find({}))
        for s in all_stops_list:
            station_info[s["stop_id"]] = {
                "name": s.get("stop_name", ""),
                "lat": s.get("stop_lat"),
                "lon": s.get("stop_lon"),
                "location_type": s.get("location_type", "0"),
                "parent_station": s.get("parent_station", "")
            }

        # Construire les arêtes du graphe
        edges_added = 0
        for trip_id, stops_list in trip_stops.items():
            # Trier par stop_sequence
            stops_list.sort(key=lambda x: int(x.get("stop_sequence", 0)))

            # Créer les arêtes entre arrêts consécutifs
            for i in range(len(stops_list) - 1):
                current = stops_list[i]
                next_stop = stops_list[i + 1]

                # Récupérer les gares parentes (StopArea)
                current_stop_id = current["stop_id"]
                next_stop_id = next_stop["stop_id"]

                # Utiliser la gare parente si disponible
                current_info = station_info.get(current_stop_id, {})
                next_info = station_info.get(next_stop_id, {})

                current_station = current_info.get("parent_station") or current_stop_id
                next_station = next_info.get("parent_station") or next_stop_id

                # Ne pas créer d'arête vers soi-même
                if current_station == next_station:
                    continue

                # Calculer la durée du trajet en minutes
                departure_time = time_to_minutes(current.get("departure_time", ""))
                arrival_time = time_to_minutes(next_stop.get("arrival_time", ""))

                # Gérer les passages à minuit
                duration = arrival_time - departure_time
                if duration < 0:
                    duration += 24 * 60  # Ajouter 24h

                # Durée minimum de 1 minute
                if duration <= 0:
                    duration = 1

                # Ajouter les noeuds avec leurs informations
                current_station_info = station_info.get(current_station, current_info)
                next_station_info = station_info.get(next_station, next_info)

                if not G.has_node(current_station):
                    G.add_node(current_station,
                               name=current_station_info.get("name", current_station),
                               lat=current_station_info.get("lat"),
                               lon=current_station_info.get("lon"))

                if not G.has_node(next_station):
                    G.add_node(next_station,
                               name=next_station_info.get("name", next_station),
                               lat=next_station_info.get("lat"),
                               lon=next_station_info.get("lon"))

                # Ajouter ou mettre à jour l'arête (garder la plus rapide)
                route_id = trip_to_route.get(trip_id, "")

                if G.has_edge(current_station, next_station):
                    # Garder la connexion la plus rapide
                    existing_duration = G[current_station][next_station]["duration"]
                    if duration < existing_duration:
                        G[current_station][next_station]["duration"] = duration
                        G[current_station][next_station]["route_id"] = route_id
                else:
                    G.add_edge(current_station, next_station,
                               duration=duration,
                               route_id=route_id)
                    edges_added += 1

        print(f"✅ Graphe construit: {G.number_of_nodes()} gares, {G.number_of_edges()} connexions")

        # Mettre en cache
        _graph_cache = G
        _graph_cache_date = date

        return G

    except Exception as e:
        print(f"❌ Erreur build_train_graph: {e}")
        import traceback
        traceback.print_exc()
        return nx.DiGraph()


def station_exists_for_city(city_or_name: str) -> bool:
    """
    Vérifie si une gare existe pour cette ville.
    Utilisé pour la reconnaissance des villes dans le parser.
    """
    return find_station_id(city_or_name) is not None


def find_station_id(city_or_name: str) -> str:
    """
    Trouve l'ID de la gare à partir d'un nom de ville ou de gare.
    Gère Lyon (ville vs gare de Lyon/Paris), Lille vs Lillers, etc.
    """
    # Résoudre les alias : "gare de lyon" -> Paris, "ville de lyon" -> Lyon Part-Dieu
    resolved = _resolve_station_query(city_or_name)
    normalized = normalize_text(resolved)

    # Recherche exacte pour les alias
    if resolved != city_or_name:
        for s in stops.find({"location_type": "1"}):
            if normalized in normalize_text(s.get("stop_name", "")):
                return s["stop_id"]

    # Recherche avec limites de mot (évite Lille -> Lillers)
    word_boundary_regex = re.compile(
        r"(?<!\w)" + re.escape(normalized) + r"(?!\w)",
        re.IGNORECASE
    )

    all_matches = list(stops.find({
        "stop_name": word_boundary_regex,
        "location_type": "1"
    }))

    if all_matches:
        station = _pick_preferred_station(all_matches, normalized.split()[0] if normalized else normalized)
        return station["stop_id"] if station else None

    # Recherche manuelle dans les gares principales
    all_stations = list(stops.find({"location_type": "1"}))
    matches = [s for s in all_stations
               if _city_matches_station(normalized, s.get("stop_name", ""))]
    if matches:
        station = _pick_preferred_station(matches, normalized.split()[0] if normalized else normalized)
        return station["stop_id"] if station else None

    # Recherche dans les arrêts et retourner le parent
    all_stops = list(stops.find({}))
    for s in all_stops:
        stop_name = normalize_text(s.get("stop_name", ""))
        if _city_matches_station(normalized, stop_name):
            parent = s.get("parent_station")
            if parent:
                return parent
            return s["stop_id"]

    return None


def find_shortest_path(departure_city: str, arrival_city: str, date: str = None):
    """
    Trouve le trajet le plus rapide entre deux villes/gares.

    Retourne:
    {
        "success": True/False,
        "total_duration": durée en minutes,
        "total_duration_formatted": "HH:MM",
        "path": [
            {
                "station_id": "...",
                "station_name": "...",
                "lat": ...,
                "lon": ...
            },
            ...
        ],
        "segments": [
            {
                "from": "Gare A",
                "to": "Gare B",
                "duration": 45,
                "duration_formatted": "00:45"
            },
            ...
        ]
    }
    """
    try:
        # Construire le graphe
        G = build_train_graph(date)

        if G.number_of_nodes() == 0:
            errors = [
                "Le service de recherche de trajets est temporairement indisponible. Réessayez dans quelques instants.",
                "Nous rencontrons des difficultés techniques. Je ne peux pas traiter votre demande pour le moment.",
            ]
            return {"success": False, "error": random.choice(errors)}

        # Trouver les IDs des gares
        departure_id = find_station_id(departure_city)
        arrival_id = find_station_id(arrival_city)

        if not departure_id:
            errors = [
                f"La gare de départ « {departure_city} » n'est pas reconnue dans notre réseau.",
                f"Je ne trouve pas la gare « {departure_city} » dans notre base. Pouvez-vous vérifier l'orthographe ?",
            ]
            return {"success": False, "error": random.choice(errors)}

        if not arrival_id:
            errors = [
                f"La gare d'arrivée « {arrival_city} » n'est pas reconnue dans notre réseau.",
                f"Je ne trouve pas la gare « {arrival_city} » dans notre base. Pouvez-vous vérifier l'orthographe ?",
            ]
            return {"success": False, "error": random.choice(errors)}

        # Vérifier que les gares sont dans le graphe
        if departure_id not in G:
            errors = [
                f"La gare « {departure_city} » n'est pas desservie par notre réseau.",
                f"Cette gare « {departure_city} » n'est pas connectée à nos services.",
            ]
            return {"success": False, "error": random.choice(errors)}

        if arrival_id not in G:
            errors = [
                f"La gare « {arrival_city} » n'est pas desservie par notre réseau.",
                f"Cette gare « {arrival_city} » n'est pas connectée à nos services.",
            ]
            return {"success": False, "error": random.choice(errors)}

        # Trouver le chemin le plus court (Dijkstra)
        try:
            path = nx.dijkstra_path(G, departure_id, arrival_id, weight="duration")
            total_duration = nx.dijkstra_path_length(G, departure_id, arrival_id, weight="duration")
        except nx.NetworkXNoPath:
            errors = [
                f"Aucune correspondance n'est disponible entre « {departure_city} » et « {arrival_city} ».",
                f"Je ne trouve aucun trajet pour cette relation. Les gares « {departure_city} » et « {arrival_city} » ne sont peut-être pas reliées.",
            ]
            return {"success": False, "error": random.choice(errors)}

        # Construire le résultat détaillé
        path_details = []
        segments = []

        for i, station_id in enumerate(path):
            node_data = G.nodes[station_id]
            path_details.append({
                "station_id": station_id,
                "station_name": node_data.get("name", station_id),
                "lat": node_data.get("lat"),
                "lon": node_data.get("lon"),
                "order": i + 1
            })

            # Ajouter le segment
            if i < len(path) - 1:
                next_station = path[i + 1]
                edge_data = G[station_id][next_station]
                segment_duration = edge_data.get("duration", 0)

                segments.append({
                    "from": node_data.get("name", station_id),
                    "from_id": station_id,
                    "to": G.nodes[next_station].get("name", next_station),
                    "to_id": next_station,
                    "duration": segment_duration,
                    "duration_formatted": minutes_to_time(segment_duration),
                    "route_id": edge_data.get("route_id", "")
                })

        return {
            "success": True,
            "departure": departure_city,
            "arrival": arrival_city,
            "departure_station": path_details[0]["station_name"],
            "arrival_station": path_details[-1]["station_name"],
            "total_duration": total_duration,
            "total_duration_formatted": minutes_to_time(total_duration),
            "number_of_stops": len(path),
            "path": path_details,
            "segments": segments
        }

    except Exception as e:
        print(f"❌ Erreur find_shortest_path: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e)
        }


def find_all_paths(departure_city: str, arrival_city: str, date: str = None, max_paths: int = 5):
    """
    Trouve plusieurs trajets possibles entre deux villes (alternatives).
    Utilise l'algorithme de Yen pour les k plus courts chemins.
    """
    try:
        G = build_train_graph(date)

        departure_id = find_station_id(departure_city)
        arrival_id = find_station_id(arrival_city)

        if not departure_id or not arrival_id:
            errors = [
                "Les gares indiquées ne sont pas reconnues dans notre réseau.",
                "Je ne trouve pas ces gares dans notre base. Pouvez-vous vérifier les noms ?",
            ]
            return {"success": False, "error": random.choice(errors)}

        if departure_id not in G or arrival_id not in G:
            errors = [
                "Les gares indiquées ne sont pas desservies par notre réseau.",
                "Ces gares ne sont pas connectées à nos services.",
            ]
            return {"success": False, "error": random.choice(errors)}

        # Trouver les k plus courts chemins
        try:
            paths = list(nx.shortest_simple_paths(G, departure_id, arrival_id, weight="duration"))
            paths = paths[:max_paths]  # Limiter le nombre de résultats
        except nx.NetworkXNoPath:
            errors = [
                "Aucune correspondance n'est disponible pour ce trajet.",
                "Je ne trouve aucun trajet pour cette relation.",
            ]
            return {"success": False, "error": random.choice(errors)}

        results = []
        for idx, path in enumerate(paths):
            # Calculer la durée totale
            total_duration = sum(
                G[path[i]][path[i+1]]["duration"]
                for i in range(len(path) - 1)
            )

            path_details = []
            for station_id in path:
                node_data = G.nodes[station_id]
                path_details.append({
                    "station_id": station_id,
                    "station_name": node_data.get("name", station_id)
                })

            results.append({
                "rank": idx + 1,
                "total_duration": total_duration,
                "total_duration_formatted": minutes_to_time(total_duration),
                "number_of_stops": len(path),
                "path": path_details
            })

        return {
            "success": True,
            "departure": departure_city,
            "arrival": arrival_city,
            "alternatives": results
        }

    except Exception as e:
        print(f"❌ Erreur find_all_paths: {e}")
        return {
            "success": False,
            "error": str(e)
        }


def get_graph_stats():
    """Retourne des statistiques sur le graphe ferroviaire"""
    try:
        G = build_train_graph()

        return {
            "total_stations": G.number_of_nodes(),
            "total_connections": G.number_of_edges(),
            "is_connected": nx.is_weakly_connected(G) if G.number_of_nodes() > 0 else False,
            "cache_date": _graph_cache_date
        }
    except Exception as e:
        return {"error": str(e)}
