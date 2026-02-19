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
import os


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
    """Tokenise les exemples et ajoute les labels"""
    # #region agent log
    log_path = r"c:\Users\werqu\Documents\Epitech\T-AIA-911-LIL_8\.cursor\debug.log"
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"A","location":"train_classifier_example.py:32","message":"tokenize_function entry","data":{"has_text":'text' in examples,"has_label":'label' in examples,"label_sample":examples.get('label', [])[:3] if 'label' in examples else None},"timestamp":int(__import__('time').time()*1000)})+"\n")
    # #endregion
    result = tokenizer(
        examples['text'],
        truncation=True,
        padding=True,
        max_length=128
    )
    # Ajouter les labels au résultat (nécessaire pour que le Trainer calcule la loss)
    if 'label' in examples:
        result['labels'] = examples['label']
    # #region agent log
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"A","location":"train_classifier_example.py:45","message":"tokenize_function result keys","data":{"result_keys":list(result.keys()),"has_labels":"labels" in result},"timestamp":int(__import__('time').time()*1000)})+"\n")
    # #endregion
    return result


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
    
    # #region agent log
    log_path = r"c:\Users\werqu\Documents\Epitech\T-AIA-911-LIL_8\.cursor\debug.log"
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"B","location":"train_classifier_example.py:73","message":"train_dataset before tokenization","data":{"columns":train_dataset.column_names,"has_label":"label" in train_dataset.column_names,"label_sample":train_labels[:3]},"timestamp":int(__import__('time').time()*1000)})+"\n")
    # #endregion
    
    # Charger le tokenizer et le modèle CamemBERT
    print("\nChargement de CamemBERT...")
    model_name = "camembert-base"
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
        remove_columns=['text', 'label']  # 'label' est supprimé mais 'labels' est ajouté par tokenize_function
    )
    
    # #region agent log
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps({"sessionId":"debug-session","runId":"post-fix","hypothesisId":"C","location":"train_classifier_example.py:112","message":"train_tokenized after map","data":{"columns":train_tokenized.column_names,"has_labels":"labels" in train_tokenized.column_names,"has_label":"label" in train_tokenized.column_names,"first_example_keys":list(train_tokenized[0].keys()) if len(train_tokenized) > 0 else []},"timestamp":int(__import__('time').time()*1000)})+"\n")
    # #endregion
    
    eval_tokenized = eval_dataset.map(
        lambda x: tokenize_function(x, tokenizer),
        batched=True,
        remove_columns=['text', 'label']
    )
    
    # Configuration de l'entraînement
    training_args = TrainingArguments(
        output_dir="./classifier_camembert_model",
        learning_rate=2e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=3,
        weight_decay=0.01,
        eval_strategy="epoch",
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
    
    # #region agent log
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"D","location":"train_classifier_example.py:125","message":"Trainer created, checking dataset","data":{"train_dataset_columns":train_tokenized.column_names,"train_dataset_len":len(train_tokenized)},"timestamp":int(__import__('time').time()*1000)})+"\n")
    # #endregion
    
    # Entraînement
    print("\nDémarrage de l'entraînement...")
    try:
        trainer.train()
    except Exception as e:
        # #region agent log
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"D","location":"train_classifier_example.py:133","message":"Training error","data":{"error_type":type(e).__name__,"error_msg":str(e)},"timestamp":int(__import__('time').time()*1000)})+"\n")
        # #endregion
        raise
    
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
