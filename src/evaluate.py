"""Evaluate a trained archive on the held-out phrasings and write the gate metrics."""

import argparse
import json
import tarfile
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from dataset import split_incidents


def archive_member(archive, name):
    for member in archive.getmembers():
        if member.isfile() and member.name.removeprefix("./") == name:
            return archive.extractfile(member)
    raise ValueError(f"Missing {name} in model archive")


def evaluate(model, version, data_path):
    _, texts, _, labels = split_incidents(data_path)
    predictions = model.predict(texts)
    names = sorted(set(labels))
    report = classification_report(labels, predictions, output_dict=True, zero_division=0)
    recalls = {name: report[name]["recall"] for name in names}
    return {
        "modelVersion": version,
        "test_count": len(labels),
        "class_recall": recalls,
        "confusion_matrix": {
            "labels": names,
            "rows_actual_columns_predicted": confusion_matrix(labels, predictions, labels=names).tolist(),
        },
        "multiclass_classification_metrics": {
            "accuracy": {"value": accuracy_score(labels, predictions)},
            "macro_f1": {"value": report["macro avg"]["f1-score"]},
            "minimum_class_recall": {"value": min(recalls.values())},
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    with tarfile.open(args.model, "r:gz") as archive:
        with archive_member(archive, "incident_classifier.joblib") as model_file:
            model = joblib.load(model_file)
        with archive_member(archive, "model-version.txt") as version_file:
            version = version_file.read().decode().strip()

    result = evaluate(model, version, args.data)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
