#!/usr/bin/env bash
# Sends one incident twice: without a signature (must be refused) and with the caller's AWS identity.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?Set AWS_REGION}"
event="${1:-events/incident.json}"
url=$(aws cloudformation describe-stacks --stack-name "${TRIAGE_STACK:-incident-triage}-assistant" \
  --query "Stacks[0].Outputs[?OutputKey=='Url'].OutputValue | [0]" --output text)
echo "Without a signature:"
curl -sS -w '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' --data-binary "@$event" "$url"
eval "$(aws configure export-credentials --format env)"
echo "Signed with AWS SigV4:"
curl -sS -w '\nHTTP %{http_code}\n' --aws-sigv4 "aws:amz:$AWS_REGION:lambda" \
  --config <(printf 'user = "%s:%s"\nheader = "x-amz-security-token: %s"\n' \
    "$AWS_ACCESS_KEY_ID" "$AWS_SECRET_ACCESS_KEY" "${AWS_SESSION_TOKEN:-}") \
  -H 'Content-Type: application/json' --data-binary "@$event" "$url"
