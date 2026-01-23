"""
Orchestrateur pour les requêtes de voyage en langage naturel.
Coordonne l'extraction NER et les appels à l'API SNCF.
"""
import re
from typing import Dict

from ner.entity_extractor import TravelEntityExtractor
from resolver.sncf_api import SNCFApiClient


class TravelAgent:
    """
    Agent de voyage NLP.
    Interprète les requêtes en langage naturel et retourne les trajets SNCF.
    """

    def __init__(self):
        """Initialise l'agent avec l'extracteur NER et le client API."""
        print("🚂 Initialisation de l'agent de voyage...")
        self.extractor = TravelEntityExtractor()
        self.api_client = SNCFApiClient()
        print("✓ Agent prêt!\n")

    def process_query(self, query: str) -> Dict:
        """
        Traite une requête en langage naturel.

        Args:
            query: La phrase de l'utilisateur (ex: "Je veux aller de Paris à Lyon demain")

        Returns:
            Dictionnaire avec les résultats ou les erreurs.
        """
        result = {
            "query": query,
            "intent": None,
            "entities": {},
            "journeys": [],
            "departures": [],
            "error": None
        }

        # Détecter l'intention
        intent = self._detect_intent(query)
        result["intent"] = intent

        if intent == "journey":
            return self._handle_journey_query(query, result)
        elif intent == "departures":
            return self._handle_departures_query(query, result)
        else:
            result["error"] = "Je n'ai pas compris votre demande. Essayez: 'aller de Paris à Lyon demain' ou 'départs à Montparnasse'"
            return result

    def _detect_intent(self, query: str) -> str:
        """
        Détecte l'intention de la requête.

        Returns:
            "journey" pour les itinéraires, "departures" pour les départs d'une gare.
        """
        query_lower = query.lower()

        # Patterns pour les départs
        departure_patterns = [
            r"prochains?\s+d[ée]parts?",
            r"d[ée]parts?\s+(?:à|de|depuis)",
            r"(?:trains?|tgv|ter)\s+(?:à|depuis|de)\s+\w+",
            r"(?:à|depuis|de)\s+\w+\s+(?:gare|station)",
        ]

        for pattern in departure_patterns:
            if re.search(pattern, query_lower):
                return "departures"

        # Patterns pour les itinéraires
        journey_patterns = [
            r"(?:de|depuis)\s+\w+\s+(?:à|vers|pour)",
            r"aller\s+(?:à|de)",
            r"itinéraire",
            r"trajet",
            r"voyage",
        ]

        for pattern in journey_patterns:
            if re.search(pattern, query_lower):
                return "journey"

        # Par défaut, si on détecte 2 villes, c'est un itinéraire
        entities = self.extractor.extract_travel_entities(query)
        if entities.get("departure") and entities.get("arrival"):
            return "journey"

        # Si une seule ville, ce sont des départs
        if entities.get("departure") or entities.get("arrival"):
            return "departures"

        return "unknown"

    def _handle_journey_query(self, query: str, result: Dict) -> Dict:
        """Traite une requête d'itinéraire."""
        # Extraire les entités
        entities = self.extractor.extract_travel_entities(query)
        departure_dt = self.extractor.extract_datetime(query)

        result["entities"] = {
            "departure": entities.get("departure"),
            "arrival": entities.get("arrival"),
            "datetime": departure_dt.strftime("%Y-%m-%d %H:%M") if departure_dt else None
        }

        if not entities.get("departure"):
            result["error"] = "Je n'ai pas trouvé la ville de départ."
            return result

        if not entities.get("arrival"):
            result["error"] = "Je n'ai pas trouvé la ville d'arrivée."
            return result

        # Résoudre les IDs des lieux
        from_id = self.api_client.get_place_id(entities["departure"])
        to_id = self.api_client.get_place_id(entities["arrival"])

        if not from_id:
            result["error"] = f"Ville non trouvée: {entities['departure']}"
            return result

        if not to_id:
            result["error"] = f"Ville non trouvée: {entities['arrival']}"
            return result

        # Rechercher les itinéraires
        journeys = self.api_client.search_journeys(from_id, to_id, departure_dt)

        if not journeys:
            result["error"] = "Aucun trajet trouvé pour cette recherche."
            return result

        result["journeys"] = journeys
        return result

    def _handle_departures_query(self, query: str, result: Dict) -> Dict:
        """Traite une requête de départs."""
        # Extraire la gare
        entities = self.extractor.extract_travel_entities(query)
        departure_dt = self.extractor.extract_datetime(query)

        # Chercher le nom de la gare dans la requête
        station_name = entities.get("departure") or entities.get("arrival")

        # Patterns spécifiques pour les gares
        gare_match = re.search(r"(?:à|de|depuis)\s+([\w\s-]+?)(?:\s+(?:gare|station|$|\?))", query, re.IGNORECASE)
        if gare_match:
            station_name = gare_match.group(1).strip()

        if not station_name:
            # Essayer de trouver un nom de gare directement
            gare_match = re.search(r"(montparnasse|lyon|gare de l'est|gare du nord|saint-lazare|austerlitz)", query.lower())
            if gare_match:
                station_name = gare_match.group(1).title()

        result["entities"] = {
            "station": station_name,
            "datetime": departure_dt.strftime("%Y-%m-%d %H:%M") if departure_dt else None
        }

        if not station_name:
            result["error"] = "Je n'ai pas trouvé le nom de la gare."
            return result

        # Chercher les gares correspondantes
        stations = self.api_client.search_stop_areas(station_name)

        if not stations:
            result["error"] = f"Gare non trouvée: {station_name}"
            return result

        # Prendre la première gare trouvée
        station = stations[0]
        result["entities"]["station_name"] = station["name"]

        # Obtenir les départs
        departures = self.api_client.get_departures(station["id"], departure_dt)

        if not departures:
            result["error"] = "Aucun départ trouvé pour cette gare."
            return result

        result["departures"] = departures
        return result

    def format_response(self, result: Dict) -> str:
        """
        Formate la réponse pour l'affichage.

        Args:
            result: Le résultat de process_query.

        Returns:
            Une chaîne formatée pour l'affichage.
        """
        lines = []

        if result.get("error"):
            return f"❌ {result['error']}"

        if result["intent"] == "journey":
            entities = result["entities"]
            departure_city = entities.get('departure', '').lower()
            arrival_city = entities.get('arrival', '').lower()

            lines.append(f"🚂 Trajets de {entities['departure']} à {entities['arrival']}")
            if entities.get("datetime"):
                lines.append(f"📅 Date: {entities['datetime']}")
            lines.append("-" * 50)

            for i, journey in enumerate(result["journeys"], 1):
                # Filtrer les sections pour n'afficher que les trains pertinents
                filtered_sections = self._filter_journey_sections(
                    journey["sections"], departure_city, arrival_city
                )

                # Recalculer le nombre de correspondances réel
                real_transfers = max(0, len(filtered_sections) - 1)

                lines.append(f"\n🎫 Option {i}:")

                # Utiliser les heures de la première et dernière section filtrée
                if filtered_sections:
                    first_section = filtered_sections[0]
                    last_section = filtered_sections[-1]
                    lines.append(f"   Départ: {first_section['departure_time']} → Arrivée: {last_section['arrival_time']}")
                else:
                    lines.append(f"   Départ: {journey['departure_time']} → Arrivée: {journey['arrival_time']}")

                lines.append(f"   Durée: {journey['duration']} min | Correspondances: {real_transfers}")

                # Détails des sections (trains)
                for section in filtered_sections:
                    train_info = f"{section.get('train_type', 'Train')} {section.get('train_number', '')}"
                    lines.append(f"   🚃 {train_info}: {section['from']} ({section['departure_time']}) → {section['to']} ({section['arrival_time']})")

        elif result["intent"] == "departures":
            entities = result["entities"]
            lines.append(f"🚉 Prochains départs - {entities.get('station_name', entities.get('station'))}")
            if entities.get("datetime"):
                lines.append(f"📅 À partir de: {entities['datetime']}")
            lines.append("-" * 50)

            for dep in result["departures"]:
                train_info = f"{dep.get('train_type', 'Train')} {dep.get('train_number', '')}".strip()
                lines.append(f"   {dep['departure_time']} | {train_info} → {dep.get('direction', 'Direction inconnue')}")

        return "\n".join(lines)

    def _filter_journey_sections(self, sections: list, departure_city: str, arrival_city: str) -> list:
        """
        Filtre les sections d'un trajet pour enlever les correspondances internes
        à la ville de départ ou d'arrivée (ex: RER entre gares de Paris).

        Pour un trajet Paris → Lille, on enlève les RER parisiens.
        Pour un trajet Lille → Toulouse (via Paris), on garde les correspondances parisiennes.

        Args:
            sections: Liste des sections du trajet
            departure_city: Ville de départ (en minuscules)
            arrival_city: Ville d'arrivée (en minuscules)

        Returns:
            Liste filtrée des sections pertinentes
        """
        # Garder uniquement les sections de transport public
        transport_sections = [s for s in sections if s.get("type") == "public_transport"]

        if not transport_sections:
            return []

        # Gares de la région parisienne à considérer comme "Paris"
        PARIS_REGION = {
            "paris", "massy", "chessy", "marne-la-vallée", "marne la vallée",
            "tremblay-en-france", "roissy", "cdg", "aéroport charles de gaulle",
            "la défense", "versailles", "saint-denis", "créteil", "vincennes",
            "nogent", "le bourget", "orly"
        }

        # Gares de la région lilloise à considérer comme "Lille"
        LILLE_REGION = {"lille", "villeneuve d'ascq", "roubaix", "tourcoing"}

        # Gares de la région lyonnaise
        LYON_REGION = {"lyon", "villeurbanne", "vénissieux", "saint-priest"}

        def normalize_city(city: str) -> str:
            """Normalise le nom de la ville pour les comparaisons."""
            city = city.lower().strip()
            # Vérifier les régions
            if city in PARIS_REGION or "paris" in city or "roissy" in city or "cdg" in city:
                return "paris"
            if city in LILLE_REGION:
                return "lille"
            if city in LYON_REGION:
                return "lyon"
            return city

        dep_normalized = normalize_city(departure_city)
        arr_normalized = normalize_city(arrival_city)

        # Trouver les villes intermédiaires traversées (hors départ/arrivée)
        intermediate_cities = set()
        for section in transport_sections:
            from_name = (section.get("from") or "").lower()
            to_name = (section.get("to") or "").lower()

            from_city = normalize_city(self._extract_city_from_station(from_name))
            to_city = normalize_city(self._extract_city_from_station(to_name))

            if from_city and from_city != dep_normalized and from_city != arr_normalized:
                intermediate_cities.add(from_city)
            if to_city and to_city != dep_normalized and to_city != arr_normalized:
                intermediate_cities.add(to_city)

        # S'il y a des villes intermédiaires significatives, on garde toutes les sections
        # (c'est un trajet avec changement de ville, ex: Lille → Paris → Toulouse)
        if intermediate_cities:
            return transport_sections

        # Sinon, c'est un trajet direct entre deux villes
        # On ne garde que les trains principaux (TGV, Intercités, etc.)
        main_train_types = {
            "TGV INOUI", "TGV", "OUIGO", "Intercités", "Intercités de nuit",
            "EUROSTAR", "THALYS", "ICE", "TER", "FRECCIAROSSA", "DB", "DB SNCF"
        }

        filtered = []
        for section in transport_sections:
            train_type = section.get("train_type", "")

            # Garder les trains longue distance
            if train_type in main_train_types:
                filtered.append(section)

        # Si on n'a rien gardé, prendre au moins la section la plus longue
        if not filtered and transport_sections:
            # Trier par durée implicite (différence entre heures)
            filtered = [transport_sections[0]]
            for section in transport_sections[1:]:
                if section.get("train_type") in main_train_types:
                    filtered = [section]
                    break

        return filtered

    def _extract_city_from_station(self, station_name: str) -> str:
        """
        Extrait le nom de la ville d'un nom de gare.
        Ex: "Paris Nord (Paris)" -> "paris"
            "Lille Flandres (Lille)" -> "lille"
            "gare du nord (paris)" -> "paris"
        """
        if not station_name:
            return ""

        # Chercher entre parenthèses
        match = re.search(r"\(([^)]+)\)", station_name)
        if match:
            return match.group(1).lower().strip()

        # Sinon, prendre le premier mot
        parts = station_name.split()
        if parts:
            return parts[0].lower().strip()

        return ""

        return "\n".join(lines)


def main():
    """Test de l'agent de voyage."""
    agent = TravelAgent()

    test_queries = [
        "Je veux aller de Paris à Lyon demain à 14h",
        "Itinéraire de Marseille à Bordeaux le 25 janvier",
        "Prochains départs à Montparnasse",
        "Train de Lille vers Strasbourg vendredi",
    ]

    for query in test_queries:
        print("\n" + "=" * 60)
        print(f"📝 Requête: {query}")
        print("=" * 60)

        result = agent.process_query(query)
        response = agent.format_response(result)
        print(response)


if __name__ == "__main__":
    main()
