"""
Module pour interagir avec l'API SNCF (Navitia).
Permet de rechercher des lieux et de résoudre les codes SNCF.
"""
import requests
from typing import Dict, List, Optional
from datetime import datetime
import config


class SNCFApiClient:
    """
    Client pour l'API SNCF basée sur Navitia.
    Documentation: https://doc.navitia.io/
    """

    def __init__(self, api_key: str = None):
        """
        Initialise le client API.

        Args:
            api_key: Clé API SNCF. Si non fournie, utilise la config.
        """
        self.api_key = api_key or config.SNCF_API_KEY
        self.base_url = config.SNCF_API_BASE_URL
        self.coverage = config.SNCF_COVERAGE
        self._session = requests.Session()
        self._session.auth = (self.api_key, "")

    def _make_request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """
        Effectue une requête à l'API SNCF.

        Args:
            endpoint: Point de terminaison de l'API.
            params: Paramètres de la requête.

        Returns:
            Réponse JSON ou None en cas d'erreur.
        """
        url = f"{self.base_url}/coverage/{self.coverage}/{endpoint}"

        try:
            response = self._session.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 401:
                print("⚠ Erreur d'authentification: Vérifiez votre clé API SNCF")
            else:
                print(f"⚠ Erreur HTTP {response.status_code}: {e}")
            return None
        except requests.exceptions.RequestException as e:
            print(f"⚠ Erreur de requête: {e}")
            return None

    def search_places(self, query: str, type_filter: List[str] = None) -> List[Dict]:
        """
        Recherche des lieux par nom.

        Args:
            query: Nom du lieu à rechercher (ex: "Paris", "Lyon Part Dieu")
            type_filter: Types de lieux à filtrer (ex: ["stop_area", "administrative_region"])

        Returns:
            Liste des lieux correspondants.
        """
        params = {"q": query}
        if type_filter:
            params["type[]"] = type_filter

        result = self._make_request("places", params)

        if result and "places" in result:
            return result["places"]
        return []

    def get_place_id(self, city_name: str) -> Optional[str]:
        """
        Obtient l'identifiant SNCF d'une ville.

        Args:
            city_name: Nom de la ville.

        Returns:
            Identifiant au format "admin:fr:XXXXX" ou "stop_area:SNCF:XXXXX".
        """
        places = self.search_places(city_name)

        if not places:
            return None

        city_lower = city_name.lower().strip()

        # Fonction pour vérifier si le nom correspond bien
        def is_exact_match(place_name: str) -> bool:
            """Vérifie si le nom du lieu correspond exactement à la recherche."""
            name_lower = place_name.lower()
            # Match exact ou le nom commence par la ville recherchée
            return (
                name_lower == city_lower or
                name_lower.startswith(city_lower + " ") or
                name_lower.startswith(city_lower + "-") or
                f"({city_lower})" in name_lower or
                # Pour les gares principales (ex: "Lille Flandres", "Lille Europe")
                name_lower.split()[0] == city_lower if name_lower else False
            )

        # Fonction pour scorer la pertinence d'une gare
        def score_stop_area(stop_area: Dict) -> int:
            """Score les gares par importance (grandes gares en premier)."""
            name = stop_area.get("name", "").lower()
            label = stop_area.get("label", "").lower()

            score = 0
            # Bonus pour correspondance exacte du nom de ville
            if is_exact_match(name) or is_exact_match(label):
                score += 100

            # Bonus pour les grandes gares
            important_keywords = ["flandres", "europe", "part dieu", "perrache",
                                  "saint-charles", "montparnasse", "gare de lyon",
                                  "nord", "est", "austerlitz", "saint-lazare"]
            for kw in important_keywords:
                if kw in name or kw in label:
                    score += 50
                    break

            # Malus pour les petites villes qui ressemblent (ex: Lillers vs Lille)
            if not is_exact_match(name) and not is_exact_match(label):
                score -= 200

            return score

        # Chercher d'abord les stop_areas (gares) avec le meilleur score
        stop_areas = []
        for place in places:
            if place.get("embedded_type") == "stop_area":
                stop_area = place.get("stop_area", {})
                stop_area["_score"] = score_stop_area(stop_area)
                stop_areas.append(stop_area)

        # Trier par score décroissant
        stop_areas.sort(key=lambda x: x.get("_score", 0), reverse=True)

        # Prendre la meilleure gare si elle a un score positif
        if stop_areas and stop_areas[0].get("_score", 0) > 0:
            return stop_areas[0].get("id")

        # Sinon, chercher une région administrative correspondante
        for place in places:
            if place.get("embedded_type") == "administrative_region":
                admin = place.get("administrative_region", {})
                admin_name = admin.get("name", "")
                if is_exact_match(admin_name):
                    return admin.get("id")

        # Fallback: prendre la première gare avec correspondance exacte
        for place in places:
            if place.get("embedded_type") == "stop_area":
                stop_area = place.get("stop_area", {})
                if is_exact_match(stop_area.get("name", "")) or is_exact_match(stop_area.get("label", "")):
                    return stop_area.get("id")

        # Dernier recours: première région administrative
        for place in places:
            if place.get("embedded_type") == "administrative_region":
                return place.get("administrative_region", {}).get("id")


        return None

    def get_place_details(self, city_name: str) -> Optional[Dict]:
        """
        Obtient les détails complets d'un lieu.

        Args:
            city_name: Nom de la ville.

        Returns:
            Dictionnaire avec les détails du lieu.
        """
        places = self.search_places(city_name)

        if not places:
            return None

        first = places[0]
        embedded_type = first.get("embedded_type")

        return {
            "name": first.get("name"),
            "id": first.get(embedded_type, {}).get("id") if embedded_type else None,
            "type": embedded_type,
            "quality": first.get("quality", 0),
            "raw": first
        }

    def search_stop_areas(self, city_name: str) -> List[Dict]:
        """
        Recherche les gares d'une ville.

        Args:
            city_name: Nom de la ville.

        Returns:
            Liste des gares trouvées.
        """
        places = self.search_places(city_name, type_filter=["stop_area"])

        stop_areas = []
        for place in places:
            if place.get("embedded_type") == "stop_area":
                stop_area = place.get("stop_area", {})
                stop_areas.append({
                    "id": stop_area.get("id"),
                    "name": stop_area.get("name"),
                    "label": stop_area.get("label"),
                    "coord": stop_area.get("coord"),
                })

        return stop_areas

    def search_journeys(
        self,
        from_id: str,
        to_id: str,
        departure_datetime: datetime = None,
        count: int = 5
    ) -> List[Dict]:
        """
        Recherche des itinéraires entre deux lieux.

        Args:
            from_id: Identifiant du lieu de départ (ex: "admin:fr:75056")
            to_id: Identifiant du lieu d'arrivée (ex: "admin:fr:69123")
            departure_datetime: Date/heure de départ (défaut: maintenant)
            count: Nombre de résultats à retourner

        Returns:
            Liste des trajets trouvés.
        """
        if departure_datetime is None:
            departure_datetime = datetime.now()

        # Format datetime pour l'API: YYYYMMDDTHHMMSS
        dt_str = departure_datetime.strftime("%Y%m%dT%H%M%S")

        params = {
            "from": from_id,
            "to": to_id,
            "datetime": dt_str,
            "count": count
        }

        result = self._make_request("journeys", params)

        if not result or "journeys" not in result:
            return []

        journeys = []
        for journey in result["journeys"]:
            # Parser les informations du trajet
            sections = []
            for section in journey.get("sections", []):
                section_info = {
                    "type": section.get("type"),
                    "mode": section.get("mode"),
                    "from": section.get("from", {}).get("name"),
                    "to": section.get("to", {}).get("name"),
                    "departure_time": self._parse_datetime(section.get("departure_date_time")),
                    "arrival_time": self._parse_datetime(section.get("arrival_date_time")),
                }
                # Infos transport si disponible
                if "display_informations" in section:
                    display = section["display_informations"]
                    section_info["train_type"] = display.get("commercial_mode")
                    section_info["train_number"] = display.get("headsign")
                    section_info["direction"] = display.get("direction")
                sections.append(section_info)

            journeys.append({
                "departure_time": self._parse_datetime(journey.get("departure_date_time")),
                "arrival_time": self._parse_datetime(journey.get("arrival_date_time")),
                "duration": journey.get("duration", 0) // 60,  # en minutes
                "nb_transfers": journey.get("nb_transfers", 0),
                "sections": sections,
                "type": journey.get("type"),
            })

        return journeys

    def get_departures(
        self,
        stop_area_id: str,
        departure_datetime: datetime = None,
        count: int = 10
    ) -> List[Dict]:
        """
        Obtient les prochains départs d'une gare.

        Args:
            stop_area_id: Identifiant de la zone d'arrêt (ex: "stop_area:SNCF:87391003")
            departure_datetime: Date/heure à partir de laquelle chercher
            count: Nombre de résultats

        Returns:
            Liste des prochains départs.
        """
        if departure_datetime is None:
            departure_datetime = datetime.now()

        dt_str = departure_datetime.strftime("%Y%m%dT%H%M%S")

        endpoint = f"stop_areas/{stop_area_id}/departures"
        params = {
            "datetime": dt_str,
            "count": count
        }

        result = self._make_request(endpoint, params)

        if not result or "departures" not in result:
            return []

        departures = []
        for dep in result["departures"]:
            stop_point = dep.get("stop_point", {})
            display = dep.get("display_informations", {})
            stop_datetime = dep.get("stop_date_time", {})

            departures.append({
                "departure_time": self._parse_datetime(stop_datetime.get("departure_date_time")),
                "train_type": display.get("commercial_mode"),
                "train_number": display.get("headsign"),
                "direction": display.get("direction"),
                "network": display.get("network"),
                "stop_name": stop_point.get("name"),
            })

        return departures

    def _parse_datetime(self, dt_str: str) -> Optional[str]:
        """Parse une datetime de l'API au format lisible."""
        if not dt_str:
            return None
        try:
            # Format API: YYYYMMDDTHHMMSS
            dt = datetime.strptime(dt_str, "%Y%m%dT%H%M%S")
            return dt.strftime("%H:%M")
        except ValueError:
            return dt_str


def main():
    """Test du client API SNCF."""
    client = SNCFApiClient()

    print("\n" + "=" * 60)
    print("Test du client API SNCF")
    print("=" * 60 + "\n")

    # Test de recherche de lieux
    test_cities = ["Paris", "Lyon", "Marseille", "Lille"]

    for city in test_cities:
        print(f"\nRecherche: {city}")
        details = client.get_place_details(city)
        if details:
            print(f"  → Nom: {details['name']}")
            print(f"  → ID: {details['id']}")
            print(f"  → Type: {details['type']}")
        else:
            print("  → Aucun résultat")

    # Test des gares
    print("\n\nGares à Paris:")
    stations = client.search_stop_areas("Paris")
    for station in stations[:5]:
        print(f"  - {station['name']} ({station['id']})")


if __name__ == "__main__":
    main()
