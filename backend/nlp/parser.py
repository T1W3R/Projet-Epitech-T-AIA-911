import re
import unicodedata
from backend import database
from transformers import pipeline, AutoModelForTokenClassification, XLMRobertaTokenizer

# Charger le modèle CamemBERT NER une seule fois (optimisation performance)
_ner_pipeline = None

def get_ner_pipeline():
    """Charge le pipeline NER CamemBERT de manière lazy (une seule fois)"""
    global _ner_pipeline
    if _ner_pipeline is None:
        model_name = "Jean-Baptiste/camembert-ner"
        # Utiliser XLMRobertaTokenizer qui est compatible avec CamemBERT
        tokenizer = XLMRobertaTokenizer.from_pretrained(model_name)
        model = AutoModelForTokenClassification.from_pretrained(model_name)
        _ner_pipeline = pipeline(
            task="token-classification",
            model=model,
            tokenizer=tokenizer,
            aggregation_strategy="simple"
        )
    return _ner_pipeline


def extract_cities_camembert(text: str) -> list:
    """Extrait les villes d'une phrase avec CamemBERT NER"""
    try:
        ner = get_ner_pipeline()
        entities = ner(text)

        cities = [
            e["word"].strip()
            for e in entities
            if e["entity_group"] == "LOC" and e["score"] > 0.5
        ]

        return cities
    except Exception as e:
        print(f"Erreur CamemBERT NER: {e}")
        return []


GENTILES = {
    "parisi": "paris",
    "parisien": "paris",
    "parisienne": "paris",
    "lyonnais": "lyon",
    "marseillais": "marseille",
}

# Mots à ignorer même s'ils existent comme communes
IGNORED_WORDS = {"vers", "pour", "a", "de", "du", "des", "la", "le", "les", "en", "au", "aux"}

# Grandes villes françaises à toujours reconnaître
MAJOR_CITIES = {
    "paris", "lyon", "marseille", "toulouse", "nice", "nantes", "strasbourg",
    "montpellier", "bordeaux", "lille", "rennes", "reims", "toulon", "grenoble",
    "dijon", "angers", "nimes", "aix en provence", "saint etienne", "brest",
    "le havre", "clermont ferrand", "tours", "amiens", "limoges", "perpignan",
    "metz", "besancon", "orleans", "rouen", "mulhouse", "caen", "nancy",
    "avignon", "poitiers", "lavaur", "rhone"
}


def normalize_text(text: str) -> str:
    """Normalise un texte (minuscules, sans accents)"""
    if not text:
        return ""
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text


def normalize_commune_name(name: str) -> str:
    """Normalise un nom de commune uniquement"""
    if not name:
        return ""

    name = normalize_text(name)

    # nettoyer tirets en espaces d'abord
    name = re.sub(r"-+", " ", name)

    # enlever arrondissements (ex: "paris 3e arrondissement" -> "paris")
    name = re.sub(r"\s*\d+e?\s*arrondissement\s*", " ", name)

    # enlever juste le numéro d'arrondissement si pas le mot (ex: "paris 3e" -> "paris")
    name = re.sub(r"\s+\d+e?\s*$", "", name)

    # enlever mots parasites pour les noms de villes
    for p in ["arrondissement", "commune", "ville"]:
        name = re.sub(rf"\b{p}\b", "", name)

    # nettoyer espaces multiples
    name = re.sub(r"\s+", " ", name).strip()

    return GENTILES.get(name, name)


def extract_commune(sentence: str):
    """Extrait les villes d'une phrase en utilisant les stops GTFS et les grandes villes"""
    normalized_sentence = normalize_text(sentence)
    # Nettoyer les arrondissements dans la phrase
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    found = []

    # D'abord chercher les grandes villes connues
    for city in MAJOR_CITIES:
        pattern = rf"(?<!\w){re.escape(city)}(?!\w)"
        if re.search(pattern, normalized_sentence):
            found.append(city)


    # Dédupliquer et trier par ordre d'apparition dans la phrase
    unique_found = []
    for city in found:
        if city not in unique_found:
            unique_found.append(city)

    # Trier par position dans la phrase
    unique_found.sort(key=lambda x: normalized_sentence.find(x))

    return unique_found


