# Générateur de Dataset pour NER de Voyages

Ce projet génère un dataset pour entraîner un modèle NER (Named Entity Recognition) avec CamemBERT pour détecter les phrases décrivant des voyages entre gares françaises.

## Structure du projet

```
.
├── data/
│   └── gares-francaises.json    # Fichier JSON contenant les données des gares
├── dataset_generator.py          # Script principal de génération
├── requirements.txt              # Dépendances Python
└── README.md                     # Ce fichier
```

## Installation

```bash
pip install -r requirements.txt
``` 

## Utilisation

### Génération du dataset

```bash
python dataset_generator.py
```

Le script génère :
- **5000 exemples** de voyages simples (origine → destination)
- **2000 exemples** avec une étape intermédiaire
- **1500 exemples** avec plusieurs étapes intermédiaires
- **2000 exemples** hors-sujet (pour entraîner un classifieur)

Total : **10500 exemples** (par défaut)

**Fonctionnalités spéciales :**
- **Fautes de frappe** : ~30% des exemples pertinents contiennent des erreurs de frappe (~1% d'erreur) pour améliorer la robustesse
- **Données hors-sujet** : Phrases non pertinentes pour le NER, utiles pour entraîner un classifieur binaire

### Formats de sortie

Le dataset est sauvegardé dans deux formats :

1. **Format CoNLL** (`dataset/train.conll`) : Format standard pour le NER
   ```
   Je      O
   vais    O
   de      O
   Paris   B-ORIGIN
   à       O
   Lyon    B-DESTINATION
   .       O
   ```

2. **Format JSON** (`dataset/train.json`) : Format compatible avec HuggingFace
   ```json
   [
     {
       "tokens": ["Je", "vais", "de", "Paris", "à", "Lyon", "."],
       "ner_tags": ["O", "O", "O", "B-ORIGIN", "O", "B-DESTINATION", "O"],
       "is_relevant": true
     }
   ]
   ```
   Le champ `is_relevant` indique si la phrase est pertinente pour le NER (true) ou hors-sujet (false).

3. **Format Classification** (`dataset/classification.json`) : Format pour entraîner un classifieur binaire
   ```json
   [
     {
       "text": "Je veux aller de Paris à Lyon",
       "label": 1,
       "is_relevant": true
     }
   ]
   ```
   Utile pour entraîner un modèle qui détecte si une phrase est pertinente avant de passer au NER.

### Tags NER

Le modèle utilise le schéma BIO :
- `O` : Token non-étiqueté
- `B-ORIGIN` : Début d'une entité origine
- `I-ORIGIN` : Suite d'une entité origine
- `B-DESTINATION` : Début d'une entité destination
- `I-DESTINATION` : Suite d'une entité destination
- `B-STOP` : Début d'une étape intermédiaire
- `I-STOP` : Suite d'une étape intermédiaire

### Personnalisation

Vous pouvez modifier les paramètres dans `dataset_generator.py` :

```python
dataset, is_relevant_labels = generator.generate_dataset(
    num_simple=5000,           # Nombre d'exemples simples
    num_with_stops=2000,        # Nombre d'exemples avec une étape
    num_multiple_stops=1500,    # Nombre d'exemples avec plusieurs étapes
    num_off_topic=2000,         # Nombre d'exemples hors-sujet
    typo_rate=0.01              # Taux d'erreur pour les fautes de frappe (1%)
)
```

**Paramètres des fautes de frappe :**
- `typo_rate` : Taux d'erreur par caractère (défaut: 0.01 = 1%)
- Les fautes sont introduites dans ~30% des exemples pertinents
- Types d'erreurs : substitution, suppression, insertion, permutation de caractères

## Entraînement du modèle

Un script d'exemple complet est fourni pour entraîner le modèle NER avec CamemBERT :

```bash
python train_ner_example.py
```

Ce script :
1. Charge le dataset généré
2. Divise les données en train/validation (80/20)
3. Tokenise les données avec CamemBERT
4. Aligne les labels avec les tokens (gère les sous-mots BPE)
5. Entraîne le modèle avec HuggingFace Trainer
6. Évalue les performances

Le modèle entraîné sera sauvegardé dans `./ner_camembert_model/final/`

### Utilisation du modèle entraîné

```python
from transformers import AutoTokenizer, AutoModelForTokenClassification

# Charger le modèle entraîné
tokenizer = AutoTokenizer.from_pretrained("./ner_camembert_model/final")
model = AutoModelForTokenClassification.from_pretrained("./ner_camembert_model/final")

# Prédire sur une nouvelle phrase
sentence = "Je veux aller de Paris à Lyon"
inputs = tokenizer(sentence, return_tensors="pt", is_split_into_words=False)
outputs = model(**inputs)

# Décoder les prédictions
predictions = outputs.logits.argmax(dim=-1)[0]
tokens = tokenizer.convert_ids_to_tokens(inputs["input_ids"][0])
labels = [id2label[pred.item()] for pred in predictions]

for token, label in zip(tokens, labels):
    if token not in ['[CLS]', '[SEP]', '<pad>']:
        print(f"{token:20s} {label}")
```

## Structure des fichiers générés

```
dataset/
├── train.conll          # Format CoNLL (données pertinentes uniquement)
├── train.json           # Format JSON complet (avec is_relevant)
└── classification.json  # Format pour le classifieur binaire
```

## Architecture recommandée

Pour une meilleure performance, il est recommandé d'utiliser une architecture en deux étapes :

1. **Classifieur binaire** : Détecte si une phrase est pertinente pour le NER
   - Utilise `dataset/classification.json`
   - Entraîne un modèle de classification binaire (pertinent/non-pertinent)
   - Filtre les phrases hors-sujet avant le NER

2. **Modèle NER** : Extrait les entités des phrases pertinentes
   - Utilise `dataset/train.conll` ou `dataset/train.json` (filtré sur `is_relevant=true`)
   - Entraîne un modèle NER avec CamemBERT
   - Détecte les origines, destinations et étapes intermédiaires

Cette approche améliore les performances en évitant de traiter des phrases non pertinentes avec le modèle NER.
