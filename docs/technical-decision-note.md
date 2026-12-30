# Technical decision note: IT Helpdesk AI Assistant

Sanjeevaraj Ethirweerasingham (268397R), CS5804 Advanced Deep Learning, Applied AI Deployment

## Use case

An IT support desk receives problem reports as free text. My own model assigns each report to one of four teams (network, hardware, software or access), and Google Gemini writes a short handover note for that team. If the system is not sure, the report goes to a person.

## Architecture

I used AWS in one Region. SageMaker Pipelines trains and evaluates the model. Deployment is a separate GitHub Actions workflow that signs in to AWS with short-lived credentials (OIDC), so there are no AWS keys in the repository. The assistant is a Lambda function, and its URL accepts only signed AWS requests. For the classifier I used TF-IDF with logistic regression because it trains in seconds on a small CPU machine and is easy to explain. Amazon Nova Lite was the first choice for the notes, but my new AWS account had a Bedrock model quota of 0, so I changed to Gemini 3.5 Flash-Lite. Its API key is stored encrypted in AWS.

## Registration and release criteria

A model is registered only if its macro F1 is at least 0.80 and its recall for the weakest team is at least 0.70. Macro F1 gives the four teams equal weight. The recall limit is there because a good average can hide one weak team. The 120 test reports use wordings that were not in the training data. Version 1 scored 0.875 and 0.80. A model trained on shuffled labels scored 0.292 and 0.233 and was rejected. A model that passes still needs a person's approval, and the workflow does not deploy an unapproved version.

## Foundation model safety

The code first masks emails, phone numbers, IP addresses, employee IDs and passwords. Amazon Bedrock Guardrails, which I use only as a safety filter, then masks names and addresses, and it blocks harmful text and prompt attacks. Gemini receives only the masked text. Its reply must be JSON with a summary, an urgency and a first step. Unsafe advice, such as asking for a password, is blocked, and the guardrail also checks the reply.

## Failure handling

Calls to AWS services time out after 12 seconds and are tried at most twice. The Gemini call times out after 20 seconds. If a service fails, the reply is invalid or unsafe, or the model's score is below 0.45, the masked report is saved in an encrypted queue with the reason, and a person handles it. The caller gets HTTP 202 and an incident ID. The guardrail runs first, so nothing is sent to Gemini when the guardrail is down.

## Rollback

The registry keeps the model file, container image and metrics of every version. To roll back, I would run the deployment workflow again with the last approved version. SageMaker starts it next to the current version and moves the traffic once it is healthy. The workflow then sends a test report and fails if the wrong model version answers. I would also check that the endpoint is InService and that a signed request to the assistant returns the old model version. After that I would mark the bad version as Rejected, so it cannot be deployed again.

## Limits

The data is synthetic: 480 reports made from 80 phrasings. On 20 other random splits, only 55% met both limits, so more varied reports are needed before real use.
