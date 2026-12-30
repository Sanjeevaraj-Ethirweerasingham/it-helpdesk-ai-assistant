#!/usr/bin/env bash
# Deletes everything this project created in AWS. Asks once before starting.
set -euo pipefail
: "${AWS_REGION:?Set AWS_REGION}"
export AWS_PAGER=""
stack="${TRIAGE_STACK:-incident-triage}"
aws sts get-caller-identity --query Account --output text
read -r -p "Delete all $stack resources in $AWS_REGION? Type yes: " answer
[[ "$answer" == yes ]] || exit 1
remove() {
  aws cloudformation delete-stack --stack-name "$1"
  aws cloudformation wait stack-delete-complete --stack-name "$1"
  echo "Deleted $1"
}
bucket=$(aws cloudformation describe-stacks --stack-name "$stack-assets" \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue | [0]" --output text)
remove "$stack-assistant"
aws ssm delete-parameter --name /incident-triage/gemini-api-key 2>/dev/null || true
remove "$stack"
remove "$stack-github-iam"
remove "$stack-pipeline"
for package in $(aws sagemaker list-model-packages --model-package-group-name "$stack-registry" \
    --query 'ModelPackageSummaryList[].ModelPackageArn' --output text); do
  aws sagemaker delete-model-package --model-package-name "$package"
done
remove "$stack-registry"
if aws cloudformation describe-stacks --stack-name "$stack-studio" >/dev/null 2>&1; then remove "$stack-studio"; fi
aws s3 rm "s3://$bucket" --recursive >/dev/null
remove "$stack-assets"
aws sagemaker list-endpoints --name-contains "$stack" --query 'Endpoints[].EndpointName'
