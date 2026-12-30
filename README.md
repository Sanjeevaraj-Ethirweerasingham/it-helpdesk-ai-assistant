# IT Helpdesk AI Assistant: from ticket to handover note

IT support staff read every ticket, decide which team owns it, and write a handover note.
This prototype automates both steps and sends anything uncertain to a person.

- **Own ML model (SageMaker):** picks the team: network, hardware, software or access.
- **Managed foundation model (Google Gemini 3.5 Flash-Lite):** writes a short summary, an urgency and a first check.
  Amazon Nova Lite on Bedrock is also supported, but new AWS accounts can have a Bedrock model quota of 0.
- **Safety (Bedrock Guardrails and code):** personal data is masked before the foundation model sees it. Unsafe or invalid output never leaves the service.

All incidents, names, numbers and addresses are fabricated. See [the generator](scripts/generate_dataset.py).

![Architecture](docs/architecture.png)

## Where each requirement is met

| Requirement | Where |
|---|---|
| Automated cloud ML pipeline | [pipeline-definition.py](scripts/pipeline-definition.py), [pipeline.yaml](infra/pipeline.yaml) |
| Evaluation gate and failure test | [quality-gate.json](config/quality-gate.json), [gate.py](src/gate.py), [failure-test.sh](scripts/failure-test.sh) |
| Model registry, versioning, approval | [registry.yaml](infra/registry.yaml), `PendingManualApproval` in the pipeline |
| Separate CI/CD deployment | [deploy-approved.yml](.github/workflows/deploy-approved.yml), [deploy-approved.sh](scripts/deploy-approved.sh) |
| Authenticated inference | IAM-signed calls to the endpoint and to the assistant URL ([assistant.yaml](infra/assistant.yaml)) |
| Rollback | [Technical decision note](docs/technical-decision-note.md) |
| Foundation model, validation, privacy, guardrails, failures | [app.py](src/assistant/app.py), [tests](tests/test_assistant.py) |
| Evidence | [docs/evidence.md](docs/evidence.md) |

## Run it locally (no AWS account needed)

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python scripts/generate_dataset.py     # recreates data/incidents.csv exactly
pytest                                 # unit tests
bash scripts/failure-test.sh           # a bad model must be rejected
```

## Run it on AWS

You need AWS CLI v2, Docker, a signed-in AWS session and a sandbox account.

```bash
export AWS_REGION=us-east-1 TRIAGE_ACCOUNT_ID=<your account id>
bash scripts/deploy.sh triage-v1
```

1. The script builds two images, creates the pipeline and starts a run.
2. Once per account, connect GitHub: `bash scripts/setup-github-iam.sh repo:<owner>/<repo>:ref:refs/heads/main`.
   Then add the printed values as GitHub Actions variables: `AWS_REGION`, `AWS_DEPLOY_ROLE_ARN`,
   `AWS_MODEL_EXECUTION_ROLE_ARN`, `TRIAGE_ACCOUNT_ID` and `TRIAGE_STACK`. No access keys are stored.
3. Review the metrics and approve the package version in the Model Registry.
4. Run **Deploy approved SageMaker release** in GitHub Actions with the package ARN. An unapproved package is refused.
5. Store a Gemini API key, encrypted in AWS: `bash scripts/store-gemini-key.sh`. It is typed hidden and never enters the repository.
6. Deploy the assistant: `bash scripts/deploy-assistant.sh`.
   To use Bedrock instead, first run `export TRIAGE_MODEL_ID=amazon.nova-lite-v1:0`.

Call the assistant. Without a valid AWS signature it answers 403.

```bash
bash scripts/call-assistant.sh events/incident.json
```

To show a failure path, redeploy with `bash scripts/deploy-assistant.sh model_unavailable`
(also `invalid_output` or `unsafe_output`), then go back with `bash scripts/deploy-assistant.sh none`.

Training runs as a SageMaker **Processing** job inside the pipeline, not as a Training job. New AWS accounts have a
Training-job quota of 0, and this model trains in seconds on a small CPU machine. The steps, inputs and outputs are the same.

## Clean up

The endpoint costs money while it exists. Run `bash scripts/cleanup.sh` when the evidence is saved.

## Known limits

- The data is synthetic and small (480 rows from 80 phrasings). Results do not predict performance on real tickets.
- The gate passes on the fixed split (macro F1 0.875). Over 20 other random splits the average macro F1 was 0.873,
  but only 55% met both limits, mostly because recall for the weakest team varies. More varied data is the first improvement.
- Local masking uses patterns. Names depend on the Bedrock guardrail, which can miss some.

## Reused code and own work

**Reused** from Ravindu Fernando's MIT-licensed workshop, [sagemaker-ai-signal-to-action-workshop](https://github.com/rav94/sagemaker-ai-signal-to-action-workshop)
(licence in [LICENSE-WORKSHOP](LICENSE-WORKSHOP)), adapted with new names and settings:
the CloudFormation templates except `assistant.yaml`, `deploy.sh`, `deploy-approved.sh`, `setup-github-iam.sh`,
`smoke-containers.sh`, the Dockerfile, `serve.py` and the deployment workflow.
The foundation model flow follows the ideas of [ai-signal-insight-action-workshop](https://github.com/rav94/ai-signal-insight-action-workshop) but was written new.

**New in this project:** the use case, dataset and generator, phrasing-level split, two-metric gate and its local check,
failure test, the assistant (masking, validation, safety rules, review queue), `assistant.yaml`, unit tests and documentation.
