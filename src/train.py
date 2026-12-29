"""Train the incident router: TF-IDF features and logistic regression."""

import os
import random
import tarfile
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from dataset import split_incidents

ROOT = Path(__file__).resolve().parents[1]
data_path = Path(os.environ.get("TRIAGE_DATA_PATH", ROOT / "data/incidents.csv"))
model_dir = Path(os.environ.get("TRIAGE_MODEL_DIR", ROOT / "artifacts"))
version = os.environ.get("TRIAGE_MODEL_VERSION", "local")

X_train, X_test, y_train, y_test = split_incidents(data_path)

# Used only by the failure test: wrong labels produce a model that must fail the gate.
if os.environ.get("TRIAGE_CORRUPT_LABELS") == "true":
    random.Random(7).shuffle(y_train)
    print("WARNING: training labels were shuffled on purpose for the failure test")

model = Pipeline([
    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
    ("classifier", LogisticRegression(C=10, max_iter=1000, random_state=42)),
])
model.fit(X_train, y_train)

model_dir.mkdir(parents=True, exist_ok=True)
joblib.dump(model, model_dir / "incident_classifier.joblib")
(model_dir / "model-version.txt").write_text(f"{version}\n", encoding="utf-8")
if archive_path := os.environ.get("TRIAGE_ARCHIVE_PATH"):
    with tarfile.open(archive_path, "w:gz") as archive:
        for name in ("incident_classifier.joblib", "model-version.txt"):
            archive.add(model_dir / name, arcname=name)
print(f"Train rows: {len(X_train)} | held-out rows: {len(X_test)} | version: {version}")
