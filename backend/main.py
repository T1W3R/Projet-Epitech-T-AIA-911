import csv
import io
from fastapi import FastAPI, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
import random
from backend.nlp.parser import (
    parse_trip,
    parse_trip_ai,
    parse_trip_with_stations,
    parse_trip_with_stations_ai,
    extract_commune,
    extract_commune_ai,
    get_ner_pipeline  # Pré-chargement du modèle
)
from backend import database

app = FastAPI(
    title="SNCF NLP API",
    description="API de traitement du langage naturel pour les trajets SNCF avec CamemBERT",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TripRequest(BaseModel):
    sentence: str
    user_lat: Optional[float] = None
    user_lon: Optional[float] = None


class TripResponse(BaseModel):
    departure: Optional[str] = None
    arrival: Optional[str] = None
    via: List[str] = Field(default_factory=list)


class StationTripResponse(BaseModel):
    departure_city: Optional[str] = None
    departure_station: Optional[dict] = None
    arrival_city: Optional[str] = None
    arrival_station: Optional[dict] = None


@app.on_event("startup")
async def startup_event():
    """Pré-charge le modèle CamemBERT au démarrage de l'API"""
    print("🚀 Chargement du modèle CamemBERT NER...")
    get_ner_pipeline()
    print("✅ Modèle CamemBERT chargé avec succès!")


@app.get("/")
def root():
    return {"message": "API SNCF NLP - Utilisez /docs pour voir la documentation"}


# ========== ENDPOINTS CLASSIQUES (règles) ==========

@app.post("/parse_trip", response_model=TripResponse)
def api_parse_trip(request: TripRequest):
    """
    Parse un trajet avec méthode classique (règles regex).
    Extrait départ et arrivée d'une phrase.
    """
    result = parse_trip(request.sentence)
    return TripResponse(**result)


@app.post("/parse_trip_with_stations")
def api_parse_trip_with_stations(request: TripRequest):
    """
    Parse un trajet avec méthode classique + recherche gares.
    Retourne les villes et les gares correspondantes.
    """
    result = parse_trip_with_stations(
        request.sentence,
        user_lat=request.user_lat,
        user_lon=request.user_lon
    )
    return result


@app.get("/extract_cities")
def api_extract_cities(sentence: str = Query(..., description="Phrase à analyser")):
    """
    Extrait les villes d'une phrase avec méthode classique.
    """
    cities = extract_commune(sentence)
    return {"cities": cities}


# ========== ENDPOINTS IA (CamemBERT) ==========

@app.post("/ai/parse_trip", response_model=TripResponse)
def api_parse_trip_ai(request: TripRequest):
    """
    🤖 Parse un trajet avec CamemBERT (IA).
    Utilise le modèle NER pour détecter les villes.
    Fallback automatique vers règles si IA échoue.
    """
    result = parse_trip_ai(request.sentence)
    return TripResponse(**result)


@app.post("/ai/parse_trip_with_stations")
def api_parse_trip_with_stations_ai(request: TripRequest):
    """
    🤖 Parse un trajet avec CamemBERT + recherche gares.
    Recommandé pour les meilleures performances.
    """
    result = parse_trip_with_stations_ai(
        request.sentence,
        user_lat=request.user_lat,
        user_lon=request.user_lon
    )
    return result


@app.get("/ai/extract_cities")
def api_extract_cities_ai(sentence: str = Query(..., description="Phrase à analyser")):
    """
    🤖 Extrait les villes avec CamemBERT NER.
    Plus intelligent que la méthode classique.
    """
    cities = extract_commune_ai(sentence)
    return {"cities": cities, "method": "camembert-ner"}


# ========== ENDPOINT ANALYSE CSV ==========

def _format_csv_result(departure: Optional[str], arrival: Optional[str], via: List[str]) -> str:
    """
    Formate le résultat selon les 3 types de sortie :
    1. {depart} - {arrivée}
    2. {depart} - {etapes} - {arrivée}
    3. Invalide
    """
    if not departure or not arrival:
        return "Invalide"
    if not via:
        return f"{departure} - {arrival}"
    etapes = " - ".join(via)
    return f"{departure} - {etapes} - {arrival}"


@app.post("/analyze_csv")
async def api_analyze_csv(file: UploadFile = File(..., description="Fichier CSV contenant une phrase par ligne")):
    """
    📄 Analyse un fichier CSV contenant plusieurs phrases (une par ligne).
    Chaque phrase est parsée et retourne :
    - {depart} - {arrivée} (trajet simple)
    - {depart} - {etapes} - {arrivée} (trajet avec étapes)
    - Invalide (phrase non reconnue)
    """
    if not file.filename or not file.filename.lower().endswith(".csv"):
        return {"error": "Fichier CSV requis", "results": []}

    content = await file.read()
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = content.decode("latin-1")
        except UnicodeDecodeError:
            return {"error": "Encodage du fichier non supporté (UTF-8 ou Latin-1 requis)", "results": []}

    reader = csv.reader(io.StringIO(text))
    results = []

    for row_num, row in enumerate(reader, start=1):
        # Une phrase par ligne (première colonne du CSV)
        phrase = (row[0] if row else "").strip()
        if not phrase:
            results.append({"line": row_num, "phrase": "", "output": "Invalide"})
            continue

        trip = parse_trip_ai(phrase)
        departure = trip.get("departure")
        arrival = trip.get("arrival")
        via = trip.get("via") or []

        output = _format_csv_result(departure, arrival, via)
        results.append({
            "line": row_num,
            "phrase": phrase,
            "output": output,
        })

    return {"results": results, "total": len(results)}


class CsvContentRequest(BaseModel):
    """Contenu CSV envoyé en JSON (évite FormData problématique sur Android)"""
    content: str


@app.post("/analyze_csv_text")
def api_analyze_csv_text(request: CsvContentRequest):
    """
    📄 Analyse le contenu CSV envoyé en JSON.
    Alternative à /analyze_csv pour éviter les problèmes FormData sur React Native.
    Utilise parse_trip (règles) pour cohérence avec /parse_trip et l'app mobile.
    """
    text = request.content or ""
    reader = csv.reader(io.StringIO(text))
    results = []

    for row_num, row in enumerate(reader, start=1):
        phrase = (row[0] if row else "").strip()
        if not phrase:
            results.append({"line": row_num, "phrase": "", "output": "Invalide"})
            continue

        trip = parse_trip(phrase)
        departure = trip.get("departure")
        arrival = trip.get("arrival")
        via = trip.get("via") or []
        output = _format_csv_result(departure, arrival, via)
        results.append({"line": row_num, "phrase": phrase, "output": output})

    return {"results": results, "total": len(results)}


# ========== ENDPOINTS TRAJETS (style Waze) ==========

class PathRequest(BaseModel):
    departure: str
    arrival: str
    date: Optional[str] = None  # Format YYYYMMDD


class NaturalPathRequest(BaseModel):
    sentence: str
    date: Optional[str] = None  # Format YYYYMMDD


@app.post("/path/find")
def api_find_path(request: PathRequest):
    """
    🚂 Trouve le trajet le plus rapide entre deux gares/villes.

    Comme Waze mais pour les trains SNCF!
    Retourne toutes les gares intermédiaires avec les durées.

    Exemple: Lyon → Lille avec arrêts intermédiaires (Part-Dieu, CDG, etc.)
    """
    result = database.find_shortest_path(
        departure_city=request.departure,
        arrival_city=request.arrival,
        date=request.date
    )
    return result


@app.post("/path/alternatives")
def api_find_alternatives(
    request: PathRequest,
    max_paths: int = Query(default=5, description="Nombre max de trajets alternatifs")
):
    """
    🚂 Trouve plusieurs trajets alternatifs entre deux gares.

    Utile pour proposer des options à l'utilisateur (comme Waze).
    """
    result = database.find_all_paths(
        departure_city=request.departure,
        arrival_city=request.arrival,
        date=request.date,
        max_paths=max_paths
    )
    return result


@app.post("/path/natural")
def api_find_path_natural(request: NaturalPathRequest):
    """
    🤖🚂 Trouve un trajet à partir d'une phrase en langage naturel.

    Combine CamemBERT (NLP) + Graphe ferroviaire (Dijkstra).

    Exemple: "Je veux aller de Lyon à Lille" → trajet complet avec arrêts
    """
    # 1. Extraire départ/arrivée avec l'IA
    trip = parse_trip_ai(request.sentence)

    departure = trip.get("departure")
    arrival = trip.get("arrival")

    if not departure or not arrival:
        errors = [
            "Je ne peux vous aider dans cette demande. Cette phrase ne m'aide pas à identifier votre trajet.",
            "Cette formulation ne me permet pas de trouver votre trajet. Pouvez-vous préciser départ et arrivée ?",
            "Je n'ai pas saisi votre demande. Pouvez-vous reformuler en indiquant gare de départ et d'arrivée ?",
            "Votre message ne me permet pas d'identifier votre destination. Indiquez-moi votre gare de départ et d'arrivée.",
        ]
        return {
            "success": False,
            "error": random.choice(errors),
            "parsed": trip
        }

    # 2. Trouver le trajet optimal
    result = database.find_shortest_path(
        departure_city=departure,
        arrival_city=arrival,
        date=request.date
    )

    # Ajouter les infos de parsing
    result["parsed_sentence"] = {
        "departure_extracted": departure,
        "arrival_extracted": arrival
    }

    return result


@app.get("/graph/stats")
def api_graph_stats():
    """
    📊 Statistiques sur le graphe ferroviaire.

    Nombre de gares, connexions, etc.
    """
    return database.get_graph_stats()


@app.get("/graph/build")
def api_build_graph(date: Optional[str] = Query(default=None, description="Date au format YYYYMMDD")):
    """
    🔨 Force la reconstruction du graphe ferroviaire.

    Utile après mise à jour des données GTFS.
    """
    # Vider le cache
    database._graph_cache = None
    database._graph_cache_date = None

    # Reconstruire
    G = database.build_train_graph(date)

    return {
        "success": True,
        "message": "Graphe reconstruit",
        "stats": {
            "total_stations": G.number_of_nodes(),
            "total_connections": G.number_of_edges()
        }
    }


@app.get("/station/search")
def api_search_station(name: str = Query(..., description="Nom de la gare ou ville")):
    """
    🔍 Recherche une gare par nom.
    """
    station = database.get_nearest_station_from_city(name)
    if station:
        # Convertir ObjectId en string pour JSON
        station["_id"] = str(station["_id"])
        return {"found": True, "station": station}
    return {"found": False, "station": None}

