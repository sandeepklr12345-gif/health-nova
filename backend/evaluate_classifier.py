"""Evaluate the legacy text model on distinct patterns from the bundled CSV."""

import csv
import json
from collections import defaultdict
from pathlib import Path

from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline


DATA = Path(__file__).parent / "data" / "DiseaseAndSymptoms.csv"
REPORT = Path(__file__).resolve().parents[1] / "docs" / "MODEL_EVALUATION.json"


def load_patterns():
    patterns = defaultdict(set)
    total_rows = 0
    with DATA.open(encoding="utf-8-sig", newline="") as data:
        for row in csv.DictReader(data):
            total_rows += 1
            symptoms = tuple(sorted({
                " ".join(value.replace("_", " ").lower().split())
                for key, value in row.items()
                if key.startswith("Symptom_") and value and value.strip()
            }))
            label = row["Disease"].strip().lower()
            if symptoms and label:
                patterns[symptoms].add(label)
    return total_rows, patterns


def evaluate():
    total_rows, patterns = load_patterns()
    examples = [(pattern, next(iter(labels))) for pattern, labels in sorted(patterns.items())
                if len(labels) == 1]
    symptoms = [" ".join(pattern) for pattern, _ in examples]
    labels = [label for _, label in examples]
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    model = make_pipeline(TfidfVectorizer(), MultinomialNB())
    predictions = cross_val_predict(model, symptoms, labels, cv=folds)
    baseline = cross_val_predict(DummyClassifier(strategy="most_frequent"), symptoms, labels, cv=folds)

    report = {
        "dataset_rows": total_rows,
        "unique_symptom_patterns": len(patterns),
        "excluded_patterns_with_conflicting_labels": len(patterns) - len(examples),
        "evaluated_patterns": len(examples),
        "classes": len(set(labels)),
        "cross_validation_folds": folds.n_splits,
        "seed": folds.random_state,
        "accuracy": accuracy_score(labels, predictions),
        "majority_class_baseline_accuracy": accuracy_score(labels, baseline),
        "classification_report": classification_report(labels, predictions, output_dict=True, zero_division=0),
        "limitations": [
            "Exact symptom sets are deduplicated. Near-identical patterns may still appear across folds.",
            "The corpus contains structured symptom labels. It does not measure behavior on natural-language reports.",
            "Scores describe the bundled dataset only. There is no external or clinical validation.",
            "The evaluation retrains the same estimator family. It does not evaluate the bundled pickle artifact.",
        ],
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Patterns: {len(examples)} | Accuracy: {report['accuracy']:.3f} | "
          f"Macro F1: {report['classification_report']['macro avg']['f1-score']:.3f}")


if __name__ == "__main__":
    evaluate()
