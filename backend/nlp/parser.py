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

# Villes souvent confondues (ex: NER retourne Lillers au lieu de Lille)
CITY_CORRECTIONS = {
    "lillers": "lille",
    "parisis": "paris",
}

# Expressions multi-mots : "gare de lyon" = Paris Gare de Lyon, "ville de lyon" = Lyon
# La base database résout "gare de lyon" vers Paris Gare de Lyon
CITY_PHRASE_ALIASES = {
    "gare de lyon": "gare de lyon",  # → Paris Gare de Lyon (alias dans database)
    "gare lyon": "gare de lyon",
    "ville de lyon": "lyon",         # → Lyon Part-Dieu
    "lyon ville": "lyon",
}

# Mots à ignorer même s'ils existent comme communes
IGNORED_WORDS = {"vers", "pour", "a", "de", "du", "des", "la", "le", "les", "en", "au", "aux"}

# Noms de personnes / faux positifs (ex: Victor Hugo détecté comme lieu)
EXCLUDED_FROM_CITIES = {"victor", "hugo", "victor hugo"}

# Patterns indiquant une phrase NON-trajet (question distance, réciter, météo, etc.)
NON_TRAVEL_PATTERNS = [
    r"recite|reciter|recitez|poesie|poeme",
    r"quelle\s+est\s+la\s+distance|distance\s+entre|combien\s+de\s+km|combien\s+de\s+kilometres",
    r"meteo|temps\s+qu['\u2019]il\s+fait|quel\s+temps\s+fait",
    r"reserver\s+une?\s+chambre|chambre\s+d['\u2019]hotel|hotel\s+a\s",
    r"capitale\s+de|quelle\s+est\s+la\s+capitale",
    r"meilleur\s+film|liste.*film|films\s+de\s+science",
    r"cuire\s+des\s+pates|comment\s+on\s+fait\s+pour",
    r"ranger\s+ma\s+chambre|m['\u2019]aider\s+a\s+ranger",
    r"meilleur\s+restaurant|restaurant\s+italien",
    r"comment\s+fonctionne|systeme\s+de\s+reservation",
]

# Schémas de phrases pour détecter les étapes intermédiaires (via, arrêts, etc.)
# Capture 1 à 3 mots pour les noms composés (ex: aix en provence, gare de lyon)
_CITY = r"(?:la|le|les)?\s*([a-z]+(?:\s+[a-z]+){0,2})"
# Groupe qui capture "X" ou "X et Y" ou "X, Y, Z"
_CITY_LIST = r"([a-z]+(?:\s+[a-z]+){0,2}(?:\s+et\s+[a-z]+(?:\s+[a-z]+){0,2}|\s*,\s*[a-z]+(?:\s+[a-z]+){0,2})*)"
# Texte normalisé (sans accents) pour les patterns
VIA_PATTERNS = [
    r"via\s+" + _CITY_LIST,
    r"en passant par\s+" + _CITY_LIST,
    r"par\s+" + _CITY + r"(?:\s+puis\s+" + _CITY + r")*",
    r"avec arret a\s+" + _CITY,
    r"avec une? etape a\s+" + _CITY,
    r"avec une? halte a\s+" + _CITY,
    r"avec escale a\s+" + _CITY + r"(?:\s+et\s+" + _CITY + r")?",
    r"avec correspondance a\s+" + _CITY,
    r"en faisant escale a\s+" + _CITY,
    r"en faisant etape a\s+" + _CITY,
    r"avec un arret a\s+" + _CITY,
    r"et passer par\s+" + _CITY,
    r"passer par\s+" + _CITY,
    r"faire une etape a\s+" + _CITY,
    r"une correspondance a\s+" + _CITY,
    r"puis\s+" + _CITY,
    r"s'arreter a\s+" + _CITY,
    r"faire halte a\s+" + _CITY,
    r"trajet.*(?:via|par)\s+" + _CITY,
    r"je voudrais passer par\s+" + _CITY,
    r"voudrais passer par\s+" + _CITY,
    r"en s'arretenant a\s+" + _CITY,
    r"avec une escale a\s+" + _CITY,
    r"en faisant halte a\s+" + _CITY,
    r"avec une halte a\s+" + _CITY,
    r"faire escale a\s+" + _CITY,
    r"avec etape a\s+" + _CITY,
    r"faire etape a\s+" + _CITY,
    r"etape a\s+" + _CITY,
    r"arret a\s+" + _CITY,
    r"correspondance a\s+" + _CITY,
    r"halte a\s+" + _CITY,
]

