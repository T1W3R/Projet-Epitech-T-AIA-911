# 🚂 Assistant de Voyage SNCF - NLP

Assistant intelligent de voyage SNCF qui utilise le traitement du langage naturel (NLP) pour interpréter vos demandes de trajets et départs en français.

## 📋 Description

Ce projet utilise **CamemBERT NER** pour extraire automatiquement les entités (villes, dates, heures) à partir de phrases en langage naturel et interroge l'**API SNCF** pour récupérer les informations de trajets.

### Fonctionnalités

- 🔍 Recherche de trajets entre deux villes
- 🕐 Affichage des prochains départs d'une gare
- 📅 Compréhension des dates relatives ("demain", "vendredi prochain", etc.)
- 🗣️ Interface en langage naturel

## 🛠️ Prérequis

- **Python** 3.8+
- **Clé API SNCF** (obtenue sur [https://numerique.sncf.com/](https://numerique.sncf.com/))

## 🚀 Installation

### 1. Cloner le projet

```bash
git clone <url-du-repo>
cd T-AIA-911-LIL_8
```

### 2. Créer un environnement virtuel (recommandé)

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS
source venv/bin/activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4. Configurer la clé API SNCF

Vous avez deux options :

**Option A - Variable d'environnement (recommandée) :**

```bash
# Windows PowerShell
$env:SNCF_API_KEY = "votre-cle-api"

# Windows CMD
set SNCF_API_KEY=votre-cle-api

# Linux/macOS
export SNCF_API_KEY="votre-cle-api"
```

**Option B - Modifier le fichier `config.py` :**

```python
SNCF_API_KEY = "votre-cle-api"
```

## ▶️ Lancer le projet

### Mode interactif

```bash
python main.py
```

Vous serez accueilli par une interface CLI interactive où vous pouvez poser vos questions.

### Mode requête unique

```bash
python main.py "Je veux aller de Paris à Lyon demain à 14h"
```

## 💬 Exemples de requêtes

```text
Je veux aller de Paris à Lyon demain à 14h
Trajet Marseille Bordeaux vendredi matin
Prochains départs à Montparnasse
Je pars de Lille pour aller à Strasbourg
Quels sont les trains de Nice à Toulouse ?
```

## 📁 Structure du projet

```
T-AIA-911-LIL_8/
├── main.py              # Point d'entrée principal (CLI)
├── config.py            # Configuration (API key, modèles)
├── requirements.txt     # Dépendances Python
├── ner/
│   ├── __init__.py
│   └── entity_extractor.py   # Extraction d'entités NER avec CamemBERT
└── resolver/
    ├── __init__.py
    ├── sncf_api.py           # Client API SNCF
    └── travel_agent.py       # Orchestrateur NLP
```

## 🔧 Technologies utilisées

| Technologie | Usage |
|-------------|-------|
| [CamemBERT NER](https://huggingface.co/Jean-Baptiste/camembert-ner) | Extraction d'entités nommées (villes) |
| [Transformers](https://huggingface.co/docs/transformers) | Framework NLP |
| [PyTorch](https://pytorch.org/) | Backend ML |
| [API SNCF](https://doc.navitia.io/) | Données de transport |

## ⚠️ Notes

- Le premier lancement peut prendre du temps car le modèle CamemBERT (~400 Mo) doit être téléchargé
- Une connexion internet est requise pour l'API SNCF et le téléchargement initial du modèle

## 📄 Licence

Projet Epitech - T-AIA-911
