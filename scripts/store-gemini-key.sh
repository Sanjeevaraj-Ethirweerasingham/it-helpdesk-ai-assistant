#!/usr/bin/env bash
# Stores a Gemini API key encrypted in AWS. The key is typed hidden and is never printed or saved to a file.
set -euo pipefail
: "${AWS_REGION:?Set AWS_REGION}"
read -r -s -p "Paste the Gemini API key and press Enter (nothing will show): " key
echo
[[ -n "$key" ]] || { echo "No key entered." >&2; exit 1; }
KEY="$key" AWS_DEFAULT_REGION="$AWS_REGION" python3 - <<'PY'
import os
import boto3
boto3.client("ssm").put_parameter(Name="/incident-triage/gemini-api-key", Value=os.environ["KEY"].strip(),
                                  Type="SecureString", Overwrite=True)
print("Key stored encrypted in AWS Systems Manager.")
PY