# Grandes villes françaises à toujours reconnaître (fallback rapide)
MAJOR_CITIES = {
    "paris", "lyon", "marseille", "toulouse", "nice", "nantes", "strasbourg",
    "montpellier", "bordeaux", "lille", "rennes", "reims", "toulon", "grenoble",
    "dijon", "angers", "nimes", "aix en provence", "saint etienne", "brest",
    "le havre", "clermont ferrand", "tours", "amiens", "limoges", "perpignan",
    "metz", "besancon", "orleans", "rouen", "mulhouse", "caen", "nancy",
    "avignon", "poitiers", "lavaur", "rhone",
    # Villes du Nord et autres avec gares SNCF
    "maubeuge", "valenciennes", "bethune", "lens", "dunkerque", "calais",
    "arras", "douai", "cambrai", "hazebrouck", "saint quentin", "compiègne",
    "armentieres",
}


def _is_travel_request(sentence: str) -> bool:
    """
    Retourne False si la phrase n'est clairement pas une demande de trajet.
    Ex: "Récite une poésie", "Quelle est la distance entre X et Y", etc.
    """
    if not sentence or len(sentence.strip()) < 5:
        return True  # Laisser le parser gérer les phrases trop courtes
    normalized = normalize_text(sentence)
    for pattern in NON_TRAVEL_PATTERNS:
        if re.search(pattern, normalized):
            return False
    return True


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


def _extract_phrase_aliases(sentence: str) -> list:
    """
    Extrait les expressions connues (gare de lyon, ville de lyon, etc.)
    avant l'extraction standard, pour éviter les confusions Lyon/Paris.
    """
    normalized = normalize_text(sentence)
    found = []
    for phrase, canonical in CITY_PHRASE_ALIASES.items():
        # Chercher la phrase (avec "la" optionnel : "la gare de lyon", "gare de lyon")
        pattern = r"(?:la\s+)?" + re.escape(phrase) + r"(?:\s|$|,)"
        if re.search(pattern, normalized):
            if database.station_exists_for_city(canonical):
                found.append(canonical)
            elif database.station_exists_for_city(phrase):
                found.append(phrase)
    return found


