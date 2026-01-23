"""
Module d'extraction d'entités nommées (NER) pour les trajets de voyage.
Utilise CamemBERT pour extraire les villes de départ et d'arrivée.
"""
import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from dateutil import parser as date_parser
from dateutil.relativedelta import relativedelta, MO, TU, WE, TH, FR, SA, SU
from transformers import pipeline, AutoTokenizer, AutoModelForTokenClassification
import config


class TravelEntityExtractor:
    """
    Extracteur d'entités de voyage utilisant CamemBERT NER.
    Identifie les villes de départ et d'arrivée dans une phrase.
    """

    # Patterns pour identifier le contexte de départ/arrivée
    DEPARTURE_PATTERNS = [
        r"\bje\s+suis\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",  # "je suis à Strasbourg"
        r"\bje\s+pars\s+de\s+(\w+(?:[\s-]\w+)*)",
        r"\bpars\s+de\s+(\w+(?:[\s-]\w+)*)",
        r"\bpart(?:ir|s|ons|ez|ent)?\s+de\s+(\w+(?:[\s-]\w+)*)",
        r"\bde\s+(\w+(?:\s+\w+)*?)(?:\s+(?:à|vers|pour|jusqu))",
        r"\bdepuis\s+(\w+(?:\s+\w+)*?)(?:\s+(?:à|vers|pour|jusqu))",
        r"\bau\s+départ\s+de\s+(\w+(?:[\s-]\w+)*)",
        r"\bquitter\s+(\w+(?:[\s-]\w+)*)",
        r"\ben\s+partant\s+de\s+(\w+(?:[\s-]\w+)*)",
        r"\bactuellement\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",  # "actuellement à Paris"
    ]

    ARRIVAL_PATTERNS = [
        r"\bte\s+voir\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",  # "te voir à Lille"
        r"\bviens\s+(?:te\s+)?(?:voir\s+)?(?:à|a)\s+(\w+(?:[\s-]\w+)*)",  # "viens à Lille"
        r"\bje\s+viens\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",  # "je viens à Lille"
        r"\baller\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",
        r"\bj'?aimerais\s+aller\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",
        r"\bje\s+(?:veux|voudrais|souhaite)\s+aller\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",
        r"\bjusqu['\s]?(?:à|au)\s+(\w+(?:[\s-]\w+)*)",
        r"\barriver\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",
        r"\bdestination\s+(\w+(?:[\s-]\w+)*)",
        r"\bme\s+rendre\s+(?:à|a)\s+(\w+(?:[\s-]\w+)*)",
        r"\brejoindre\s+(\w+(?:[\s-]\w+)*)",  # "rejoindre Lyon"
        r"\b(?:à|vers|pour)\s+(\w+(?:\s+\w+)*?)(?:\s|$|,|\.)",  # Pattern générique en dernier
    ]

    def __init__(self, model_name: str = None):
        """
        Initialise l'extracteur NER.

        Args:
            model_name: Nom du modèle Hugging Face à utiliser.
                       Par défaut, utilise le modèle configuré.
        """
        self.model_name = model_name or config.NER_MODEL
        self._pipeline = None
        self._load_model()

    def _load_model(self):
        """Charge le modèle NER."""
        try:
            self._pipeline = pipeline(
                "ner",
                model=self.model_name,
                tokenizer=self.model_name,
                aggregation_strategy="simple"
            )
            print(f"✓ Modèle NER chargé: {self.model_name}")
        except Exception as e:
            print(f"⚠ Erreur lors du chargement du modèle: {e}")
            raise

    def extract_locations(self, text: str) -> List[Dict]:
        """
        Extrait toutes les entités de lieu d'un texte.

        Args:
            text: Le texte à analyser.

        Returns:
            Liste des entités trouvées avec leur type et score.
        """
        if not self._pipeline:
            return []

        entities = self._pipeline(text)
        # Filtrer uniquement les entités de type LOC (localisation)
        locations = [
            {
                "word": ent["word"].strip(),
                "score": ent["score"],
                "start": ent["start"],
                "end": ent["end"],
                "entity_group": ent["entity_group"]
            }
            for ent in entities
            if ent["entity_group"] == "LOC"
        ]
        return locations

    def extract_travel_entities(self, text: str) -> Dict[str, Optional[str]]:
        """
        Extrait les entités de départ et d'arrivée d'une phrase de voyage.

        Args:
            text: La phrase de l'utilisateur (ex: "Je veux aller de Paris à Lyon")

        Returns:
            Dictionnaire avec 'departure' et 'arrival'.
        """
        text_lower = text.lower()
        result = {"departure": None, "arrival": None}

        # Étape 1: Extraire les locations via NER
        locations = self.extract_locations(text)
        location_words = [loc["word"] for loc in locations]

        # Étape 2: Utiliser les patterns pour déterminer départ/arrivée
        departure, arrival = self._identify_roles_by_pattern(text, location_words)

        if departure:
            result["departure"] = departure
        if arrival:
            result["arrival"] = arrival

        # Étape 3: Si on n'a pas trouvé via patterns mais on a des locations
        if not result["departure"] and not result["arrival"] and len(locations) >= 2:
            # Ordre par défaut: première = départ, dernière = arrivée
            result["departure"] = locations[0]["word"]
            result["arrival"] = locations[-1]["word"]
        elif not result["departure"] and not result["arrival"] and len(locations) == 1:
            # Une seule ville: on essaie de deviner si c'est départ ou arrivée
            if self._is_arrival_context(text_lower):
                result["arrival"] = locations[0]["word"]
            else:
                result["departure"] = locations[0]["word"]

        # Nettoyage des noms de villes
        if result["departure"]:
            result["departure"] = self._clean_city_name(result["departure"])
        if result["arrival"]:
            result["arrival"] = self._clean_city_name(result["arrival"])

        return result

    def _identify_roles_by_pattern(
        self, text: str, locations: List[str]
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Identifie le rôle (départ/arrivée) de chaque ville via patterns regex.
        """
        departure = None
        arrival = None
        text_lower = text.lower()

        # Chercher le pattern "de X à Y" en premier (le plus commun)
        match = re.search(r"\bde\s+(\w+(?:[\s-]\w+)*)\s+(?:à|vers|pour)\s+(\w+(?:[\s-]\w+)*)", text_lower)
        if match:
            departure = match.group(1).strip()
            arrival = match.group(2).strip()
            return self._match_with_ner(departure, arrival, locations)

        # Chercher d'abord les patterns d'arrivée (intention principale: "aller à X")
        for pattern in self.ARRIVAL_PATTERNS:
            match = re.search(pattern, text_lower)
            if match:
                candidate = match.group(1).strip()
                # Vérifier que ce n'est pas un mot-clé parasite
                if candidate not in ["le", "la", "les", "un", "une", "des", "ce", "cette"]:
                    arrival = candidate
                    break

        # Puis les patterns de départ (origine: "je pars de Y")
        for pattern in self.DEPARTURE_PATTERNS:
            match = re.search(pattern, text_lower)
            if match:
                candidate = match.group(1).strip()
                # Vérifier que ce n'est pas un mot-clé parasite
                if candidate not in ["le", "la", "les", "un", "une", "des", "ce", "cette"]:
                    departure = candidate
                    break

        return self._match_with_ner(departure, arrival, locations)

    def _match_with_ner(
        self, departure: Optional[str], arrival: Optional[str], ner_locations: List[str]
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Valide et corrige les villes extraites par patterns avec le NER.
        """
        if not ner_locations:
            return departure, arrival

        def find_best_match(candidate: str) -> Optional[str]:
            if not candidate:
                return None
            candidate_lower = candidate.lower()
            for loc in ner_locations:
                if candidate_lower in loc.lower() or loc.lower() in candidate_lower:
                    return loc
            return candidate  # Garde le candidat si pas de match NER

        return find_best_match(departure), find_best_match(arrival)

    def _is_arrival_context(self, text: str) -> bool:
        """Vérifie si le contexte indique une arrivée."""
        arrival_keywords = ["aller à", "vers", "destination", "arriver à", "pour"]
        return any(kw in text for kw in arrival_keywords)

    def _clean_city_name(self, city: str) -> str:
        """Nettoie le nom de la ville."""
        # Supprime les caractères indésirables
        city = re.sub(r"[^\w\s-]", "", city)
        # Capitalise correctement
        city = city.strip().title()
        return city

    def extract_datetime(self, text: str) -> Optional[datetime]:
        """
        Extrait la date et l'heure d'une phrase en langage naturel.

        Args:
            text: La phrase de l'utilisateur.

        Returns:
            Un objet datetime ou None si non trouvé.
        """
        text_lower = text.lower()
        now = datetime.now()

        # Mapping des jours de la semaine
        DAYS_MAP = {
            "lundi": MO, "mardi": TU, "mercredi": WE, "jeudi": TH,
            "vendredi": FR, "samedi": SA, "dimanche": SU
        }

        # Patterns pour dates relatives
        if "maintenant" in text_lower or "tout de suite" in text_lower:
            return now

        if "demain" in text_lower:
            result = now + timedelta(days=1)
            # Chercher une heure
            time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2)) if time_match.group(2) else 0
                result = result.replace(hour=hour, minute=minute, second=0, microsecond=0)
            else:
                result = result.replace(hour=8, minute=0, second=0, microsecond=0)
            return result

        if "après-demain" in text_lower or "après demain" in text_lower:
            result = now + timedelta(days=2)
            time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2)) if time_match.group(2) else 0
                result = result.replace(hour=hour, minute=minute, second=0, microsecond=0)
            else:
                result = result.replace(hour=8, minute=0, second=0, microsecond=0)
            return result

        if "aujourd'hui" in text_lower or "ce soir" in text_lower or "cet après-midi" in text_lower:
            result = now
            time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2)) if time_match.group(2) else 0
                result = result.replace(hour=hour, minute=minute, second=0, microsecond=0)
            elif "ce soir" in text_lower:
                result = result.replace(hour=18, minute=0, second=0, microsecond=0)
            elif "cet après-midi" in text_lower:
                result = result.replace(hour=14, minute=0, second=0, microsecond=0)
            return result

        # Jours de la semaine
        for day_name, day_const in DAYS_MAP.items():
            if day_name in text_lower:
                # Prochain jour correspondant
                if "prochain" in text_lower:
                    result = now + relativedelta(weekday=day_const(+2))
                else:
                    result = now + relativedelta(weekday=day_const(+1))
                time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
                if time_match:
                    hour = int(time_match.group(1))
                    minute = int(time_match.group(2)) if time_match.group(2) else 0
                    result = result.replace(hour=hour, minute=minute, second=0, microsecond=0)
                else:
                    result = result.replace(hour=8, minute=0, second=0, microsecond=0)
                return result

        # Pattern pour heure seule (ex: "à 14h30", "vers 15h")
        time_match = re.search(r"(?:à|vers)\s*(\d{1,2})[h:](\d{2})?", text_lower)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            result = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            # Si l'heure est passée, prendre demain
            if result < now:
                result += timedelta(days=1)
            return result

        # Pattern pour date complète (ex: "le 15 janvier", "20/01/2026")
        date_patterns = [
            r"le\s+(\d{1,2})\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)",
            r"(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?",
        ]

        months_fr = {
            "janvier": 1, "février": 2, "mars": 3, "avril": 4,
            "mai": 5, "juin": 6, "juillet": 7, "août": 8,
            "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12
        }

        # Date en français (le 15 janvier)
        match = re.search(date_patterns[0], text_lower)
        if match:
            day = int(match.group(1))
            month = months_fr.get(match.group(2), 1)
            year = now.year
            if month < now.month or (month == now.month and day < now.day):
                year += 1
            result = datetime(year, month, day, 8, 0, 0)
            time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2)) if time_match.group(2) else 0
                result = result.replace(hour=hour, minute=minute)
            return result

        # Date numérique (20/01/2026)
        match = re.search(date_patterns[1], text_lower)
        if match:
            day = int(match.group(1))
            month = int(match.group(2))
            year = int(match.group(3)) if match.group(3) else now.year
            if year < 100:
                year += 2000
            result = datetime(year, month, day, 8, 0, 0)
            time_match = re.search(r"(\d{1,2})[h:](\d{2})?", text_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2)) if time_match.group(2) else 0
                result = result.replace(hour=hour, minute=minute)
            return result

        # Par défaut, maintenant
        return now


def main():
    """Fonction de test."""
    extractor = TravelEntityExtractor()

    test_sentences = [
        "Je voudrais aller de Lyon à Paris demain",
        "J'aimerais partir de Marseille vers Bordeaux",
        "Quels sont les trains de Lille à Strasbourg ?",
        "Je veux prendre un train pour Nice depuis Toulouse",
        "Aller à Montpellier depuis Nantes",
        "Prochain train pour Rennes",
    ]

    print("\n" + "=" * 60)
    print("Test de l'extracteur d'entités de voyage")
    print("=" * 60 + "\n")

    for sentence in test_sentences:
        result = extractor.extract_travel_entities(sentence)
        print(f"Phrase: {sentence}")
        print(f"  → Départ: {result['departure']}")
        print(f"  → Arrivée: {result['arrival']}")
        print()


if __name__ == "__main__":
    main()
