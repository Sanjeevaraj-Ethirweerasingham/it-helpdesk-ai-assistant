#!/usr/bin/env bash
# Shows the pipeline steps, gate metrics and approval status of the newest registered model.
set -euo pipefail
: "${AWS_REGION:?Set AWS_REGION}"
export AWS_PAGER=""
stack="${TRIAGE_STACK:-incident-triage}"
package=$(aws sagemaker list-model-packages --model-package-group-name "$stack-registry" --sort-by CreationTime \
  --sort-order Descending --query 'ModelPackageSummaryList[0].ModelPackageArn' --output text)
for run in $(aws sagemaker list-pipeline-executions --pipeline-name "$stack-pipeline" \
    --query 'PipelineExecutionSummaries[].PipelineExecutionArn' --output text); do
  steps=$(aws sagemaker list-pipeline-execution-steps --pipeline-execution-arn "$run" --sort-order Ascending \
    --query 'PipelineExecutionSteps[].[StepName,StepStatus]' --output text)
  if grep -q RegisterCandidate <<<"$steps"; then break; fi
done
echo "Pipeline steps:"
column -t <<<"$steps"
report=$(aws sagemaker describe-model-package --model-package-name "$package" \
  --query ModelMetrics.ModelQuality.Statistics.S3Uri --output text)
echo
echo "Quality gate metrics:"
aws s3 cp "$report" - | python3 -c '
import json, sys
m = json.load(sys.stdin)["multiclass_classification_metrics"]
print("macro F1             {:.3f}  (limit 0.80)".format(m["macro_f1"]["value"]))
print("weakest team recall  {:.3f}  (limit 0.70)".format(m["minimum_class_recall"]["value"]))'
echo
echo "Model registry:"
aws sagemaker describe-model-package --model-package-name "$package" \
  --query '[ModelPackageVersion,ModelApprovalStatus]' --output text | sed 's/^/version /'
