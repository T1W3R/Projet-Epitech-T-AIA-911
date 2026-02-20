# nlp/role_assigner.py
import spacy

class RoleAssigner:
    def __init__(self):
        # Charger le modèle français pour les dépendances
        self.nlp = spacy.load("fr_core_news_md")

        # Quelques mots clés simples pour départ / destination
        self.departure_markers = ["depuis", "de"]
        self.destination_markers = ["à", "vers", "pour", "jusqu'à"]

    def assign(self, sentence: str, locations: list):
        """
        Assigne le départ à l'arrivée en fonction des éléments linguistiques
        """
        if not locations or len(locations) == 1:
            # Si une seule ville détectée, on ne peut pas déterminer
            return None, None

        doc = self.nlp(sentence)
        dep = None
        dest = None

        # Chercher des indices de départ/destination
        for token in doc:
            token_lower = token.text.lower()
            if token_lower in self.departure_markers:
                # Le prochain nom propre GPE/LOC après ce mot est le départ
                for child in token.rights:
                    if child.ent_type_ in ["LOC", "GPE"]:
                        dep = child.text
                        break
            if token_lower in self.destination_markers:
                for child in token.rights:
                    if child.ent_type_ in ["LOC", "GPE"]:
                        dest = child.text
                        break

        # Si pas trouvé via les indices, fallback à la position dans la phrase
        if not dep:
            dep = locations[0]
        if not dest and len(locations) > 1:
            dest = locations[1]
        return dep, dest