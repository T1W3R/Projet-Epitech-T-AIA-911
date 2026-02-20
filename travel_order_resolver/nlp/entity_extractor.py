import spacy


class EntityExtractor:
    def __init__(self):
        # Chargement du modèle français
        self.nlp = spacy.load("fr_core_news_md")

    def extract(self, sentence: str):
        """
        Etraction de entités géographiques depuis une phrase donnée
        Retoune une liste de localisations s'il y a détections
        """

        doc = self.nlp(sentence)
        locations = []

        for ent in doc.ents:
            # GPE = geopolitical entity (ville, pays)
            # LOC = location
            if ent.label_ in ["LOC", "GPE"]:
                locations.append(ent.text)

        return locations