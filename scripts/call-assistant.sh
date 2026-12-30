#!/usr/bin/env bash
# Sends one incident twice: without a signature (must be refused) and with the caller's AWS identity.
# Usage: bash scripts/call-assistant.sh events/incident.json [--signed-only]
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?Set AWS_REGION}"
event="${1:-events/incident.json}"
url=$(aws cloudformation describe-stacks --stack-name "${TRIAGE_STACK:-incident-triage}-assistant" \
  --query "Stacks[0].Outputs[?OutputKey=='Url'].OutputValue | [0]" --output text)
body=$(mktemp "${TMPDIR:-/tmp}/reply.XXXXXX")
trap 'rm -f -- "$body"' EXIT
send() {
  local status
  status=$(curl -sS -o "$body" -w '%{http_code}' -H 'Content-Type: application/json' --data-binary "@$event" "$@" "$url")
  echo "HTTP $status"
  python3 -m json.tool --indent 2 "$body"
}
echo "Request:"
cat "$event"
if [[ "${2:-}" != "--signed-only" ]]; then
  echo
  echo "Without a signature:"
  send
fi
eval "$(aws configure export-credentials --format env)"
echo
echo "Signed with AWS SigV4:"
send --aws-sigv4 "aws:amz:$AWS_REGION:lambda" \
  --config <(printf 'user = "%s:%s"\nheader = "x-amz-security-token: %s"\n' \
    "$AWS_ACCESS_KEY_ID" "$AWS_SECRET_ACCESS_KEY" "${AWS_SESSION_TOKEN:-}")
