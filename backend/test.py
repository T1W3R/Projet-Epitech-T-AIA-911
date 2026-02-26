import backend.database
from backend.nlp.parser import parse_trip_with_stations, parse_trip

tests = [
    "Je veux aller de Paris à Lyon",
    "Je pars du 7e arrondissement de Lyon pour Marseille",
    "trajet lavaur vers paris",
    "je vais à paris",
    "train de marseille pour lyon",
    "je pars du rhone pour paris",
    "trajet paris marseille",
    "je pars de paris 3e arrondissement vers lyon",
    # Villes du Nord (petites villes)
    "trajet de Maubeuge à Valenciennes",
    "train depuis Bethune vers Lille",
    # Lyon / gare de Lyon / ville de Lyon
    "je veux aller à la ville de Lyon",
    "trajet de Paris à la gare de Lyon",
    "de Lyon à Marseille",
]

for t in tests:
    print("\nPhrase :", t)
    result = parse_trip_with_stations(t)
    print("Résultat :", result)
