"""
Exemple d'entraînement d'un classifieur binaire avec CamemBERT
Ce script montre comment entraîner un modèle pour détecter si une phrase est pertinente pour le NER
"""

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer
)
from datasets import Dataset, load_dataset
import json
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import numpy as np


def load_classification_dataset(json_path: str):
    """Charge le dataset de classification depuis le fichier JSON"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    texts = [item['text'] for item in data]
    labels = [item['label'] for item in data]
    
    return Dataset.from_dict({
        'text': texts,
        'label': labels
    })


def tokenize_function(examples, tokenizer):
    """Tokenise les exemples"""
    return tokenizer(
        examples['text'],
        truncation=True,
        padding=True,
        max_length=128
    )


def compute_metrics(eval_pred):
    """Calcule les métriques pour l'évaluation"""
    predictions, labels = eval_pred
    predictions = np.argmax(predictions, axis=1)
    
    precision, recall, f1, _ = precision_recall_fscore_support(
        labels, predictions, average='weighted', zero_division=0
    )
    accuracy = accuracy_score(labels, predictions)
    
    return {
        "accuracy": accuracy,
        "f1": f1,
        "precision": precision,
        "recall": recall
    }


def main():
    print("Chargement du dataset de classification...")
    dataset = load_classification_dataset("dataset/classification.json")
    
    # Diviser en train/validation (80/20)
    dataset = dataset.train_test_split(test_size=0.2, seed=42)
    train_dataset = dataset["train"]
    eval_dataset = dataset["test"]
    
    print(f"Train: {len(train_dataset)} exemples")
    print(f"Validation: {len(eval_dataset)} exemples")
    
    # Statistiques
    train_labels = train_dataset['label']
    print(f"\nDistribution des labels (train):")
    print(f"  Pertinents (1): {sum(train_labels)}")
    print(f"  Hors-sujet (0): {len(train_labels) - sum(train_labels)}")
    
    # Charger le tokenizer et le modèle CamemBERT
    print("\nChargement de CamemBERT...")
    model_name = "dbmdz/camembert-base"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=2  # Binaire : pertinent (1) ou non-pertinent (0)
    )
    
    # Tokeniser les données
    print("\nTokenisation...")
    train_tokenized = train_dataset.map(
        lambda x: tokenize_function(x, tokenizer),
        batched=True,
        remove_columns=train_dataset.column_names
    )
    
    eval_tokenized = eval_dataset.map(
        lambda x: tokenize_function(x, tokenizer),
        batched=True,
        remove_columns=eval_dataset.column_names
    )
    
    # Configuration de l'entraînement
    training_args = TrainingArguments(
        output_dir="./classifier_camembert_model",
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=3,
        weight_decay=0.01,
        evaluation_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        push_to_hub=False,
    )
    
    # Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_tokenized,
        eval_dataset=eval_tokenized,
        tokenizer=tokenizer,
        compute_metrics=compute_metrics,
    )
    
    # Entraînement
    print("\nDémarrage de l'entraînement...")
    trainer.train()
    
    # Sauvegarder le modèle final
    print("\nSauvegarde du modèle...")
    trainer.save_model("./classifier_camembert_model/final")
    
    # Évaluation finale
    print("\nÉvaluation finale...")
    eval_results = trainer.evaluate()
    print(f"\nRésultats finaux:")
    print(f"  Accuracy: {eval_results['eval_accuracy']:.4f}")
    print(f"  F1 Score: {eval_results['eval_f1']:.4f}")
    print(f"  Precision: {eval_results['eval_precision']:.4f}")
    print(f"  Recall: {eval_results['eval_recall']:.4f}")


if __name__ == "__main__":
    main()
