"""
Générateur de dataset pour NER avec CamemBERT
Génère des phrases décrivant des voyages entre gares françaises
"""

import json
import random
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path

try:
    from transformers import AutoTokenizer
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    print("Warning: transformers non disponible. Utilisation de la tokenisation simple.")


@dataclass
class Gare:
    """Représente une gare"""
    nom: str
    libellecourt: str
    codeinsee: str


class DatasetGenerator:
    """Générateur de dataset pour détecter les voyages entre gares"""
    
    def __init__(self, json_path: str = "assets/gares-francaises.json", use_camembert_tokenizer: bool = True):
        """Initialise le générateur avec les données des gares"""
        with open(json_path, 'r', encoding='utf-8') as f:
            gares_data = json.load(f)
        
        self.gares = [Gare(
            nom=gare['nom'],
            libellecourt=gare['libellecourt'],
            codeinsee=gare['codeinsee']
        ) for gare in gares_data]
        
        # Initialiser le tokenizer CamemBERT si disponible
        self.tokenizer = None
        if use_camembert_tokenizer and TRANSFORMERS_AVAILABLE:
            try:
                self.tokenizer = AutoTokenizer.from_pretrained("dbmdz/camembert-base")
                print("Tokenizer CamemBERT chargé avec succès.")
            except Exception as e:
                print(f"Impossible de charger le tokenizer CamemBERT: {e}")
                print("Utilisation de la tokenisation simple.")
                self.tokenizer = None
        
        # Templates de phrases pour générer des exemples variés
        self.templates_simple = [
            "Je veux aller de {origin} à {destination}.",
            "Je souhaite me rendre de {origin} vers {destination}.",
            "Je dois voyager de {origin} à {destination}.",
            "Je vais de {origin} à {destination}.",
            "Je prends le train de {origin} pour aller à {destination}.",
            "Je cherche un billet de {origin} à {destination}.",
            "Je veux réserver un trajet de {origin} à {destination}.",
            "Je dois me rendre de {origin} à {destination}.",
            "Je voyage de {origin} à {destination}.",
            "Je partirai de {origin} pour arriver à {destination}.",
            "Mon trajet va de {origin} à {destination}.",
            "Je souhaite partir de {origin} et arriver à {destination}.",
            "Je vais prendre le train de {origin} jusqu'à {destination}.",
            "Je cherche un voyage de {origin} à {destination}.",
            "Je veux un trajet de {origin} à {destination}.",
        ]
        
        self.templates_avec_etapes = [
            "Je vais de {origin} à {destination} en passant par {stops}.",
            "Je voyage de {origin} vers {destination} avec une escale à {stops}.",
            "Je dois aller de {origin} à {destination} en faisant étape à {stops}.",
            "Mon trajet part de {origin}, passe par {stops}, et arrive à {destination}.",
            "Je vais de {origin} à {destination} en transitant par {stops}.",
            "Je souhaite voyager de {origin} à {destination} avec un arrêt à {stops}.",
            "Je prends le train de {origin} à {destination} en passant par {stops}.",
            "Je veux aller de {origin} à {destination} via {stops}.",
            "Mon voyage commence à {origin}, continue par {stops}, et se termine à {destination}.",
            "Je dois me rendre de {origin} à {destination} en faisant une halte à {stops}.",
            "Je vais de {origin} à {destination} avec une correspondance à {stops}.",
            "Je voyage de {origin} vers {destination} en transitant par {stops}.",
        ]
        
        self.templates_multiple_etapes = [
            "Je vais de {origin} à {destination} en passant par {stops}.",
            "Mon trajet part de {origin}, passe par {stops}, et arrive à {destination}.",
            "Je voyage de {origin} vers {destination} avec des escales à {stops}.",
            "Je dois aller de {origin} à {destination} en faisant des étapes à {stops}.",
            "Je vais de {origin} à {destination} en transitant par {stops}.",
            "Mon voyage commence à {origin}, continue par {stops}, et se termine à {destination}.",
        ]
        
        # Templates pour phrases hors-sujet (non pertinentes pour le NER)
        self.templates_hors_sujet = [
            "Quel temps fait-il aujourd'hui ?",
            "Je voudrais réserver une table pour deux personnes.",
            "Quelle est la recette du gâteau au chocolat ?",
            "Je cherche un bon restaurant dans le quartier.",
            "Comment puis-je apprendre le français ?",
            "Quel est le meilleur film à voir ce week-end ?",
            "Je dois acheter du pain et du lait.",
            "Quelle est l'adresse de la bibliothèque ?",
            "Je voudrais savoir l'heure d'ouverture du magasin.",
            "Comment faire pour réparer mon vélo ?",
            "Quel est le prix de ce produit ?",
            "Je cherche un médecin généraliste.",
            "Quelle est la météo prévue pour demain ?",
            "Je dois appeler mon ami ce soir.",
            "Comment préparer un bon repas ?",
            "Quel est le numéro de téléphone de l'hôtel ?",
            "Je voudrais savoir les horaires de la piscine.",
            "Comment puis-je améliorer mon anglais ?",
            "Quelle est la meilleure façon de cuisiner ?",
            "Je cherche un livre intéressant à lire.",
            "Quel est le code postal de cette ville ?",
            "Je dois faire mes courses ce matin.",
            "Comment fonctionne cette application ?",
            "Quelle est la distance entre deux points ?",
            "Je voudrais connaître les tarifs.",
            "Comment puis-je contacter le service client ?",
            "Quel est le meilleur moment pour visiter ?",
            "Je cherche des informations sur ce sujet.",
            "Comment faire pour résoudre ce problème ?",
            "Quelle est la durée de validité ?",
            "Je dois prendre rendez-vous chez le dentiste.",
            "Comment utiliser ce nouvel appareil ?",
            "Quel est le meilleur moyen de transport ?",
            "Je voudrais savoir comment procéder.",
            "Quelle est la procédure à suivre ?",
            "Je cherche des conseils pour améliorer.",
            "Comment puis-je obtenir plus d'informations ?",
            "Quel est le délai de livraison ?",
            "Je dois vérifier mes emails.",
            "Comment faire pour s'inscrire ?",
        ]
    
    def introduce_typos(self, text: str, error_rate: float = 0.01) -> str:
        """
        Introduit des fautes de frappe dans le texte avec un taux d'erreur donné
        Types d'erreurs : substitution, suppression, insertion, permutation
        """
        if error_rate <= 0 or len(text) == 0:
            return text
        
        # Calculer le nombre d'erreurs basé sur le nombre de caractères modifiables
        modifiable_chars = [c for c in text if c.isalnum()]
        num_errors = max(1, int(len(modifiable_chars) * error_rate))
        
        if num_errors == 0:
            return text
        
        result = list(text)
        modifications = []
        
        # Trouver les positions modifiables
        modifiable_positions = [i for i, c in enumerate(result) if c.isalnum()]
        
        if len(modifiable_positions) < num_errors:
            num_errors = len(modifiable_positions)
        
        if num_errors == 0:
            return text
        
        # Sélectionner les positions à modifier (sans répétition)
        positions_to_modify = random.sample(modifiable_positions, num_errors)
        positions_to_modify.sort(reverse=True)  # Traiter de la fin vers le début pour éviter les problèmes d'index
        
        for pos in positions_to_modify:
            if pos >= len(result):
                continue
                
            error_type = random.choice(['substitute', 'delete', 'insert', 'swap'])
            char = result[pos]
            
            if error_type == 'substitute' and char.isalpha():
                # Remplacer par une lettre proche sur le clavier
                keyboard_map = {
                    'a': 'sqw', 'e': 'wrsdf', 'i': 'ujklo', 'o': 'iklp',
                    'u': 'yhjkl', 'r': 'etdfg', 't': 'rydfgh', 's': 'awedxz',
                    'd': 'serfcx', 'f': 'drtgcv', 'g': 'ftyhbv', 'h': 'gtyujn',
                    'j': 'huyikm', 'k': 'juiol', 'l': 'kiop', 'z': 'asx',
                    'x': 'zsdc', 'c': 'xdfv', 'v': 'cfgb', 'b': 'vghn',
                    'n': 'bhjm', 'm': 'njk'
                }
                if char.lower() in keyboard_map:
                    replacement = random.choice(keyboard_map[char.lower()])
                    result[pos] = replacement.upper() if char.isupper() else replacement
                else:
                    # Remplacer par une lettre aléatoire proche
                    replacement = random.choice('abcdefghijklmnopqrstuvwxyz')
                    result[pos] = replacement.upper() if char.isupper() else replacement
            
            elif error_type == 'delete' and len(result) > 1:
                # Supprimer le caractère
                result.pop(pos)
            
            elif error_type == 'insert' and char.isalpha():
                # Insérer un caractère aléatoire
                insert_char = random.choice('abcdefghijklmnopqrstuvwxyz')
                result.insert(pos, insert_char)
            
            elif error_type == 'swap' and pos < len(result) - 1 and result[pos + 1].isalnum():
                # Échanger avec le caractère suivant
                result[pos], result[pos + 1] = result[pos + 1], result[pos]
        
        return ''.join(result)
    
    def tokenize_sentence(self, sentence: str) -> List[str]:
        """Tokenise une phrase en utilisant le tokenizer CamemBERT ou une méthode simple"""
        if self.tokenizer is not None:
            # Utiliser le tokenizer CamemBERT (conserve les tokens BPE avec ##)
            tokens = self.tokenizer.tokenize(sentence)
            return tokens
        else:
            # Tokenisation simple (séparer par espaces et ponctuation)
            import re
            # Séparer les mots et la ponctuation
            tokens = re.findall(r'\w+|[^\w\s]', sentence)
            return tokens
    
    def annotate_sentence(self, sentence: str, origin: str, destination: str, stops: List[str] = None) -> List[Tuple[str, str]]:
        """
        Annote une phrase avec les tags BIO pour le NER
        Retourne une liste de tuples (token, tag)
        Tags: O, B-ORIGIN, I-ORIGIN, B-DESTINATION, I-DESTINATION, B-STOP, I-STOP
        """
        if stops is None:
            stops = []
        
        tokens = self.tokenize_sentence(sentence)
        annotations = ['O'] * len(tokens)
        
        # Tokeniser les noms d'entités de la même manière
        def tokenize_entity(entity_name: str) -> List[str]:
            if self.tokenizer is not None:
                entity_tokens = self.tokenizer.tokenize(entity_name)
                return entity_tokens
            else:
                import re
                return re.findall(r'\w+', entity_name.lower())
        
        # Fonction pour trouver et annoter une entité dans les tokens
        def annotate_entity(tokens: List[str], entity_name: str, tag_prefix: str, annotations: List[str]):
            entity_tokens = tokenize_entity(entity_name)
            if not entity_tokens:
                return
            
            # Normaliser les tokens pour la comparaison (enlever ## pour la comparaison mais garder pour l'output)
            tokens_normalized = [t.replace('##', '').lower().strip('.,!?;:') for t in tokens]
            entity_tokens_normalized = [t.replace('##', '').lower() for t in entity_tokens]
            
            for i in range(len(tokens)):
                # Vérifier si l'entité commence à cette position
                if i + len(entity_tokens_normalized) <= len(tokens):
                    match = True
                    for j, entity_token in enumerate(entity_tokens_normalized):
                        token_normalized = tokens_normalized[i + j]
                        # Comparaison flexible pour gérer les variations de tokenisation
                        if entity_token not in token_normalized and token_normalized not in entity_token:
                            # Vérifier aussi avec les tokens originaux (pour gérer les cas avec ##)
                            if self.tokenizer is not None:
                                orig_token = tokens[i + j].replace('##', '').lower()
                                orig_entity = entity_tokens[j].replace('##', '').lower()
                                if orig_entity not in orig_token and orig_token not in orig_entity:
                                    match = False
                                    break
                            else:
                                match = False
                                break
                    
                    if match:
                        annotations[i] = f'B-{tag_prefix}'
                        for j in range(1, len(entity_tokens_normalized)):
                            if i + j < len(annotations):
                                annotations[i + j] = f'I-{tag_prefix}'
                        break
        
        # Annoter l'origine
        annotate_entity(tokens, origin, 'ORIGIN', annotations)
        
        # Annoter la destination
        annotate_entity(tokens, destination, 'DESTINATION', annotations)
        
        # Annoter les étapes intermédiaires
        for stop in stops:
            annotate_entity(tokens, stop, 'STOP', annotations)
        
        return list(zip(tokens, annotations))
    
    def generate_simple_trip(self, num_examples: int = 5000) -> List[List[Tuple[str, str]]]:
        """Génère des exemples de voyages simples (origine -> destination)"""
        examples = []
        
        for _ in range(num_examples):
            origin_gare = random.choice(self.gares)
            destination_gare = random.choice(self.gares)
            
            # Éviter que l'origine et la destination soient identiques
            while destination_gare.nom == origin_gare.nom:
                destination_gare = random.choice(self.gares)
            
            template = random.choice(self.templates_simple)
            sentence = template.format(
                origin=origin_gare.nom,
                destination=destination_gare.nom
            )
            
            annotated = self.annotate_sentence(
                sentence,
                origin_gare.nom,
                destination_gare.nom
            )
            
            examples.append(annotated)
        
        return examples
    
    def generate_trip_with_stops(self, num_examples: int = 2000) -> List[List[Tuple[str, str]]]:
        """Génère des exemples de voyages avec une étape intermédiaire"""
        examples = []
        
        for _ in range(num_examples):
            origin_gare = random.choice(self.gares)
            destination_gare = random.choice(self.gares)
            stop_gare = random.choice(self.gares)
            
            # Éviter les doublons
            while (destination_gare.nom == origin_gare.nom or 
                   stop_gare.nom == origin_gare.nom or 
                   stop_gare.nom == destination_gare.nom):
                stop_gare = random.choice(self.gares)
            
            template = random.choice(self.templates_avec_etapes)
            sentence = template.format(
                origin=origin_gare.nom,
                destination=destination_gare.nom,
                stops=stop_gare.nom
            )
            
            annotated = self.annotate_sentence(
                sentence,
                origin_gare.nom,
                destination_gare.nom,
                [stop_gare.nom]
            )
            
            examples.append(annotated)
        
        return examples
    
    def generate_off_topic_sentences(self, num_examples: int = 2000) -> List[List[Tuple[str, str]]]:
        """Génère des exemples de phrases hors-sujet (non pertinentes pour le NER)"""
        examples = []
        
        for _ in range(num_examples):
            template = random.choice(self.templates_hors_sujet)
            sentence = template
            
            # Tokeniser la phrase
            tokens = self.tokenize_sentence(sentence)
            # Tous les tokens sont 'O' car pas d'entités à détecter
            annotations = ['O'] * len(tokens)
            
            examples.append(list(zip(tokens, annotations)))
        
        return examples
    
    def generate_trip_multiple_stops(self, num_examples: int = 1500) -> List[List[Tuple[str, str]]]:
        """Génère des exemples de voyages avec plusieurs étapes intermédiaires"""
        examples = []
        
        for _ in range(num_examples):
            origin_gare = random.choice(self.gares)
            destination_gare = random.choice(self.gares)
            
            # Générer 2-3 étapes intermédiaires
            num_stops = random.randint(2, 3)
            stop_gares = []
            used_names = {origin_gare.nom, destination_gare.nom}
            
            for _ in range(num_stops):
                stop_gare = random.choice(self.gares)
                while stop_gare.nom in used_names:
                    stop_gare = random.choice(self.gares)
                stop_gares.append(stop_gare)
                used_names.add(stop_gare.nom)
            
            template = random.choice(self.templates_multiple_etapes)
            stops_str = ', '.join([gare.nom for gare in stop_gares[:-1]]) + ' et ' + stop_gares[-1].nom
            sentence = template.format(
                origin=origin_gare.nom,
                destination=destination_gare.nom,
                stops=stops_str
            )
            
            annotated = self.annotate_sentence(
                sentence,
                origin_gare.nom,
                destination_gare.nom,
                [gare.nom for gare in stop_gares]
            )
            
            examples.append(annotated)
        
        return examples
    
    def generate_dataset(self, num_simple: int = 5000, num_with_stops: int = 2000, 
                        num_multiple_stops: int = 1500, num_off_topic: int = 2000,
                        typo_rate: float = 0.01) -> Tuple[List[List[Tuple[str, str]]], List[bool]]:
        """
        Génère un dataset complet avec données pertinentes et hors-sujet
        Retourne (dataset, labels_is_relevant)
        """
        print(f"Génération de {num_simple} exemples simples...")
        simple = self.generate_simple_trip(num_simple)
        simple_labels = [True] * len(simple)
        
        print(f"Génération de {num_with_stops} exemples avec une étape...")
        with_stops = self.generate_trip_with_stops(num_with_stops)
        with_stops_labels = [True] * len(with_stops)
        
        print(f"Génération de {num_multiple_stops} exemples avec plusieurs étapes...")
        multiple_stops = self.generate_trip_multiple_stops(num_multiple_stops)
        multiple_stops_labels = [True] * len(multiple_stops)
        
        print(f"Génération de {num_off_topic} exemples hors-sujet...")
        off_topic = self.generate_off_topic_sentences(num_off_topic)
        off_topic_labels = [False] * len(off_topic)
        
        # Combiner tous les exemples
        dataset = simple + with_stops + multiple_stops + off_topic
        labels = simple_labels + with_stops_labels + multiple_stops_labels + off_topic_labels
        
        # Introduire des fautes de frappe dans une partie des exemples pertinents
        if typo_rate > 0:
            print(f"Introduction de fautes de frappe (~{typo_rate*100:.1f}% d'erreur)...")
            num_with_typos = int(len(simple + with_stops + multiple_stops) * 0.3)  # 30% des exemples pertinents
            indices_with_typos = random.sample(
                range(len(simple + with_stops + multiple_stops)), 
                num_with_typos
            )
            
            for idx in indices_with_typos:
                # Reconstruire la phrase originale depuis les tokens
                tokens = [token for token, _ in dataset[idx]]
                if self.tokenizer is not None:
                    # Détokeniser pour avoir la phrase originale
                    sentence = self.tokenizer.convert_tokens_to_string(tokens)
                else:
                    sentence = ' '.join(tokens)
                
                # Introduire des fautes de frappe
                sentence_with_typos = self.introduce_typos(sentence, error_rate=typo_rate)
                
                # Re-tokeniser et ré-annoter
                origin = None
                destination = None
                stops = []
                
                # Extraire les entités depuis les annotations originales
                original_tags = [tag for _, tag in dataset[idx]]
                original_tokens = [token for token, _ in dataset[idx]]
                
                # Trouver les entités dans les tokens originaux
                current_entity = None
                entity_tokens = []
                for i, (token, tag) in enumerate(zip(original_tokens, original_tags)):
                    if tag.startswith('B-'):
                        if current_entity:
                            # Sauvegarder l'entité précédente
                            entity_name = ' '.join(entity_tokens).replace('##', '')
                            if current_entity == 'ORIGIN':
                                origin = entity_name
                            elif current_entity == 'DESTINATION':
                                destination = entity_name
                            elif current_entity == 'STOP':
                                stops.append(entity_name)
                        current_entity = tag.split('-')[1]
                        entity_tokens = [token]
                    elif tag.startswith('I-'):
                        entity_tokens.append(token)
                    else:
                        if current_entity:
                            entity_name = ' '.join(entity_tokens).replace('##', '')
                            if current_entity == 'ORIGIN':
                                origin = entity_name
                            elif current_entity == 'DESTINATION':
                                destination = entity_name
                            elif current_entity == 'STOP':
                                stops.append(entity_name)
                            current_entity = None
                            entity_tokens = []
                
                # Dernière entité
                if current_entity:
                    entity_name = ' '.join(entity_tokens).replace('##', '')
                    if current_entity == 'ORIGIN':
                        origin = entity_name
                    elif current_entity == 'DESTINATION':
                        destination = entity_name
                    elif current_entity == 'STOP':
                        stops.append(entity_name)
                
                # Ré-annoter avec la phrase contenant des fautes
                # Utiliser les noms originaux même s'ils ont des fautes dans la phrase
                if origin and destination:
                    # Essayer d'annoter avec les noms originaux (le matching flexible devrait gérer les fautes)
                    dataset[idx] = self.annotate_sentence(sentence_with_typos, origin, destination, stops)
        
        # Mélanger le dataset
        combined = list(zip(dataset, labels))
        random.shuffle(combined)
        dataset, labels = zip(*combined)
        
        return list(dataset), list(labels)
    
    def save_conll_format(self, dataset: List[List[Tuple[str, str]]], output_path: str):
        """Sauvegarde le dataset au format CoNLL (standard pour NER)"""
        with open(output_path, 'w', encoding='utf-8') as f:
            for example in dataset:
                for token, tag in example:
                    f.write(f"{token}\t{tag}\n")
                f.write("\n")  # Ligne vide entre les phrases
    
    def save_json_format(self, dataset: List[List[Tuple[str, str]]], output_path: str, 
                        is_relevant_labels: List[bool] = None):
        """Sauvegarde le dataset au format JSON (compatible avec HuggingFace)"""
        json_data = []
        for i, example in enumerate(dataset):
            tokens = [token for token, _ in example]
            tags = [tag for _, tag in example]
            entry = {
                "tokens": tokens,
                "ner_tags": tags
            }
            if is_relevant_labels is not None:
                entry["is_relevant"] = is_relevant_labels[i]
            json_data.append(entry)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
    
    def save_huggingface_format(self, dataset: List[List[Tuple[str, str]]], output_path: str):
        """Sauvegarde le dataset au format HuggingFace Datasets"""
        from datasets import Dataset
        
        tokens_list = []
        tags_list = []
        
        for example in dataset:
            tokens = [token for token, _ in example]
            tags = [tag for _, tag in example]
            tokens_list.append(tokens)
            tags_list.append(tags)
        
        dataset_dict = {
            "tokens": tokens_list,
            "ner_tags": tags_list
        }
        
        hf_dataset = Dataset.from_dict(dataset_dict)
        hf_dataset.save_to_disk(output_path)


