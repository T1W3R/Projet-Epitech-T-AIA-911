import os
import csv
import unicodedata

class OrderValidator:
    def __init__(self, cities_csv_path=None):
        if cities_csv_path is None:
            base_dir = os.path.dirname(os.path.dirname(__file__))
            cities_csv_path = os.path.join(base_dir, "data", "communes.csv")

        self.stations = set()
        with open(cities_csv_path, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile, delimiter=',')
            for row in reader:
                city = row.get("nom_sans_accent")  # colonne sans accents
                if city:
                    self.stations.add(self._normalize(city))

    def _normalize(self, text):
        """Enlève les accents, met en minuscule et supprime les espaces"""
        return unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode().lower().strip()

    def validate(self, departure, destination):
        if not departure or not destination:
            return False

        dep_norm = self._normalize(departure)
        dest_norm = self._normalize(destination)

        if dep_norm == dest_norm:
            return False

        if dep_norm not in self.stations or dest_norm not in self.stations:
            return False

        return True