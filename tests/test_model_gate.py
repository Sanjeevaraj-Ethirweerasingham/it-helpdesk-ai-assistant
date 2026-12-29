import csv
import json
import subprocess
import sys
import tarfile
from pathlib import Path

from generate_dataset import rows

from dataset import split_incidents
from gate import check

ROOT = Path(__file__).resolve().parents[1]
LIMITS = json.loads((ROOT / "config/quality-gate.json").read_text())


def report(f1, recall):
    return {"multiclass_classification_metrics": {"macro_f1": {"value": f1}, "minimum_class_recall": {"value": recall}}}


def test_gate_needs_both_metrics():
    assert check(report(0.80, 0.70), LIMITS) == []
    assert check(report(0.79, 0.90), LIMITS)
    assert check(report(0.95, 0.69), LIMITS)


def test_dataset_file_matches_generator():
    with (ROOT / "data/incidents.csv").open(newline="") as handle:
        assert list(csv.DictReader(handle)) == list(rows())


def test_split_never_shares_a_phrasing():
    groups = {row["text"]: row["group"] for row in rows()}
    train, test, _, _ = split_incidents(ROOT / "data/incidents.csv")
    assert not {groups[text] for text in train} & {groups[text] for text in test}


def test_pipeline_uses_the_same_limits_and_rejects():
    arguments = ["b", "s3://b/d.csv", "img", "img", "role", "group", "v1", "ml.a", "ml.b", "ml.c"]
    output = subprocess.run([sys.executable, ROOT / "scripts/pipeline-definition.py", *arguments],
                            check=True, capture_output=True, text=True).stdout
    definition = json.loads(output)
    defaults = {item["Name"]: item["DefaultValue"] for item in definition["Parameters"]}
    assert defaults == {"MinimumMacroF1": LIMITS["minimum_macro_f1"], "MinimumClassRecall": LIMITS["minimum_class_recall"]}
    gate = definition["Steps"][-1]["Arguments"]
    assert len(gate["Conditions"]) == 2
    assert gate["IfSteps"][0]["Arguments"]["ModelApprovalStatus"] == "PendingManualApproval"
    assert gate["ElseSteps"][0]["Type"] == "Fail"


def test_bad_model_is_rejected_locally():
    result = subprocess.run(["bash", ROOT / "scripts/failure-test.sh"], check=False, capture_output=True, text=True,
                            env={"PATH": "/usr/bin:/bin", "PYTHON": sys.executable})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "REJECTED bad-candidate" in result.stderr


def test_training_writes_the_archive_the_pipeline_expects(tmp_path):
    archive = tmp_path / "model.tar.gz"
    environment = {"TRIAGE_MODEL_DIR": str(tmp_path / "model"), "TRIAGE_ARCHIVE_PATH": str(archive)}
    subprocess.run([sys.executable, ROOT / "src/train.py"], check=True, capture_output=True, env=environment)
    with tarfile.open(archive) as files:
        assert sorted(files.getnames()) == ["incident_classifier.joblib", "model-version.txt"]