def extract_commune_ai(sentence: str) -> list:
    """
    Extrait les communes avec CamemBERT (IA) + fallback règles.
    Stratégie: IA d'abord, puis règles si IA échoue.
    """
    # 1. Essayer d'abord avec CamemBERT
    cities_ai = extract_cities_camembert(sentence)

    if cities_ai:
        # Normaliser les résultats IA
        normalized_cities = []
        for city in cities_ai:
            normalized = normalize_commune_name(city)
            if normalized and len(normalized) >= 2 and normalized not in IGNORED_WORDS:
                normalized_cities.append(normalized)

        if normalized_cities:
            # Dédupliquer
            unique_cities = []
            for city in normalized_cities:
                if city not in unique_cities:
                    unique_cities.append(city)
            return unique_cities

    # 2. Fallback vers méthode règles si IA ne trouve rien
    return extract_commune(sentence)


def parse_trip_ai(sentence: str):
    """
    Parse un trajet avec CamemBERT (IA) pour l'extraction des villes.
    Utilise l'IA pour détecter les entités, puis les règles pour départ/arrivée.
    """
    normalized_sentence = normalize_text(sentence)
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    # Utiliser l'extraction IA
    communes = extract_commune_ai(sentence)

    if not communes:
        return {"departure": None, "arrival": None}

    departure = None
    arrival = None

    for c in communes:
        # Pattern départ : de/depuis suivi de la ville
        if re.search(rf"(?:de|depuis)\s+{re.escape(c)}", normalized_sentence):
            departure = c

        # Pattern arrivée : à/vers/pour suivi de la ville
        if re.search(rf"(?:a|vers|pour)\s+{re.escape(c)}", normalized_sentence):
            arrival = c

    # Fallback si pas de préposition détectée
    if len(communes) >= 2:
        if not departure:
            departure = communes[0]
        if not arrival:
            arrival = communes[1] if communes[1] != departure else communes[0]
    elif len(communes) == 1 and not arrival:
        arrival = communes[0]

    return {
        "departure": departure,
        "arrival": arrival
    }


def parse_trip(sentence: str):
    normalized_sentence = normalize_text(sentence)
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    communes = extract_commune(sentence)

    if not communes:
        return {"departure": None, "arrival": None}

    departure = None
    arrival = None

    for c in communes:
        # Pattern départ : de/depuis suivi de la ville
        if re.search(rf"(?:de|depuis)\s+{re.escape(c)}", normalized_sentence):
            departure = c

        # Pattern arrivée : à/vers/pour suivi de la ville
        if re.search(rf"(?:a|vers|pour)\s+{re.escape(c)}", normalized_sentence):
            arrival = c

    # Fallback si pas de préposition détectée
    if len(communes) >= 2:
        if not departure:
            departure = communes[0]
        if not arrival:
            arrival = communes[1] if communes[1] != departure else communes[0]
    elif len(communes) == 1 and not arrival:
        arrival = communes[0]

    return {
        "departure": departure,
        "arrival": arrival
    }

def parse_trip_with_stations(sentence, user_lat=None, user_lon=None):
    trip = parse_trip(sentence)

    departure_city = trip["departure"]
    arrival_city = trip["arrival"]

    departure_station = None
    arrival_station = None

    if departure_city:
        if user_lat and user_lon:
            departure_station = database.get_nearest_station(user_lat, user_lon)
        else:
            departure_station = database.get_nearest_station_from_city(departure_city)

    if arrival_city:
        arrival_station = database.get_nearest_station_from_city(arrival_city)

    return {
        "departure_city": departure_city,
        "departure_station": departure_station,
        "arrival_city": arrival_city,
        "arrival_station": arrival_station
    }


def parse_trip_with_stations_ai(sentence: str, user_lat=None, user_lon=None):
    """
    Version IA de parse_trip_with_stations utilisant CamemBERT.
    Recommandé pour les requêtes API FastAPI.
    """
    trip = parse_trip_ai(sentence)

    departure_city = trip["departure"]
    arrival_city = trip["arrival"]

    departure_station = None
    arrival_station = None

    if departure_city:
        if user_lat and user_lon:
            departure_station = database.get_nearest_station(user_lat, user_lon)
        else:
            departure_station = database.get_nearest_station_from_city(departure_city)

    if arrival_city:
        arrival_station = database.get_nearest_station_from_city(arrival_city)

    return {
        "departure_city": departure_city,
        "departure_station": departure_station,
        "arrival_city": arrival_city,
        "arrival_station": arrival_station
    }


