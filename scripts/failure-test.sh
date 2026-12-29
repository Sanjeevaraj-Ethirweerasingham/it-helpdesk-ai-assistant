#!/usr/bin/env bash
# Trains a deliberately bad model locally and proves that the registration gate rejects it.
set -euo pipefail
cd "$(dirname "$0")/.."
python="${PYTHON:-python3}"
out=$(mktemp -d "${TMPDIR:-/tmp}/triage-failure.XXXXXX")
trap 'rm -rf -- "$out"' EXIT
run() {
  local name="$1" corrupt="$2"
  TRIAGE_CORRUPT_LABELS="$corrupt" TRIAGE_MODEL_VERSION="$name" TRIAGE_MODEL_DIR="$out/$name" "$python" src/train.py
  tar -czf "$out/$name/model.tar.gz" -C "$out/$name" incident_classifier.joblib model-version.txt
  "$python" src/evaluate.py --model "$out/$name/model.tar.gz" --data data/incidents.csv \
    --report "$out/$name.json" >/dev/null
}
echo "== Good candidate =="
run good-candidate false
"$python" src/gate.py "$out/good-candidate.json"
echo "== Bad candidate (shuffled training labels) =="
run bad-candidate true
if "$python" src/gate.py "$out/bad-candidate.json"; then
  echo "FAILURE TEST DID NOT WORK: the bad model passed the gate" >&2
  exit 1
fi
echo "Failure test passed: the bad model was rejected before registration."
