#!/usr/bin/env bash
# Usage: bash scripts/deploy-assistant.sh [none|model_unavailable|invalid_output|unsafe_output]
set -euo pipefail
cd "$(dirname "$0")/.."
fault="${1:-none}"
: "${AWS_REGION:?Set AWS_REGION}"
export AWS_PAGER=""
stack="${TRIAGE_STACK:-incident-triage}"
bucket=$(aws cloudformation describe-stacks --stack-name "$stack-assets" \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue | [0]" --output text)
packaged=$(mktemp "${TMPDIR:-/tmp}/assistant.XXXXXX")
trap 'rm -f -- "$packaged"' EXIT
aws cloudformation package --template-file infra/assistant.yaml --s3-bucket "$bucket" \
  --s3-prefix assistant-code --output-template-file "$packaged" >/dev/null
parameters=("EndpointName=$stack" "FaultMode=$fault")
if [[ -n "${TRIAGE_MODEL_ID:-}" ]]; then parameters+=("ModelId=$TRIAGE_MODEL_ID"); fi
aws cloudformation deploy --template-file "$packaged" --stack-name "$stack-assistant" \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset --parameter-overrides "${parameters[@]}"
aws cloudformation describe-stacks --stack-name "$stack-assistant" \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
