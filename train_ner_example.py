"""
Exemple d'entraînement d'un modèle NER avec CamemBERT
Ce script montre comment utiliser le dataset généré pour entraîner un modèle
"""

from transformers import (
    AutoTokenizer,
    AutoModelForTokenClassification,
    TrainingArguments,
    Trainer,
    DataCollatorForTokenClassification
)
from datasets import Dataset, load_dataset
import json
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import numpy as np


def load_dataset_from_json(json_path: str):
    """Charge le dataset depuis le fichier JSON"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return Dataset.from_list(data)


def align_labels_with_tokens(labels, word_ids):
    """Aligne les labels avec les tokens du tokenizer (gère les sous-mots)"""
    new_labels = []
    current_word = None
    
    for word_id in word_ids:
        if word_id is None:
            # Token spécial ([CLS], [SEP], etc.)
            new_labels.append(-100)
        elif word_id != current_word:
            # Nouveau mot
            current_word = word_id
            label = labels[word_id] if word_id < len(labels) else 'O'
            new_labels.append(label)
        else:
            # Sous-mot (token avec ##)
            new_labels.append(-100)
    
    return new_labels


def tokenize_and_align_labels(examples, tokenizer, label2id):
    """Tokenise les exemples et aligne les labels"""
    tokenized_inputs = tokenizer(
        examples["tokens"],
        truncation=True,
        padding=True,
        is_split_into_words=True,
        max_length=128
    )
    
    all_labels = []
    for i, labels in enumerate(examples["ner_tags"]):
        word_ids = tokenized_inputs.word_ids(i)
        aligned_labels = align_labels_with_tokens(labels, word_ids)
        # Convertir les labels en IDs
        aligned_labels = [label2id.get(label, label2id['O']) if label != -100 else -100 
                         for label in aligned_labels]
        all_labels.append(aligned_labels)
    
    tokenized_inputs["labels"] = all_labels
    return tokenized_inputs


def compute_metrics(eval_pred):
    """Calcule les métriques pour l'évaluation"""
    predictions, labels = eval_pred
    predictions = np.argmax(predictions, axis=2)
    
    # Ne considérer que les labels valides (pas -100)
    true_predictions = [
        [id2label[p] for (p, l) in zip(prediction, label) if l != -100]
        for prediction, label in zip(predictions, labels)
    ]
    true_labels = [
        [id2label[l] for (p, l) in zip(prediction, label) if l != -100]
        for prediction, label in zip(predictions, labels)
    ]
    
    # Aplatir les listes
    flat_predictions = [item for sublist in true_predictions for item in sublist]
    flat_labels = [item for sublist in true_labels for item in sublist]
    
    # Calculer les métriques
    precision, recall, f1, _ = precision_recall_fscore_support(
        flat_labels, flat_predictions, average='weighted', zero_division=0
    )
    accuracy = accuracy_score(flat_labels, flat_predictions)
    
    return {
        "accuracy": accuracy,
        "f1": f1,
        "precision": precision,
        "recall": recall
    }


# Définir les labels NER
label_list = ['O', 'B-ORIGIN', 'I-ORIGIN', 'B-DESTINATION', 'I-DESTINATION', 'B-STOP', 'I-STOP']
label2id = {label: idx for idx, label in enumerate(label_list)}
id2label = {idx: label for idx, label in enumerate(label_list)}


def main():
    print("Chargement du dataset...")
    dataset = load_dataset_from_json("dataset/train.json")
    
    # Diviser en train/validation (80/20)
    dataset = dataset.train_test_split(test_size=0.2, seed=42)
    train_dataset = dataset["train"]
    eval_dataset = dataset["test"]
    
    print(f"Train: {len(train_dataset)} exemples")
    print(f"Validation: {len(eval_dataset)} exemples")
    
    # Charger le tokenizer et le modèle CamemBERT
    print("\nChargement de CamemBERT...")
    model_name = "dbmdz/camembert-base"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    
    model = AutoModelForTokenClassification.from_pretrained(
        model_name,
        num_labels=len(label_list),
        id2label=id2label,
        label2id=label2id
    )
    
    # Tokeniser et aligner les labels
    print("\nTokenisation et alignement des labels...")
    train_tokenized = train_dataset.map(
        lambda x: tokenize_and_align_labels(x, tokenizer, label2id),
        batched=True,
        remove_columns=train_dataset.column_names
    )
    
    eval_tokenized = eval_dataset.map(
        lambda x: tokenize_and_align_labels(x, tokenizer, label2id),
        batched=True,
        remove_columns=eval_dataset.column_names
    )
    
    # Configuration de l'entraînement
    training_args = TrainingArguments(
        output_dir="./ner_camembert_model",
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
    
    # Data collator
    data_collator = DataCollatorForTokenClassification(tokenizer=tokenizer)
    
    # Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_tokenized,
        eval_dataset=eval_tokenized,
        tokenizer=tokenizer,
        data_collator=data_collator,
        compute_metrics=compute_metrics,
    )
    
    # Entraînement
    print("\nDémarrage de l'entraînement...")
    trainer.train()
    
    # Sauvegarder le modèle final
    print("\nSauvegarde du modèle...")
    trainer.save_model("./ner_camembert_model/final")
    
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
