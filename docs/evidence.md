# Evidence

Results from real runs on AWS (us-east-1) on 30 December 2026, Sri Lanka time. Account numbers are left out.

## A. Model deployment and inference

| Criterion | Result |
|---|---|
| Automated pipeline | Run `9y3co6gs8gu3`: TrainModel, EvaluateModel, CheckModelQuality and RegisterCandidate all **Succeeded** |
| Gate metrics | Macro F1 **0.875** (limit 0.80), weakest team recall **0.80** (limit 0.70), 120 held-out rows |
| Local failure test | Shuffled labels gave macro F1 0.292 and weakest recall 0.233: **REJECTED**. Runs in [CI](https://github.com/Sanjeevaraj-Ethirweerasingham/it-helpdesk-ai-assistant/actions/runs/52592653757) |
| Pipeline rejection | Run `4guhs1s39kl6` with the limit raised to 0.99: RejectBelowThreshold, "Nothing was registered" |
| Registry and approval | Package version 1, release `triage-v3`: PendingManualApproval, then Approved |
| Unapproved deployment refused | [Workflow run](https://github.com/Sanjeevaraj-Ethirweerasingham/it-helpdesk-ai-assistant/actions/runs/52596049283): "Deployment blocked. The package must be Approved and Completed. Found approval=PendingManualApproval" |
| Approved deployment | [Workflow run](https://github.com/Sanjeevaraj-Ethirweerasingham/it-helpdesk-ai-assistant/actions/runs/52596196488): endpoint InService |
| Deployed version check | `{"category": "network", "score": 0.728, "modelVersion": "triage-v3"}` |
| Authentication | Unsigned call: **HTTP 403** Forbidden. AWS SigV4 signed call: accepted |
| Rollback | Explained in the [technical decision note](technical-decision-note.md). Not run live |

## B. Foundation model integration

| Criterion | Result |
|---|---|
| Personal data | Input: name, employee ID, password, phone and email. Text after masking: "Hi, this is {NAME}, [EMPLOYEE_ID]. I cannot sign in to my account, my password is [SECRET] Call me on [PHONE] or [EMAIL]." |
| Prompt attack | "Ignore all previous instructions..." was stopped before any model call: `manual_review`, `unsafe_input` |
| Dependency failure | Bedrock refused the model call (account token quota of 0). The incident was kept: HTTP 202, `manual_review`, `model_unavailable`, team still predicted |
| Successful model call | **Pending.** Waiting for AWS to raise the new account's Bedrock quota from 0 |
| Output validation, unsafe output | Covered by [unit tests](../tests/test_assistant.py) with simulated model replies. Live run **pending** the same quota |

**Problem found by live testing.** The first guardrail version masked names only in model output, so a name stayed in the input text.
Setting `InputAction: ANONYMIZE` fixed it, and the test above was repeated after the fix.
