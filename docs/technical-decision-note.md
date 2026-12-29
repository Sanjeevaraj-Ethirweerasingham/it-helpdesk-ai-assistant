# Technical decision note: IT Helpdesk AI Assistant

**Use case.** An IT support desk receives free-text incidents. A custom model picks the owning team, and a managed foundation model writes the handover note. A wrong route costs time, so uncertain cases go to a person.

**Architecture.** The platform is AWS, in one Region. SageMaker Pipelines trains and evaluates the classifier. GitHub Actions deploys it separately, so the training role cannot change the live service and the deployment role cannot train. GitHub uses short-lived OIDC credentials, with no stored keys. The assistant is a Lambda function behind an IAM-authenticated URL. TF-IDF with logistic regression was chosen because it trains in seconds, is easy to explain and is enough to exercise the release process.

**Registration and release criteria.** A model is registered only if macro F1 is at least 0.80 **and** recall for the weakest team is at least 0.70. Macro F1 treats all four teams equally. The recall limit stops a good average from hiding one team whose tickets are mostly misrouted. Both are measured on phrasings never seen in training. The pipeline and a local script read the same limits file, and a test with shuffled labels proves a bad model is rejected. A passing version is stored as *PendingManualApproval*. The deployment workflow refuses any version that a person has not approved.

**Foundation model safety.** Emails, phone numbers, IP addresses, IDs and passwords are masked in code first. The Bedrock guardrail then masks names and addresses and blocks harmful text or prompt attacks. Only this masked text reaches the model. Its answer must match a strict JSON contract, then pass rules against unsafe advice (such as asking for a password) and a second guardrail check.

**Failure handling.** Calls have short timeouts and limited retries. If the guardrail, classifier or foundation model fails, or the output is invalid, unsafe or low-confidence (score below 0.45), the masked incident goes to an encrypted review queue with a reason code. The caller gets HTTP 202 and an incident ID. If the guardrail is down, the foundation model is not called.

**Rollback.** Every version keeps its model file, image digest and metrics in the registry. To roll back, I would run the deployment workflow with the ARN of the last approved version. SageMaker starts the old version beside the current one and switches only when it is healthy. I would verify it by checking that the endpoint is *InService* on the expected configuration, that a signed test request returns the old `modelVersion`, and that latency and 5xx alarms stay quiet. The bad version would then be marked *Rejected* so it cannot be deployed again.

**Limits.** The data is synthetic and small. Results depend on the split, so varied real-world wording is needed before production use.
