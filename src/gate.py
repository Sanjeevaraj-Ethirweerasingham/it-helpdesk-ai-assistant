"""Local version of the registration gate. It reads the same limits as the pipeline."""

import argparse
import json
from pathlib import Path

GATE_FILE = Path(__file__).resolve().parents[1] / "config" / "quality-gate.json"


def check(report, limits):
    metrics = report["multiclass_classification_metrics"]
    pairs = [
        ("macro_f1", metrics["macro_f1"]["value"], limits["minimum_macro_f1"]),
        ("minimum_class_recall", metrics["minimum_class_recall"]["value"], limits["minimum_class_recall"]),
    ]
    return [f"{name} {value:.3f} is below {limit:.2f}" for name, value, limit in pairs if value < limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    failures = check(report, json.loads(GATE_FILE.read_text()))
    if failures:
        parser.exit(1, f"REJECTED {report['modelVersion']}: " + "; ".join(failures) + ". Not registered.\n")
    print(f"PASSED {report['modelVersion']}: this model may be registered for approval.")


if __name__ == "__main__":
    main()