def main():
    """Fonction principale pour générer le dataset"""
    generator = DatasetGenerator("assets/gares-francaises.json")
    
    print("Génération du dataset...")
    dataset, is_relevant_labels = generator.generate_dataset(
        num_simple=5000,
        num_with_stops=2000,
        num_multiple_stops=1500,
        num_off_topic=2000,
        typo_rate=0.01
    )
    
    print(f"\nDataset généré: {len(dataset)} exemples")
    print(f"  - Pertinents: {sum(is_relevant_labels)} exemples")
    print(f"  - Hors-sujet: {len(is_relevant_labels) - sum(is_relevant_labels)} exemples")
    
    # Créer le dossier de sortie s'il n'existe pas
    Path("dataset").mkdir(exist_ok=True)
    
    # Séparer les données pertinentes et hors-sujet pour le format CoNLL
    relevant_dataset = [ex for ex, label in zip(dataset, is_relevant_labels) if label]
    
    # Sauvegarder dans différents formats
    print("\nSauvegarde au format CoNLL (données pertinentes uniquement)...")
    generator.save_conll_format(relevant_dataset, "dataset/train.conll")
    
    print("Sauvegarde au format JSON (avec labels de classification)...")
    generator.save_json_format(dataset, "dataset/train.json", is_relevant_labels)
    
    # Sauvegarder aussi un fichier séparé pour le classifieur
    print("Sauvegarde du dataset de classification...")
    classification_data = []
    for i, (example, is_relevant) in enumerate(zip(dataset, is_relevant_labels)):
        tokens = [token for token, _ in example]
        # Reconstruire la phrase
        if generator.tokenizer is not None:
            sentence = generator.tokenizer.convert_tokens_to_string(tokens)
        else:
            sentence = ' '.join(tokens)
        classification_data.append({
            "text": sentence,
            "label": 1 if is_relevant else 0,
            "is_relevant": is_relevant
        })
    
    with open("dataset/classification.json", 'w', encoding='utf-8') as f:
        json.dump(classification_data, f, ensure_ascii=False, indent=2)
    
    print("\nDataset généré avec succès!")
    print(f"- Format CoNLL (pertinents): dataset/train.conll")
    print(f"- Format JSON (complet): dataset/train.json")
    print(f"- Format Classification: dataset/classification.json")
    
    # Afficher quelques exemples
    print("\nExemples générés:")
    for i, (example, is_relevant) in enumerate(zip(dataset[:5], is_relevant_labels[:5])):
        print(f"\nExemple {i+1} ({'PERTINENT' if is_relevant else 'HORS-SUJET'}):")
        for token, tag in example[:15]:  # Afficher les 15 premiers tokens
            print(f"  {token:20s} {tag}")
        if len(example) > 15:
            print(f"  ... ({len(example) - 15} tokens supplémentaires)")


if __name__ == "__main__":
    main()
