"""
Configuration pour l'application NLP de recherche de trajets SNCF
"""
import os

# Clé API SNCF - À remplacer par votre clé ou définir via variable d'environnement
SNCF_API_KEY = os.getenv("SNCF_API_KEY", "bb8c6b16-007a-489c-997f-ede803bccd1b")

# URL de base de l'API SNCF
SNCF_API_BASE_URL = "https://api.sncf.com/v1"

# Coverage par défaut
SNCF_COVERAGE = "sncf"

# Modèle NER pour l'extraction d'entités
NER_MODEL = "Jean-Baptiste/camembert-ner"

# Chemin vers le modèle fine-tuné (si disponible)
FINETUNED_MODEL_PATH = "models/camembert-ner-travel"