def _parse_depart_arrivee_explicit(sentence: str):
    """
    Détecte "départ X, arrivée Y" ou "depart X, arrivee Y".
    Ex: "Trajet prévu : départ Montpellier, arrivée Perpignan."
    """
    normalized = normalize_text(sentence)
    normalized = re.sub(r"\d+e?\s*arrondissement", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Pattern: départ X, arrivée Y (ou arrivee sans accent)
    m = re.search(
        r"depart\s+([a-z]+(?:\s+[a-z]+){0,2})\s*[,;]\s*arrivee\s+([a-z]+(?:\s+[a-z]+){0,2})",
        normalized,
    )
    if m:
        dep_city = normalize_commune_name(m.group(1))
        arr_city = normalize_commune_name(m.group(2))
        if dep_city and arr_city:
            if database.station_exists_for_city(dep_city) and database.station_exists_for_city(arr_city):
                return {"departure": dep_city, "arrival": arr_city, "via": []}
            dep_corr = CITY_CORRECTIONS.get(dep_city, dep_city)
            arr_corr = CITY_CORRECTIONS.get(arr_city, arr_city)
            if database.station_exists_for_city(dep_corr) and database.station_exists_for_city(arr_corr):
                return {"departure": dep_corr, "arrival": arr_corr, "via": []}
    return None


def _parse_aller_de_a(sentence: str):
    """
    Détecte "aller de X à Y" ou "souhaite aller de X à Y".
    Ex: "Je souhaite aller de Paris à Lyon demain matin."
    """
    normalized = normalize_text(sentence)
    normalized = re.sub(r"\d+e?\s*arrondissement", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Pattern: aller de X à Y (à normalisé en "a")
    m = re.search(
        r"(?:aller|partir|rejoindre)\s+de\s+([a-z]+(?:\s+[a-z]+){0,2})\s+a\s+([a-z]+(?:\s+[a-z]+){0,2})",
        normalized,
    )
    if m:
        dep_city = normalize_commune_name(m.group(1))
        arr_city = normalize_commune_name(m.group(2))
        if dep_city and arr_city:
            if database.station_exists_for_city(dep_city) and database.station_exists_for_city(arr_city):
                return {"departure": dep_city, "arrival": arr_city, "via": []}
            dep_corr = CITY_CORRECTIONS.get(dep_city, dep_city)
            arr_corr = CITY_CORRECTIONS.get(arr_city, arr_city)
            if database.station_exists_for_city(dep_corr) and database.station_exists_for_city(arr_corr):
                return {"departure": dep_corr, "arrival": arr_corr, "via": []}
    return None


def _parse_list_trip(sentence: str):
    """
    Détecte le schéma "faire X, Y, Z" ou "X, Y, Z" (liste de villes).
    Ex: "Je veux faire lille, Armentieres, dunkerque" -> dep=lille, arr=dunkerque, via=[armentieres]
    Retourne None si le schéma ne matche pas.
    """
    normalized = normalize_text(sentence)
    normalized = re.sub(r"\d+e?\s*arrondissement", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Pattern: "faire" ou "aller" ou "trajet" suivi de liste X, Y, Z
    # Ex: "Je veux faire lille, Armentieres, dunkerque"
    list_patterns = [
        r"(?:je\s+veux\s+)?(?:faire|aller|trajet)\s+([a-z]+(?:\s+[a-z]+){0,2}\s*(?:,\s*[a-z]+(?:\s+[a-z]+){0,2}\s*)+)",
        r"(?:trajet\s+)?([a-z]+(?:\s+[a-z]+){0,2}\s*,\s*[a-z]+(?:\s+[a-z]+){0,2}\s*,\s*[a-z]+(?:\s+[a-z]+){0,2}(?:\s*,\s*[a-z]+(?:\s+[a-z]+){0,2})*)",
    ]

    for pat in list_patterns:
        m = re.search(pat, normalized)
        if m:
            list_str = m.group(1).strip()
            # Extraire chaque ville (séparées par virgule)
            raw_cities = [c.strip() for c in re.split(r"\s*,\s*", list_str) if c.strip()]
            cities = []
            for c in raw_cities:
                norm = normalize_commune_name(c)
                if norm and len(norm) >= 2 and norm not in IGNORED_WORDS:
                    if database.station_exists_for_city(norm):
                        cities.append(norm)
                    else:
                        corrected = CITY_CORRECTIONS.get(norm, norm)
                        if database.station_exists_for_city(corrected):
                            cities.append(corrected)

            if len(cities) >= 2:
                departure = cities[0]
                arrival = cities[-1]
                via = cities[1:-1] if len(cities) > 2 else []
                return {"departure": departure, "arrival": arrival, "via": via}

    return None


def _extract_cities_from_prepositions(sentence: str) -> list:
    """
    Extrait les noms de villes après les prépositions (de, depuis, à, vers, pour).
    Vérifie chaque candidat dans la base GTFS - reconnaît toute ville avec une gare.
    """
    normalized = normalize_text(sentence)
    normalized = re.sub(r"\d+e?\s*arrondissement", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    found = []

    # D'abord les expressions multi-mots (gare de lyon, ville de lyon)
    phrase_cities = _extract_phrase_aliases(sentence)
    found.extend(phrase_cities)

    # Pattern: préposition suivie d'un ou plusieurs mots (jusqu'à 3 pour "aix en provence")
    pattern = r"(?:de|depuis|a|vers|pour)\s+([a-z]+(?:\s+[a-z]+){0,2})"
    matches = re.findall(pattern, normalized)

    # Si "gare de lyon" est déjà trouvé, ne pas ajouter "lyon" (ambiguïté Paris/Lyon)
    has_gare_de_lyon = "gare de lyon" in found

    for match in matches:
        candidate = match.strip()
        if len(candidate) < 2 or candidate in IGNORED_WORDS:
            continue
        if candidate in found:
            continue
        cand_norm = normalize_commune_name(candidate)
        if cand_norm in EXCLUDED_FROM_CITIES:
            continue  # Victor Hugo, etc.
        if has_gare_de_lyon and candidate == "lyon":
            continue  # "gare de lyon" = Paris, pas Lyon
        if database.station_exists_for_city(candidate):
            found.append(candidate)

    return found


def _extract_via_cities(sentence: str) -> list:
    """
    Extrait les villes des étapes intermédiaires à partir de nombreux schémas de phrases.
    Exemples reconnus:
    - "Paris à Lyon via Lille"
    - "Paris à Marseille en passant par Lyon et Avignon"
    - "De Paris à Lyon avec arrêt à Lille"
    - "Paris Lyon avec une étape à Lille"
    - "Paris vers Marseille en faisant escale à Lyon"
    - "Paris puis Lille puis Lyon" (séquence)
    """
    normalized = normalize_text(sentence)
    normalized = re.sub(r"\d+e?\s*arrondissement", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    via_cities = []
    seen = set()

    def add_city(city: str) -> None:
        if not city or len(city) < 2 or city in IGNORED_WORDS:
            return
        norm = normalize_commune_name(city)
        if norm and norm not in seen:
            if database.station_exists_for_city(norm):
                seen.add(norm)
                via_cities.append(norm)
            else:
                # Essayer avec la correction (Lillers -> Lille)
                corrected = CITY_CORRECTIONS.get(norm, norm)
                if database.station_exists_for_city(corrected) and corrected not in seen:
                    seen.add(corrected)
                    via_cities.append(corrected)

    # Appliquer chaque pattern
    for pattern in VIA_PATTERNS:
        try:
            for match in re.finditer(pattern, normalized):
                for g in match.groups():
                    if g:
                        for part in re.split(r"\s+et\s+|\s*,\s*", g.strip()):
                            part = part.strip()
                            if part:
                                add_city(part)
        except re.error:
            continue

    # Pattern spécial: séquence "X puis Y puis Z" (départ, étape, étape, arrivée)
    puis_pattern = r"(?:puis|et)\s+(?:la|le|les)?\s*([a-z]+(?:\s+[a-z]+){0,2})"
    for match in re.finditer(puis_pattern, normalized):
        city = match.group(1).strip()
        add_city(city)

    # Pattern "X - Y - Z" (tirets entre villes)
    dash_pattern = r"\b([a-z]+(?:\s+[a-z]+){0,2})\s*-\s*([a-z]+(?:\s+[a-z]+){0,2})\s*-\s*([a-z]+(?:\s+[a-z]+){0,2})"
    for match in re.finditer(dash_pattern, normalized):
        for g in match.groups():
            add_city(g)

    # Dédupliquer en gardant l'ordre d'apparition
    result = []
    for c in via_cities:
        if c not in result:
            result.append(c)

    return result


def extract_commune(sentence: str):
    """Extrait les villes d'une phrase en utilisant les stops GTFS et les grandes villes"""
    normalized_sentence = normalize_text(sentence)
    # Nettoyer les arrondissements dans la phrase
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    found = []

    # 1. Chercher les grandes villes connues (fallback rapide)
    for city in MAJOR_CITIES:
        if city in EXCLUDED_FROM_CITIES:
            continue
        pattern = rf"(?<!\w){re.escape(city)}(?!\w)"
        if re.search(pattern, normalized_sentence):
            found.append(city)

    # 2. Extraire les villes après prépositions et vérifier dans la base GTFS
    #    (reconnaît Maubeuge, Valenciennes, Bethune, etc. - toute ville avec gare)
    db_cities = _extract_cities_from_prepositions(sentence)
    for city in db_cities:
        if city not in found:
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
                # Corriger les confusions connues (Lillers -> Lille, etc.)
                normalized = CITY_CORRECTIONS.get(normalized, normalized)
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
    Supporte de nombreux schémas pour les étapes (via, arrêt, escale, etc.).
    Supporte "faire X, Y, Z" (liste de villes).
    """
    # Phrases non-trajet (distance, réciter, météo, etc.)
    if not _is_travel_request(sentence):
        return {"departure": None, "arrival": None, "via": []}

    # Schéma explicite: "départ X, arrivée Y"
    explicit_result = _parse_depart_arrivee_explicit(sentence)
    if explicit_result:
        return explicit_result

    # Schéma "aller de X à Y"
    aller_result = _parse_aller_de_a(sentence)
    if aller_result:
        return aller_result

    # Schéma liste: "Je veux faire lille, Armentieres, dunkerque"
    list_result = _parse_list_trip(sentence)
    if list_result:
        return list_result

    normalized_sentence = normalize_text(sentence)
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    # Utiliser l'extraction IA
    communes = extract_commune_ai(sentence)

    if not communes:
        return {"departure": None, "arrival": None, "via": []}

    departure = None
    arrival = None
    via = _extract_via_cities(sentence)

    for c in communes:
        # Pattern départ : de/depuis suivi de la ville (article optionnel : la, le, les)
        if re.search(rf"(?:de|depuis)\s+(?:la|le|les)?\s*{re.escape(c)}", normalized_sentence):
            departure = c

        # Pattern arrivée : à/vers/pour suivi de la ville (article optionnel)
        if re.search(rf"(?:a|vers|pour)\s+(?:la|le|les)?\s*{re.escape(c)}", normalized_sentence):
            arrival = c

    # Fallback si pas de préposition détectée
    if len(communes) >= 2:
        if not departure:
            departure = communes[0]
        if not arrival:
            arrival = communes[1] if communes[1] != departure else communes[0]
    elif len(communes) == 1 and not arrival:
        arrival = communes[0]

    # Exclure départ et arrivée des étapes
    via = [v for v in via if v != departure and v != arrival]

    return {
        "departure": departure,
        "arrival": arrival,
        "via": via
    }


def parse_trip(sentence: str):
    # Phrases non-trajet (distance, réciter, météo, etc.)
    if not _is_travel_request(sentence):
        return {"departure": None, "arrival": None, "via": []}

    # Schéma liste: "Je veux faire lille, Armentieres, dunkerque"
    list_result = _parse_list_trip(sentence)
    if list_result:
        return list_result

    normalized_sentence = normalize_text(sentence)
    normalized_sentence = re.sub(r"\d+e?\s*arrondissement", "", normalized_sentence)
    normalized_sentence = re.sub(r"\s+", " ", normalized_sentence).strip()

    communes = extract_commune(sentence)

    if not communes:
        return {"departure": None, "arrival": None, "via": []}

    departure = None
    arrival = None
    via = _extract_via_cities(sentence)

    for c in communes:
        # Pattern départ : de/depuis suivi de la ville (article optionnel : la, le, les)
        if re.search(rf"(?:de|depuis)\s+(?:la|le|les)?\s*{re.escape(c)}", normalized_sentence):
            departure = c

        # Pattern arrivée : à/vers/pour suivi de la ville (article optionnel)
        if re.search(rf"(?:a|vers|pour)\s+(?:la|le|les)?\s*{re.escape(c)}", normalized_sentence):
            arrival = c

    # Fallback si pas de préposition détectée
    if len(communes) >= 2:
        if not departure:
            departure = communes[0]
        if not arrival:
            arrival = communes[1] if communes[1] != departure else communes[0]
    elif len(communes) == 1 and not arrival:
        arrival = communes[0]

    # Exclure départ et arrivée des étapes
    via = [v for v in via if v != departure and v != arrival]

    return {
        "departure": departure,
        "arrival": arrival,
        "via": via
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


